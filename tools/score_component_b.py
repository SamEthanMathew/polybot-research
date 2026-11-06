"""Score Component B as declared in docs/research/component-b.md section 7 (in force once copied to the log).

Primary, paired over seeds 8-12 at B = 3e9 ticks: m1-b against P4b's m1. PASS if m1-b's final verified lap is faster in
>= 4 of 5 pairs AND the median paired difference is > 0. Stepping stones contribute only if the primary passes AND, in
>= 3 of 5 m1-b seeds, the final lap's lineage has slower-stone gains totalling >= 10 ms.

Usage: .venv/bin/python tools/score_component_b.py [--dir runs/research/summer-5/component-b/study]
           [--control runs/research/summer-5/phase4/p4b]
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location("score_p4b", Path(__file__).with_name("score_p4b.py"))
score_p4b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score_p4b)

SEEDS = (8, 9, 10, 11, 12)
TARGETS = (49_740, 49_720)
STONE_MS = 10
STONE_SEEDS = 3


def load(path: Path) -> dict:
    report = json.loads(path.read_text())
    if report["final_verification"]["ok"] is not True:
        raise ValueError(f"{path} failed verification")
    return report


def lineage(report: dict) -> list[dict]:
    """Accepted laps from the final lap back to the starting lap, final first. Superseded laps are not in it."""
    accepted = {point["lap_id"]: point for point in report["trajectory"] if "lap_id" in point}
    chain, lap = [], report["archive"]["final_lap_id"]
    while lap in accepted:
        chain.append(accepted[lap])
        lap = accepted[lap]["parent"]
    return chain


def stones(report: dict) -> dict:
    """Gain of each accepted switch pass whose elite lap was slower than the incumbent, by source of the elite."""
    gains = {"human": 0, "search": 0}
    faster_elite_gain = ordinary_gain = 0
    for point in lineage(report):
        gain = point["ref_frames"] - point["frames"]
        pass_ = point["pass"]
        if pass_["kind"] != "switch":
            ordinary_gain += gain
        elif pass_["elite_frames"] > point["ref_frames"]:
            gains[pass_["elite_source"]] += gain
        else:
            faster_elite_gain += gain
    labels, base = report["archive"]["final_labels"], report["archive"]["base_labels"]
    return {"slower_stone_gain_ms": gains["human"] + gains["search"], "human_ms": gains["human"],
            "search_ms": gains["search"], "faster_elite_gain_ms": faster_elite_gain, "ordinary_gain_ms": ordinary_gain,
            "off_wr_share": sum(a != b for a, b in zip(labels, base, strict=True)) / len(labels)}


def archive_stats(report: dict) -> dict:
    stats = report["stats"]
    return {"switch_passes": stats["switch_passes"], "switch_finished": stats["switch_finished"],
            "switch_faster": stats["switch_faster"],
            "switch_finish_rate": stats["switch_finished"] / max(1, stats["switch_passes"]),
            "switch_tick_share": stats["switch_ticks"] / report["ticks"],
            "trace_tick_share": stats["trace_ticks"] / report["ticks"],
            "cells_occupied": len(report["archive"]["cells"]),
            "search_elites": sum(cell["source"] == "search" for cell in report["archive"]["cells"])}


def score(directory: Path, control: Path) -> dict:
    runs = {"m1": [load(control / f"m1-seed{s}.json") for s in SEEDS],
            "m1-b": [load(directory / f"m1-b-seed{s}.json") for s in SEEDS],
            "m1-b-human": [load(directory / f"m1-b-human-seed{s}.json") for s in SEEDS]}
    for seed, full, human in zip(SEEDS, runs["m1-b"], runs["m1-b-human"], strict=True):
        if full["archive"]["insert"] is not True or human["archive"]["insert"] is not False:
            raise ValueError(f"seed {seed}: arm does not match its insertion setting")
        if human["archive"]["families_sha256"] != full["archive"]["families_sha256"]:
            raise ValueError(f"seed {seed}: arms use different families")
    laps = {arm: [r["final_verification"]["replay_frames"] for r in reports] for arm, reports in runs.items()}
    primary = score_p4b.compare(laps["m1-b"], laps["m1"])
    secondary = {k: v for k, v in score_p4b.compare(laps["m1-b"], laps["m1-b-human"]).items() if k != "pass"}
    efficiency = {}
    for target in TARGETS:
        row = {arm: score_p4b.median_ticks([score_p4b.ticks_to_reach(r["trajectory"], target) for r in reports])
               for arm, reports in runs.items()}
        base = row["m1"]["value"]
        for arm in row:
            row[arm]["speedup_vs_m1"] = base / row[arm]["value"] if base and row[arm]["value"] else None
        efficiency[str(target)] = row
    per_seed = [stones(r) for r in runs["m1-b"]]
    reaching = sum(s["slower_stone_gain_ms"] >= STONE_MS for s in per_seed)
    return {"seeds": SEEDS, "laps_ms": laps, "median_lap_ms": {k: float(np.median(v)) for k, v in laps.items()},
            "primary_b_vs_m1": primary, "secondary_b_vs_b_human": secondary,
            "stepping_stones": {"contribute": bool(primary["pass"] and reaching >= STONE_SEEDS),
                                "seeds_reaching": reaching,
                                "per_seed": per_seed, "b_human_per_seed": [stones(r) for r in runs["m1-b-human"]]},
            "ticks_to_target": efficiency,
            "archive": {arm: [archive_stats(r) for r in runs[arm]] for arm in ("m1-b", "m1-b-human")},
            "wall_s": {arm: [r["wall_s"] for r in reports] for arm, reports in runs.items()}}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, default=Path("runs/research/summer-5/component-b/study"))
    parser.add_argument("--control", type=Path, default=Path("runs/research/summer-5/phase4/p4b"))
    args = parser.parse_args(argv)
    text = json.dumps(score(args.dir, args.control), indent=2)
    (args.dir / "component_b_score.json").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
