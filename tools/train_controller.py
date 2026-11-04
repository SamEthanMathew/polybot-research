"""Train the learned repair controller (A3) and export it for the JS simulator loop.

Reads one or more data directories from tools/polysim/gen_controller_data.mjs
({human,recovery}_features.f32, *_labels.u8, meta.json), trains a small MLP over the 16
key combinations, and writes weights as JSON (consumed by tools/polysim/controller.mjs).

Validation holds out whole laps (human) and whole repairs (recovery), never single ticks, so
near-duplicate neighbouring ticks cannot leak between splits.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import torch
from torch import nn


def load(dirs: list[Path]) -> dict[str, list[tuple[np.ndarray, np.ndarray]]]:
    """Return per-source lists of (features, labels) episodes (one per lap or repair)."""
    out: dict[str, list[tuple[np.ndarray, np.ndarray]]] = {"human": [], "recovery": []}
    for d in dirs:
        meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        size = meta["feature_size"]
        finished = [r for r in meta["repairs"] if r["finished"]]
        for source, episodes in (("human", meta["humans"]), ("recovery", finished)):
            f = np.fromfile(d / f"{source}_features.f32", dtype=np.float32).reshape(-1, size)
            labels = np.fromfile(d / f"{source}_labels.u8", dtype=np.uint8)
            # Episodes were appended in message order, which matches meta order per source.
            offset = 0
            for ep in episodes:
                n = ep["rows"]
                out[source].append((f[offset:offset + n], labels[offset:offset + n]))
                offset += n
            assert offset == len(labels), f"{d}/{source}: rows {offset} != {len(labels)}"
    return out


def split(episodes: list, val_fraction: float, rng: np.random.Generator) -> tuple[list, list]:
    idx = rng.permutation(len(episodes))
    n_val = max(1, int(len(episodes) * val_fraction)) if len(episodes) > 1 else 0
    return [episodes[i] for i in idx[n_val:]], [episodes[i] for i in idx[:n_val]]


def stack(episodes: list) -> tuple[np.ndarray, np.ndarray]:
    if not episodes:
        return np.zeros((0, 1), np.float32), np.zeros(0, np.int64)
    return np.concatenate([e[0] for e in episodes]), np.concatenate([e[1] for e in episodes]).astype(np.int64)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, nargs="+", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--hidden", type=int, default=128)
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--recovery-weight", type=float, default=4.0, help="loss weight of recovery vs human rows")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    torch.manual_seed(args.seed)
    rng = np.random.default_rng(args.seed)
    data = load(args.data)
    train_h, val_h = split(data["human"], 0.1, rng)
    train_r, val_r = split(data["recovery"], 0.15, rng)
    xh, yh = stack(train_h)
    xr, yr = stack(train_r)
    x = torch.from_numpy(np.concatenate([xh, xr])) if len(xr) else torch.from_numpy(xh)
    y = torch.from_numpy(np.concatenate([yh, yr])) if len(yr) else torch.from_numpy(yh)
    w = torch.cat([torch.ones(len(yh)), torch.full((len(yr),), args.recovery_weight)])
    feature_size = x.shape[1]
    model = nn.Sequential(nn.Linear(feature_size, args.hidden), nn.ReLU(),
                          nn.Linear(args.hidden, args.hidden), nn.ReLU(), nn.Linear(args.hidden, 16))
    opt = torch.optim.Adam(model.parameters(), lr=1e-3)
    loss_fn = nn.CrossEntropyLoss(reduction="none")

    def evaluate(episodes: list) -> dict[str, float]:
        if not episodes:
            return {}
        vx, vy = stack(episodes)
        with torch.no_grad():
            logits = model(torch.from_numpy(vx))
            pred = logits.argmax(1).numpy()
            loss = float(loss_fn(logits, torch.from_numpy(vy)).mean())
        changes = np.flatnonzero(np.diff(vy) != 0) + 1  # ticks where the label key state changes
        return {"loss": loss, "accuracy": float((pred == vy).mean()),
                "accuracy_at_changes": float((pred[changes] == vy[changes]).mean()) if len(changes) else float("nan")}

    batch = 4096
    history = []
    for epoch in range(args.epochs):
        perm = torch.randperm(len(y))
        model.train()
        for start in range(0, len(y), batch):
            b = perm[start:start + batch]
            loss = (loss_fn(model(x[b]), y[b]) * w[b]).sum() / w[b].sum()
            opt.zero_grad()
            loss.backward()
            opt.step()
        model.eval()
        row = {"epoch": epoch, "val_human": evaluate(val_h), "val_recovery": evaluate(val_r)}
        history.append(row)
        print(json.dumps(row))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    layers = [m for m in model if isinstance(m, nn.Linear)]
    meta0 = json.loads((args.data[0] / "meta.json").read_text(encoding="utf-8"))
    args.out.write_text(json.dumps({
        "feature_version": meta0["feature_version"], "feature_size": feature_size, "hidden": args.hidden,
        "train_rows": {"human": int(len(yh)), "recovery": int(len(yr))}, "history": history,
        "layers": [{"w": layer.weight.detach().numpy().round(6).tolist(),
                    "b": layer.bias.detach().numpy().round(6).tolist()} for layer in layers],
    }), encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
