"""Phase 4 (P4a): train a proposal ranker on M1 candidate logs and evaluate it offline.

Declared in docs/research/log.md ("Phase 4 declaration", 2026-11-05). The ranker f(state, edit) predicts a
candidate's M1 segment score relative to the no-edit candidate (lower is better). It is trained on workers
0-11 of the seed-7 logs and evaluated on workers 12-15:

  (i)  per-segment gain = E[best-of-16 random] - best-of-16 ranked (ms; > 0 means the ranker helps),
       median with a segment-bootstrap 95% CI (10,000 resamples, seed 0);
  (ii) winner hit rate = share of segments whose best edited candidate is in the ranker's top 16 of 128
       (chance 12.5%; gate >= 18.75%).

``--state-free`` is the declared retry: the same model without state features (edit prior only).

Usage:
  .venv/bin/python tools/phase4_ranker.py --data runs/research/summer-5/phase4/m1_candidates_seed7 \
      --out runs/research/summer-5/phase4/ranker_v1
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import numpy as np
import torch

FEATURE_SIZE = 55
MAX_EDITS = 3
OPS = ("flip", "shift", "remove")
KEY_BITS = (1, 2, 4, 8)  # UP, RIGHT, DOWN, LEFT (transcript.mjs)
CLIP = (-100.0, 400.0)
ABORTED = 400.0
TOP_K = 16
SEGMENT_MS = 1000.0
_OP = re.compile(r"^(flip|shift|remove):(\d+)@(\d+)([+-]\d+)$")


def edit_descriptor(ops: list[str], s0: int) -> np.ndarray:
    """Count, then for the first MAX_EDITS edits: op one-hot, key one-hot, position in segment, size."""
    out = np.zeros(1 + MAX_EDITS * (len(OPS) + len(KEY_BITS) + 2), dtype=np.float32)
    out[0] = len(ops)
    for i, text in enumerate(ops[:MAX_EDITS]):
        m = _OP.match(text)
        if not m:
            raise ValueError(f"unparsed edit {text!r}")
        op, bit, frame, size = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4))
        base = 1 + i * (len(OPS) + len(KEY_BITS) + 2)
        out[base + OPS.index(op)] = 1
        out[base + len(OPS) + KEY_BITS.index(bit)] = 1
        out[base + len(OPS) + len(KEY_BITS)] = (frame - s0) / SEGMENT_MS
        out[base + len(OPS) + len(KEY_BITS) + 1] = size / (20.0 if op == "shift" else 100.0)
    return out


def load(data: Path) -> list[dict]:
    """One dict per segment with state features: X (128 edited candidates), y (relative score), raw scores."""
    segments = []
    for path in sorted(data.glob("worker-*.jsonl")):
        worker = int(path.stem.split("-")[1])
        for line in path.open():
            r = json.loads(line)
            if r["features"] is None:
                continue
            base = r["candidates"][0][1]
            if base is None:
                continue
            state = np.asarray(r["features"], dtype=np.float32)
            progress = np.float32(r["s0"] / 50000.0)
            rows, rel = [], []
            for ops, score in r["candidates"][1:]:
                rows.append(np.concatenate([state, [progress], edit_descriptor(ops, r["s0"])]))
                rel.append(ABORTED if score is None else float(np.clip(score - base, *CLIP)))
            segments.append({"worker": worker, "X": np.stack(rows), "y": np.asarray(rel, dtype=np.float32)})
    return segments


def fit(X: np.ndarray, y: np.ndarray, *, epochs: int, seed: int) -> tuple[torch.nn.Module, np.ndarray, np.ndarray]:
    torch.manual_seed(seed)
    mean, std = X.mean(0), X.std(0) + 1e-6
    Xt = torch.from_numpy((X - mean) / std)
    yt = torch.from_numpy(y / 100.0)
    model = torch.nn.Sequential(torch.nn.Linear(X.shape[1], 128), torch.nn.ReLU(), torch.nn.Linear(128, 128),
                                torch.nn.ReLU(), torch.nn.Linear(128, 1))
    opt = torch.optim.Adam(model.parameters(), lr=1e-3, weight_decay=1e-5)
    gen = torch.Generator().manual_seed(seed)
    for epoch in range(epochs):
        perm = torch.randperm(len(Xt), generator=gen)
        total = 0.0
        for i in range(0, len(perm), 4096):
            idx = perm[i:i + 4096]
            loss = torch.nn.functional.huber_loss(model(Xt[idx]).squeeze(1), yt[idx], delta=0.5)
            opt.zero_grad()
            loss.backward()
            opt.step()
            total += loss.item() * len(idx)
        print(f"epoch {epoch + 1}: train huber {total / len(perm):.4f}")
    return model, mean, std


def evaluate(model, mean, std, segments: list[dict], *, seed: int, mask: np.ndarray | None) -> dict:
    rng = np.random.default_rng(seed)
    gains, hits = [], 0
    model.eval()
    with torch.no_grad():
        for seg in segments:
            X = (seg["X"] - mean) / std
            if mask is not None:
                X = X * mask
            pred = model(torch.from_numpy(X.astype(np.float32))).squeeze(1).numpy()
            y = seg["y"]
            top = np.argsort(pred)[:TOP_K]
            ranked_best = y[top].min()
            draws = np.array([y[rng.choice(len(y), TOP_K, replace=False)].min() for _ in range(200)])
            gains.append(float(draws.mean() - ranked_best))
            hits += int(np.argmin(y) in set(top.tolist()))
    gains = np.asarray(gains)
    boot = np.random.default_rng(0)
    medians = np.median(gains[boot.integers(0, len(gains), size=(10_000, len(gains)))], axis=1)
    lo, hi = np.percentile(medians, [2.5, 97.5])
    hit_rate = hits / len(segments)
    return {"segments": len(segments), "median_gain_ms": float(np.median(gains)), "mean_gain_ms": float(gains.mean()),
            "gain_ci95_ms": [float(lo), float(hi)], "winner_hit_rate": hit_rate, "chance_hit_rate": TOP_K / 128,
            "pass_gain": bool(lo > 0), "pass_hit": bool(hit_rate >= 1.5 * TOP_K / 128),
            "pass": bool(lo > 0 and hit_rate >= 1.5 * TOP_K / 128)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--state-free", action="store_true", help="declared retry: zero the state features")
    args = parser.parse_args(argv)

    segments = load(args.data)
    train = [s for s in segments if s["worker"] < 12]
    held = [s for s in segments if s["worker"] >= 12]
    X = np.concatenate([s["X"] for s in train])
    y = np.concatenate([s["y"] for s in train])
    mask = None
    if args.state_free:
        mask = np.ones(X.shape[1], dtype=np.float32)
        mask[:FEATURE_SIZE + 1] = 0
        X = X * mask
    print(f"train segments {len(train)} ({len(X)} candidates), held-out segments {len(held)}")
    model, mean, std = fit(X, y, epochs=args.epochs, seed=args.seed)
    if mask is not None:
        mean, std = mean * mask, np.where(mask == 0, 1.0, std).astype(np.float32)
    result = evaluate(model, mean, std, held, seed=args.seed, mask=mask)
    result.update({"train_segments": len(train), "state_free": args.state_free, "epochs": args.epochs,
                   "seed": args.seed,
                   "top_k": TOP_K, "clip_ms": CLIP, "aborted_ms": ABORTED})
    args.out.mkdir(parents=True, exist_ok=True)
    layers = [m for m in model if isinstance(m, torch.nn.Linear)]
    (args.out / "ranker.json").write_text(json.dumps({
        "schema": "polybot.phase4-ranker.v1", "feature_version": 1, "state_free": args.state_free,
        "input_mean": mean.tolist(), "input_std": std.tolist(), "max_edits": MAX_EDITS,
        "layers": [{"w": layer.weight.detach().numpy().tolist(), "b": layer.bias.detach().numpy().tolist()}
                   for layer in layers],
    }))
    (args.out / "p4a_result.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
