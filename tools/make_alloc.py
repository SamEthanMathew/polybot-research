"""Item 13 (`m1-σ`): per-second candidate counts for search_m1.mjs --alloc, from a cheap sensitivity profile.

Same weight function as the passed allocation gate (tools/score_alloc.py): w_i = (wins + 1) / (n + 2), where wins are
aligned edit rollouts in second i that finish faster than the base lap, out of n that changed the transcript (seconds
with no profile points get w = 0.5, as in the gate). Counts k_i = clip(scale * w_i, c / 4, 2 c) with mean c over the
seconds of the base lap (the gate's [16, 128] at mean 64, scaled to c = 128), found by bisection. The profile's ticks
are recorded so search_m1 charges them to the run's budget.

Usage: .venv/bin/python tools/make_alloc.py --profile cheap.json --out alloc.json [--candidates 128]
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path

spec = importlib.util.spec_from_file_location("score_alloc", Path(__file__).with_name("score_alloc.py"))
score_alloc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score_alloc)


def make_alloc(profile: dict, candidates: int = 128) -> dict:
    positions = list(range(math.ceil(profile["base_frames"] / score_alloc.SEGMENT_MS)))
    weights = score_alloc.sensitivity_weights(profile, positions)
    counts = score_alloc.proportional(weights, candidates * len(positions), kmin=candidates // 4, kmax=2 * candidates)
    return {"schema": "polybot.m1-alloc.v1", "segment_ms": score_alloc.SEGMENT_MS, "candidates_mean": candidates,
            "bounds": [candidates // 4, 2 * candidates], "counts": [counts[i] for i in positions],
            "weights": [weights[i] for i in positions], "profile_ticks": int(profile["ticks"]),
            "base_frames": profile["base_frames"], "profile_seed": profile["seed"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--candidates", type=int, default=128)
    args = parser.parse_args()
    raw = args.profile.read_bytes()
    doc = make_alloc(json.loads(raw), args.candidates)
    doc["profile"] = str(args.profile)
    doc["profile_sha256"] = hashlib.sha256(raw).hexdigest()
    args.out.write_text(json.dumps(doc, indent=1))
    print(f"{len(doc['counts'])} seconds, counts {min(doc['counts'])}-{max(doc['counts'])}, "
          f"total {sum(doc['counts'])}, profile ticks {doc['profile_ticks']}")


if __name__ == "__main__":
    main()
