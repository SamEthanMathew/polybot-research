"""Seed-held-out ranker repeat: does state conditioning help on a search seed the model never saw?

Declared in docs/research/log.md ("Seed-held-out ranker declaration", 2026-11-06). Offline, CUDA torch (.venv-gpu).
Data: the unfiltered candidate logs of the plain M1 arm of P4b, seeds 8-12. Leave one seed out: train on workers 0-13
of the other four seeds, stop early on their workers 14-15, test on every worker of the held-out seed.

Usage:
  .venv-gpu/bin/python tools/phase4_seed_heldout.py fit --folds 8,9,10 --device cuda:0 --out <dir> --cache <file.npz>
  .venv-gpu/bin/python tools/phase4_seed_heldout.py frozen --out <dir> --cache <file.npz> --device cuda:0
  .venv/bin/python tools/phase4_seed_heldout.py score --out <dir>
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import torch

_spec = importlib.util.spec_from_file_location("phase4_capacity", Path(__file__).with_name("phase4_capacity.py"))
capacity = importlib.util.module_from_spec(_spec)
sys.modules["phase4_capacity"] = capacity
_spec.loader.exec_module(capacity)
ranker = capacity.ranker

FOLDS = (8, 9, 10, 11, 12)
MODEL_SEEDS = (0, 1, 2)
TRAIN, VALIDATION, TEST = 0, 10, 12  # group labels that capacity.run reads as train, validation and test
FROZEN = {"ranker_v1": "runs/research/summer-5/phase4/ranker_v1/ranker.json",
          "ranker_v1_statefree": "runs/research/summer-5/phase4/ranker_v1_statefree/ranker.json"}


def load_seeds(logs: Path, cache: Path | None) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Arrays X (segments, 128, inputs), y (segments, 128), the worker and the search seed of each segment."""
    if cache and cache.exists():
        z = np.load(cache)
        return z["X"], z["y"], z["w"], z["s"]
    parts = []
    for seed in FOLDS:
        segments = ranker.load(logs / f"m1-seed{seed}")
        parts.append((np.stack([s["X"] for s in segments]), np.stack([s["y"] for s in segments]),
                      np.array([s["worker"] for s in segments]), np.full(len(segments), seed)))
    X, y, w, s = (np.concatenate(p) for p in zip(*parts, strict=True))
    if cache:
        np.savez(cache, X=X, y=y, w=w, s=s)
    return X, y, w, s


def fold_groups(worker: np.ndarray, search_seed: np.ndarray, held: int) -> np.ndarray:
    """Group labels for ``capacity.run``: no segment of the held-out seed is seen before testing."""
    return np.where(search_seed == held, TEST, np.where(worker < 14, TRAIN, VALIDATION))


def commit() -> str:
    return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()


def frozen_metrics(path: Path, X: np.ndarray, y: np.ndarray, device: str) -> dict:
    """Metrics of a ranker saved by phase4_ranker.py on these segments. State-free rankers read state as zero."""
    spec = json.loads(path.read_text())
    mean, std = np.asarray(spec["input_mean"], np.float32), np.asarray(spec["input_std"], np.float32)
    Z = (X - mean) / std
    if spec["state_free"]:
        Z[..., : ranker.FEATURE_SIZE + 1] = 0
    layers: list[torch.nn.Module] = []
    for i, layer in enumerate(spec["layers"]):
        w = torch.tensor(layer["w"], dtype=torch.float32)
        linear = torch.nn.Linear(w.shape[1], w.shape[0])
        linear.weight.data, linear.bias.data = w, torch.tensor(layer["b"], dtype=torch.float32)
        layers += [linear] + ([torch.nn.ReLU()] if i + 1 < len(spec["layers"]) else [])
    model = torch.nn.Sequential(*layers).to(device)
    pred = capacity.predict(model, torch.from_numpy(Z.astype(np.float32)).to(device))
    return capacity.segment_metrics(pred, y, np.random.default_rng(0))


def score(fits: list[dict]) -> dict:
    """The declared rule, on fold means over model seeds; the held-out search seed is the unit of replication."""
    expected = len(capacity.SIZES) * 2 * len(MODEL_SEEDS) * len(FOLDS)
    keys = {(f["fold"], f["size"], f["state"], f["seed"]) for f in fits}
    if len(fits) != expected or len(keys) != expected:
        raise ValueError(f"expected {expected} distinct fits, have {len(keys)} of {len(fits)}")

    def mean(fold: int, size: str, state: bool, metric: str) -> float:
        return float(np.mean([f[metric] for f in fits if (f["fold"], f["size"], f["state"]) == (fold, size, state)]))

    sizes = {}
    for size in capacity.SIZES:
        row: dict = {}
        for metric in ("hit_rate", "median_gain_ms"):
            with_state = [mean(fold, size, True, metric) for fold in FOLDS]
            without = [mean(fold, size, False, metric) for fold in FOLDS]
            diffs = [a - b for a, b in zip(with_state, without, strict=True)]
            row[metric] = {"state": with_state, "state_free": without, "state_minus_state_free": diffs,
                           "folds_state_better": sum(d > 0 for d in diffs), "median_diff": float(np.median(diffs))}
        row["state_matters"] = all(row[m]["folds_state_better"] == len(FOLDS) for m in ("hit_rate", "median_gain_ms"))
        sizes[size] = row
    return {"folds": FOLDS, "model_seeds": MODEL_SEEDS, "sizes": sizes,
            "state_matters": any(r["state_matters"] for r in sizes.values())}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("mode", choices=("fit", "frozen", "score"))
    parser.add_argument("--logs", type=Path, default=Path("runs/research/summer-5/phase4/p4b/logs"))
    parser.add_argument("--out", type=Path, default=Path("runs/research/summer-5/phase4/seed_heldout"))
    parser.add_argument("--cache", type=Path, default=None)
    parser.add_argument("--device", default="cuda:0")
    parser.add_argument("--folds", default=",".join(map(str, FOLDS)))
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    if args.mode == "score":
        fits = [f for path in sorted(args.out.glob("fits_*.json")) for f in json.loads(path.read_text())]
        result = score(fits)
        frozen = args.out / "frozen.json"
        result["frozen_reported"] = json.loads(frozen.read_text()) if frozen.exists() else None
        (args.out / "seed_heldout_score.json").write_text(json.dumps(result, indent=2))
        print(json.dumps(result, indent=2))
        return 0
    X, y, w, s = load_seeds(args.logs, args.cache)
    if args.mode == "frozen":
        rows = [{"ranker": name, "fold": seed, "segments": int((s == seed).sum()),
                 **frozen_metrics(Path(path), X[s == seed], y[s == seed], args.device)}
                for name, path in FROZEN.items() for seed in FOLDS]
        (args.out / "frozen.json").write_text(json.dumps(rows, indent=2))
        print(json.dumps(rows), flush=True)
        return 0
    folds = [int(f) for f in args.folds.split(",")]
    results = []
    out = args.out / f"fits_{args.device.replace(':', '')}.json"
    for fold in folds:
        groups = fold_groups(w, s, fold)
        for seed in MODEL_SEEDS:
            for size in capacity.SIZES:
                for state in (True, False):
                    result = capacity.run(X, y, groups, size=size, state=state, seed=seed, device=args.device)
                    results.append({**result, "fold": fold, "commit": commit()})
                    print(json.dumps(results[-1]), flush=True)
                    out.write_text(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
