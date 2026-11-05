"""P4a capacity check: does state conditioning beat the state-free edit prior with much larger models?

Declared in docs/research/log.md (2026-11-05). Exploratory and offline. Needs CUDA torch (.venv-gpu).

Usage: .venv-gpu/bin/python tools/phase4_capacity.py --data <logs> --out <dir> --device cuda:0 --seeds 0,1,2
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import torch

_spec = importlib.util.spec_from_file_location("phase4_ranker", Path(__file__).with_name("phase4_ranker.py"))
ranker = importlib.util.module_from_spec(_spec)
sys.modules["phase4_ranker"] = ranker
_spec.loader.exec_module(ranker)

SIZES = {"128x2": (128, 2), "512x3": (512, 3), "1024x4": (1024, 4)}


def load_cached(data: Path, cache: Path | None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Arrays (segments, 128, inputs), (segments, 128) and the worker of each segment."""
    if cache and cache.exists():
        z = np.load(cache)
        return z["X"], z["y"], z["w"]
    segments = ranker.load(data)
    X = np.stack([s["X"] for s in segments])
    y = np.stack([s["y"] for s in segments])
    w = np.array([s["worker"] for s in segments])
    if cache:
        np.savez(cache, X=X, y=y, w=w)
    return X, y, w


def build(inputs: int, width: int, depth: int) -> torch.nn.Sequential:
    layers: list[torch.nn.Module] = []
    size = inputs
    for _ in range(depth):
        layers += [torch.nn.Linear(size, width), torch.nn.ReLU()]
        size = width
    return torch.nn.Sequential(*layers, torch.nn.Linear(size, 1))


def segment_metrics(pred: np.ndarray, y: np.ndarray, rng: np.random.Generator, top_k: int = ranker.TOP_K) -> dict:
    """Hit rate and median gain against random best-of-k, as in P4a. Arrays are (segments, candidates)."""
    top = np.argsort(pred, axis=1)[:, :top_k]
    ranked = np.take_along_axis(y, top, axis=1).min(axis=1)
    hits = (top == y.argmin(axis=1, keepdims=True)).any(axis=1)
    draws = np.argsort(rng.random((200, *y.shape)), axis=2)[:, :, :top_k]
    random_best = np.take_along_axis(np.broadcast_to(y, draws.shape[:2] + y.shape[1:]), draws, axis=2).min(axis=2)
    gains = random_best.mean(axis=0) - ranked
    return {"hit_rate": float(hits.mean()), "median_gain_ms": float(np.median(gains)),
            "mean_gain_ms": float(gains.mean())}


def predict(model, X: torch.Tensor) -> np.ndarray:
    with torch.no_grad():
        return model(X.reshape(-1, X.shape[-1])).reshape(X.shape[:2]).cpu().numpy()


def run(X, y, w, *, size: str, state: bool, seed: int, device: str, max_epochs: int = 40, patience: int = 5) -> dict:
    torch.manual_seed(seed)
    train, val, test = w < 10, (w >= 10) & (w < 12), w >= 12
    mean = X[train].reshape(-1, X.shape[-1]).mean(0)
    std = X[train].reshape(-1, X.shape[-1]).std(0) + 1e-6
    Z = (X - mean) / std
    if not state:
        Z[..., : ranker.FEATURE_SIZE + 1] = 0
    Z = torch.from_numpy(Z.astype(np.float32)).to(device)
    Xt, yt = Z[train].reshape(-1, X.shape[-1]), torch.from_numpy(y[train].reshape(-1) / 100.0).to(device)
    model = build(X.shape[-1], *SIZES[size]).to(device)
    opt = torch.optim.Adam(model.parameters(), lr=1e-3, weight_decay=1e-5)
    gen = torch.Generator(device=device).manual_seed(seed)
    rng = np.random.default_rng(seed)
    best, best_state, best_epoch, stale = -np.inf, None, 0, 0
    for epoch in range(max_epochs):
        perm = torch.randperm(len(Xt), generator=gen, device=device)
        for i in range(0, len(perm), 4096):
            idx = perm[i:i + 4096]
            loss = torch.nn.functional.huber_loss(model(Xt[idx]).squeeze(1), yt[idx], delta=0.5)
            opt.zero_grad()
            loss.backward()
            opt.step()
        score = segment_metrics(predict(model, Z[val]), y[val], rng)["median_gain_ms"]
        if score > best:
            best, best_epoch, stale = score, epoch + 1, 0
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
        else:
            stale += 1
            if stale >= patience:
                break
    model.load_state_dict(best_state)
    return {"size": size, "state": state, "seed": seed, "best_epoch": best_epoch,
            **segment_metrics(predict(model, Z[test]), y[test], np.random.default_rng(0))}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cache", type=Path, default=None)
    parser.add_argument("--device", default="cuda:0")
    parser.add_argument("--seeds", default="0,1,2,3,4")
    args = parser.parse_args(argv)
    X, y, w = load_cached(args.data, args.cache)
    args.out.mkdir(parents=True, exist_ok=True)
    results = []
    for seed in [int(s) for s in args.seeds.split(",")]:
        for size in SIZES:
            for state in (True, False):
                result = run(X, y, w, size=size, state=state, seed=seed, device=args.device)
                print(json.dumps(result), flush=True)
                results.append(result)
    (args.out / f"capacity_{args.device.replace(':', '')}.json").write_text(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
