"""Check whether interpolation of matched time changes the original first-split rankings."""

import argparse
import math
from collections import Counter
from itertools import product

if __package__:
    from . import acg_penalty_analysis as study
    from .acg_split_analysis import first_winner
else:
    import acg_penalty_analysis as study
    from acg_split_analysis import first_winner

PLAN = "65e234799655d6cc3f97cdd539f2e614abcc9873ba5889bb6d6c0b3408d1ebd9"
SOURCE = "a8614b2f21f838f69a44a7c8cedbccb6b85ebda813d7591f92d28ddaf610fed0"


def verify(r, measured, source):
    assert r["prefix_sha256"] == measured["prefix_sha256"] == source["prefix_sha256"]
    assert r["ticks"] + 2 * (measured["first_ms"] + 1000) == measured["ticks"]
    assert r["ticks"] > 0 and measured["first_ms"] == source["first_split"]
    trigger = source["decisions"][source["first_split"] // 1000]
    old = measured["scores"]
    classes = r["classes"]
    assert len(classes) == len(old) == len(r["shifts"]) == 129
    assert all(0 <= a <= j and classes[a] == a for j, a in enumerate(classes))
    assert [classes[i] for i in trigger["winners"]] == trigger["choices"]
    a, b = trigger["winners"][:2]
    assert classes[a] != classes[b]
    assert [first_winner(old, c) for c in range(2)] == [a, b]
    scores = []
    for costs, shift in zip(old, r["shifts"], strict=True):
        if shift is None:
            assert costs == [None, None]
            scores.append(costs)
        else:
            assert abs(shift) <= 0.5 + 1e-9
            assert all(math.isfinite(x) for x in costs)
            scores.append([x - shift for x in costs])
    new_a, new_b = (first_winner(scores, c) for c in range(2))
    assert [new_a, new_b] == r["refined_winners"]
    before = [old[b][0] - old[a][0], old[a][1] - old[b][1]]
    after = [scores[b][0] - scores[a][0], scores[a][1] - scores[b][1]]
    assert all(x >= 0 for x in before)
    for x, y in zip(before, after, strict=True):
        assert abs(x - y) <= 1 + 2e-9
        if x > 1 + 2e-9:
            assert y > 0
    return dict(
        track=r["track"],
        seed=r["seed"],
        worker=r["worker"],
        at_ms=measured["first_ms"],
        standard_gap_before=before[0],
        relaxed_gap_before=before[1],
        standard_gap_after=after[0],
        relaxed_gap_after=after[1],
        delta_standard=r["shifts"][a],
        delta_relaxed=r["shifts"][b],
        still_different=classes[new_a] != classes[new_b],
        standard_unchanged=classes[new_a] == classes[a],
        relaxed_unchanged=classes[new_b] == classes[b],
        standard_unedited=classes[new_a] == 0,
        relaxed_unedited=classes[new_b] == 0,
        base_selected_original=classes[a] == 0,
        progress_ms=measured["endpoints"][2]["matched_ms"] - measured["endpoints"][2]["elapsed_ms"],
        valid=sum(x is not None for x in r["shifts"]),
        ticks=r["ticks"],
    )


def summary(rows):
    out = {
        "cases": len(rows),
        "steps": sum(r["ticks"] for r in rows),
        "valid": sum(r["valid"] for r in rows),
        "one_ms_progress": sum(r["progress_ms"] == 1 for r in rows),
        "still_different": sum(r["still_different"] for r in rows),
        "both_unchanged": sum(r["standard_unchanged"] and r["relaxed_unchanged"] for r in rows),
        "both_strict": sum(r["standard_gap_after"] > 0 and r["relaxed_gap_after"] > 0 for r in rows),
    }
    for arm in study.ARMS:
        gaps = [r[arm + "_gap_after"] for r in rows]
        c = Counter("strict" if g > 0 else "tie" if g == 0 else "reversed" for g in gaps)
        out[arm] = dict(
            pairwise={k: c[k] for k in ("strict", "tie", "reversed")},
            gap_above_one=sum(r[arm + "_gap_before"] > 1 for r in rows),
            kept_original_inputs=sum(r[arm + "_unchanged"] for r in rows),
            chose_unedited=sum(r[arm + "_unedited"] for r in rows),
        )
    return out


def results():
    p = study.read(study.OUT / "timing.json")
    assert study.sha(study.PAPER / "timing-plan.md") == p["plan_sha256"] == PLAN
    assert study.sha(study.OUT / "splits.json") == p["source_sha256"] == SOURCE
    assert study.sha(study.ROOT / "tools/polysim/acg_time_check.mjs") == p["sim_sha256"]
    assert study.sha(study.ROOT / "tools/acg_time_runs.py") == p["runner_sha256"]
    assert study.valid_hash(p["manifest_sha256"])

    def key(row):
        return tuple(row[x] for x in study.ID)

    frozen = {key(r): r for r in study.read(study.OUT / "development.json")["rows"] if r["scheme"] == "relaxed"}
    measured = {key(r): r for r in study.read(study.OUT / "splits.json")["rows"]}
    refined = {key(r): r for r in p["rows"]}
    assert len(frozen) == len(measured) == len(refined) == len(p["rows"]) == 400
    rows = [verify(refined[j], measured[j], frozen[j]) for j in product(study.DEV, study.SEEDS, range(16))]
    report = {t: summary([r for r in rows if t == "all" or r["track"] == t]) for t in ["all", *study.DEV]}
    return {
        study.OUT / "timing_cases.csv": study.csv_bytes(rows),
        study.OUT / "timing_summary.json": study.json_bytes(report),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    for path, data in results().items():
        if args.write:
            path.write_bytes(data)
        assert path.read_bytes() == data, path
    print("Checked all first-split pairs, time refinements and whole-pool rankings.")
