"""Score item 14 (search-budget sweep for the learned prior) as declared in docs/research/log.md.

Declaration: the log entry "C-sweep declaration" (2026-11-09).

Arms (seeds 8-12, B = 3e9 ticks, 16 threads): `m1-c16`, `m1-pi-c16`, `m1-c32`, `m1-pi-c32`, where `-pi` is P4b's
ranker_v1 with pool 512 and top = c / 2 (P4b's 50% ranked / 50% random mixture). c = 128 is the P4b result
(`m1`, `m1-pi`).
Primary: `m1-pi-c16` faster than `m1-c16` in >= 4 of 5 pairs AND median paired difference > 0. Secondary, declared: the
same at c = 32. Reported, not gated: bootstrap CI and Wilcoxon p at each c, the trend of the median difference over
c = 16, 32, 128, and plain M1's own lap at each c.

Usage: .venv/bin/python tools/score_csweep.py [--dir runs/research/summer-5/csweep]
           [--p4b runs/research/summer-5/phase4/p4b]
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location("score_p4b", Path(__file__).with_name("score_p4b.py"))
score_p4b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score_p4b)

SEEDS = (8, 9, 10, 11, 12)
CS = (16, 32)
BUDGET = 3_000_000_000


def lap(path: Path, candidates: int, ranker: bool) -> int:
    run = json.loads(path.read_text())
    if run["final_verification"]["ok"] is not True:
        raise ValueError(f"{path} failed verification")
    p = run["params"]
    if p["candidates"] != candidates or bool(p.get("ranker")) != ranker or run["budget_ticks"] != BUDGET:
        raise ValueError(f"{path}: candidates, ranker or budget differ from the declaration")
    if ranker and (p["pool"] != 512 or p["top"] != candidates // 2):
        raise ValueError(f"{path}: pool/top differ from the declaration")
    return run["final_verification"]["replay_frames"]


def score(directory: Path, p4b: Path) -> dict:
    out = {}
    for c in CS:
        m1 = [lap(directory / f"m1-c{c}-seed{s}.json", c, False) for s in SEEDS]
        pi = [lap(directory / f"m1-pi-c{c}-seed{s}.json", c, True) for s in SEEDS]
        out[f"c{c}"] = {"m1_laps": m1, "pi_laps": pi, "pi_vs_m1": score_p4b.compare(pi, m1)}
    m1 = [json.loads((p4b / f"m1-seed{s}.json").read_text())["final_verification"]["replay_frames"] for s in SEEDS]
    pi = [json.loads((p4b / f"m1-pi-seed{s}.json").read_text())["final_verification"]["replay_frames"] for s in SEEDS]
    out["c128"] = {"m1_laps": m1, "pi_laps": pi, "pi_vs_m1": score_p4b.compare(pi, m1)}
    out["primary"] = {"pass": out["c16"]["pi_vs_m1"]["pass"]}
    out["secondary"] = {"pass": out["c32"]["pi_vs_m1"]["pass"]}
    out["trend_median_diff_ms"] = {c: out[f"c{c}"]["pi_vs_m1"]["median_diff_ms"] for c in (16, 32, 128)}
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dir", type=Path, default=Path("runs/research/summer-5/csweep"))
    parser.add_argument("--p4b", type=Path, default=Path("runs/research/summer-5/phase4/p4b"))
    args = parser.parse_args()
    print(json.dumps(score(args.dir, args.p4b), indent=1))


if __name__ == "__main__":
    main()
