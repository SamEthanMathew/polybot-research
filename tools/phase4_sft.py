"""Phase 4 offline SFT prior: train on human-difference edits, test on M1's held-out candidates.

Declared in docs/research/log.md ("SFT prior declaration", 2026-11-05).
Needs CUDA torch (.venv-gpu) to train; scoring does not.

Usage:
  .venv-gpu/bin/python tools/phase4_sft.py train --dataset <dir>/dataset --search-cache seed7.npz --out <dir>
  .venv/bin/python tools/phase4_sft.py score --out <dir> --distill runs/research/summer-5/phase4/capacity/all_results.json
"""

# ruff: noqa: B023 -- the closures in train() run inside their own loop iteration.
from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

SIZE = "128x2"
HIT_BAR = 0.1875


def beats(arm: dict[int, dict], ref: dict[int, dict]) -> dict:
    """Declared comparison: higher on both means, and on both metrics in every paired model seed."""
    seeds = sorted(arm)
    metrics = ("hit_rate", "median_gain_ms")
    means = {m: (float(np.mean([arm[s][m] for s in seeds])), float(np.mean([ref[s][m] for s in seeds])))
             for m in metrics}
    wins = {m: sum(arm[s][m] > ref[s][m] for s in seeds) for m in metrics}
    return {"means": means, "paired_wins": wins, "seeds": len(seeds),
            "pass": all(means[m][0] > means[m][1] and wins[m] == len(seeds) for m in metrics)}


def rules(results: list[dict], distill: list[dict]) -> dict:
    def group(rows: list[dict], **kw) -> dict[int, dict]:
        return {r["seed"]: r for r in rows if all(r[k] == v for k, v in kw.items())}

    sft_state = group(results, arm="sft", state=True)
    hit = float(np.mean([r["hit_rate"] for r in sft_state.values()]))
    s1 = {"mean_hit_rate": hit, "min_median_gain_ms": min(r["median_gain_ms"] for r in sft_state.values()),
          "pass": hit >= HIT_BAR and all(r["median_gain_ms"] > 0 for r in sft_state.values())}
    s2 = beats(sft_state, group(results, arm="sft", state=False))
    s3 = {name: beats(group(results, arm="both", state=state), group(distill, size=SIZE, state=state))
          for name, state in (("state", True), ("state_free", False))}
    return {"S1": s1, "S2": s2, "S3": {**s3, "pass": any(v["pass"] for v in s3.values())}}


def train(args) -> None:
    import torch

    spec = importlib.util.spec_from_file_location("phase4_capacity", Path(__file__).with_name("phase4_capacity.py"))
    capacity = importlib.util.module_from_spec(spec)
    sys.modules["phase4_capacity"] = capacity
    spec.loader.exec_module(capacity)
    feature_cut = capacity.ranker.FEATURE_SIZE + 1
    meta = json.loads(Path(f"{args.dataset}.json").read_text())
    rows = np.fromfile(f"{args.dataset}.bin", dtype=np.float32).reshape(-1, meta["row_size"])
    Xh, label, position = rows[:, :meta["input_size"]], rows[:, meta["input_size"]], rows[:, meta["input_size"] + 1]
    fit_rows, val_rows = position <= 40, position > 40
    mean, std = Xh[fit_rows].mean(0), Xh[fit_rows].std(0) + 1e-6
    Xs, ys, ws = capacity.load_cached(Path("unused"), args.search_cache)
    train_seg, val_seg, test_seg = ws < 10, (ws >= 10) & (ws < 12), ws >= 12
    device = args.device

    def tensors(state: bool):
        H = (Xh - mean) / std
        S = (Xs - mean) / std
        if not state:
            H[..., :feature_cut] = 0
            S[..., :feature_cut] = 0
        return (torch.from_numpy(H.astype(np.float32)).to(device), torch.from_numpy(S.astype(np.float32)).to(device))

    def fit(model, step_loss, val_score, n, seed, max_epochs=40, patience=5):
        opt = torch.optim.Adam(model.parameters(), lr=1e-3, weight_decay=1e-5)
        gen = torch.Generator(device=device).manual_seed(seed)
        best, best_state, best_epoch, stale = -np.inf, None, 0, 0
        for epoch in range(max_epochs):
            perm = torch.randperm(n, generator=gen, device=device)
            for i in range(0, n, 4096):
                loss = step_loss(perm[i:i + 4096])
                opt.zero_grad()
                loss.backward()
                opt.step()
            score = val_score()
            if score > best:
                best, best_epoch, stale = score, epoch + 1, 0
                best_state = copy.deepcopy(model.state_dict())
            else:
                stale += 1
                if stale >= patience:
                    break
        model.load_state_dict(best_state)
        return best_epoch

    results = []
    args.out.mkdir(parents=True, exist_ok=True)
    for seed in [int(s) for s in args.seeds.split(",")]:
        for state in (True, False):
            torch.manual_seed(seed)
            H, S = tensors(state)
            model = capacity.build(Xh.shape[1], *capacity.SIZES[SIZE]).to(device)
            Hfit, yfit = H[torch.from_numpy(fit_rows).to(device)], torch.from_numpy(label[fit_rows]).to(device)
            Hval, yval = H[torch.from_numpy(val_rows).to(device)], torch.from_numpy(label[val_rows]).to(device)
            bce = torch.nn.functional.binary_cross_entropy_with_logits

            def val_bce():
                with torch.no_grad():
                    return -bce(model(Hval).squeeze(1), yval).item()

            epoch = fit(model, lambda idx: bce(model(Hfit[idx]).squeeze(1), yfit[idx]), val_bce, len(Hfit), seed)
            with torch.no_grad():
                accuracy = float(((model(Hval).squeeze(1) > 0).float() == yval).float().mean())
            pred = -capacity.predict(model, S[test_seg])
            test = capacity.segment_metrics(pred, ys[test_seg], np.random.default_rng(0))
            sft_row = {"arm": "sft", "state": state, "seed": seed, "best_epoch": epoch,
                       "val_human_accuracy": accuracy, **test}
            results.append(sft_row)
            print(json.dumps(sft_row), flush=True)

            model[-1].reset_parameters()
            Xt = S[train_seg].reshape(-1, Xs.shape[-1])
            yt = torch.from_numpy(ys[train_seg].reshape(-1) / 100.0).to(device)
            rng = np.random.default_rng(seed)

            def huber(idx):
                return torch.nn.functional.huber_loss(model(Xt[idx]).squeeze(1), yt[idx], delta=0.5)

            def val_gain():
                pred = capacity.predict(model, S[val_seg])
                return capacity.segment_metrics(pred, ys[val_seg], rng)["median_gain_ms"]

            epoch = fit(model, huber, val_gain, len(Xt), seed)
            pred = capacity.predict(model, S[test_seg])
            test = capacity.segment_metrics(pred, ys[test_seg], np.random.default_rng(0))
            both_row = {"arm": "both", "state": state, "seed": seed, "best_epoch": epoch, **test}
            results.append(both_row)
            print(json.dumps(both_row), flush=True)
    (args.out / f"results_{args.seeds.replace(',', '')}.json").write_text(json.dumps(results, indent=2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    t = sub.add_parser("train")
    t.add_argument("--dataset", required=True)
    t.add_argument("--search-cache", type=Path, required=True)
    t.add_argument("--out", type=Path, required=True)
    t.add_argument("--device", default="cuda:0")
    t.add_argument("--seeds", default="0,1,2,3,4")
    s = sub.add_parser("score")
    s.add_argument("--out", type=Path, required=True)
    s.add_argument("--distill", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "train":
        train(args)
        return 0
    results = [r for p in sorted(args.out.glob("results_*.json")) for r in json.loads(p.read_text())]
    verdict = rules(results, json.loads(args.distill.read_text()))
    (args.out / "score.json").write_text(json.dumps(verdict, indent=2))
    print(json.dumps(verdict, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
