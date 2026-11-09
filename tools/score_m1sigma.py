"""Score item 13 (`m1-σ`, sensitivity-allocated M1) as declared in docs/research/log.md ("m1-σ declaration").

Primary, Summer 5, paired over seeds 2-6 and 8-12 against plain M1 c = 128 (phase3 study seeds 2-6, P4b `m1` seeds 8-12)
at B = 3e9 ticks including the cheap profile's ticks: PASS if `m1-σ` is faster in >= 8 of 10 pairs AND the median paired
difference > 0 AND exact two-sided Wilcoxon p < 0.05. Secondary, declared: winter-3, seeds 2-6, against A2's M1 runs at
the A2 budget: >= 4 of 5 AND median > 0. Reported: bootstrap CI (10,000 resamples, seed 0), profile ticks per run.

Usage: .venv/bin/python tools/score_m1sigma.py [--dir runs/research/summer-5/m1sigma]
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location("score_p4b", Path(__file__).with_name("score_p4b.py"))
score_p4b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score_p4b)

SEEDS = (2, 3, 4, 5, 6, 8, 9, 10, 11, 12)
W3_SEEDS = (2, 3, 4, 5, 6)


def lap(path: Path, budget: int, sigma: bool) -> tuple[int, int]:
    run = json.loads(path.read_text())
    if run["final_verification"]["ok"] is not True:
        raise ValueError(f"{path} failed verification")
    p = run["params"]
    if run["budget_ticks"] != budget or p["candidates"] != 128 or bool(p.get("alloc")) != sigma:
        raise ValueError(f"{path}: budget, candidates or allocation differ from the declaration")
    if p.get("ranker") or p.get("edit_params", "phase2") != "phase2":
        raise ValueError(f"{path}: not plain M1")
    return run["final_verification"]["replay_frames"], int(p.get("alloc_profile_ticks") or 0)


def control_path(seed: int, study: Path, p4b: Path) -> Path:
    return study / f"m1-c128-seed{seed}.json" if seed < 7 else p4b / f"m1-seed{seed}.json"


def score(directory: Path, study: Path, p4b: Path, multitrack: Path) -> dict:
    sig = [lap(directory / f"m1-sigma-seed{s}.json", 3_000_000_000, True) for s in SEEDS]
    ctl = [lap(control_path(s, study, p4b), 3_000_000_000, False)[0] for s in SEEDS]
    primary = score_p4b.compare([f for f, _ in sig], ctl)
    primary["pass"] = bool(primary["faster"] >= 8 and primary["median_diff_ms"] > 0 and primary["wilcoxon_p"] < 0.05)
    w3 = json.loads((multitrack / "winter-3" / "m1-seed2.json").read_text())["budget_ticks"]
    wsig = [lap(directory / "winter-3" / f"m1-sigma-seed{s}.json", w3, True)[0] for s in W3_SEEDS]
    wctl = [lap(multitrack / "winter-3" / f"m1-seed{s}.json", w3, False)[0] for s in W3_SEEDS]
    secondary = score_p4b.compare(wsig, wctl)
    return {"primary": primary, "secondary_winter3": secondary, "profile_ticks": [t for _, t in sig]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dir", type=Path, default=Path("runs/research/summer-5/m1sigma"))
    parser.add_argument("--study", type=Path, default=Path("runs/research/summer-5/phase3/study"))
    parser.add_argument("--p4b", type=Path, default=Path("runs/research/summer-5/phase4/p4b"))
    parser.add_argument("--multitrack", type=Path, default=Path("runs/research/multitrack"))
    args = parser.parse_args()
    print(json.dumps(score(args.dir, args.study, args.p4b, args.multitrack), indent=1))


if __name__ == "__main__":
    main()
