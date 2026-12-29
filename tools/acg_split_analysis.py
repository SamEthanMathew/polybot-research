"""Audit and summarise the already observed first split. No raw controls or simulator are needed."""

import argparse
import math
from collections import Counter
from itertools import product

import numpy as np

if __package__:
    from . import acg_penalty_analysis as study
else:
    import acg_penalty_analysis as study

PLAN = "f078d401a0db2aabb235db24d13f3829f65d8dd74a34a26a6480704a39ae0bb9"
SOURCE = "13e862f7c9b5b8a5f2f1b0fbd8b00f40f5c18748fcb90c22f6f8ee356f9361ce"


def reprice(c):
    """Reprice a nontruncated endpoint directly from the logged components."""
    d, angle = c["distance_m"], c["heading_deg"]
    assert math.isfinite(d) and d >= 0 and 0 <= angle <= 180 and math.isfinite(c["speed_deficit_mps"])
    lag = c["elapsed_ms"] - c["matched_ms"]
    assert abs(lag) <= 4000 and c["matched_ms"] >= 1
    speed = 20 * max(0, c["speed_deficit_mps"])
    ordinary = lag + 100 * d + speed + 5 * angle
    return [ordinary, lag + speed if d <= 2 and angle <= 30 else ordinary]


def first_winner(scores, column):
    return min((score[column], i) for i, score in enumerate(scores) if score[column] is not None)[1]


def audit_row(r, frozen):
    at, pool = r["first_ms"], r["scores"]
    assert frozen["first_split"] == at and at in (0, 1000)
    assert r["prefix_sha256"] == frozen["prefix_sha256"]
    d = frozen["decisions"][at // 1000]
    a, b = d["winners"][:2]
    assert d["choices"][0] != d["choices"][1]
    assert all(z["choices"][:2] == [0, 0] for z in frozen["decisions"][: at // 1000])
    assert len(pool) == 129
    assert a == first_winner(pool, 0) and b == first_winner(pool, 1)
    endpoints = r["endpoints"]
    assert [c["index"] for c in endpoints] == [0, a, b]
    for c in endpoints:
        assert c["elapsed_ms"] == at + 4000
        assert reprice(c) == pool[c["index"]]
    # No assumption that zero cost is unique.
    for j, k in pool:
        if j is None:
            assert k is None
        else:
            assert math.isfinite(j) and math.isfinite(k) and -1e-9 <= j - k <= 350 + 1e-9
    ca, cb = endpoints[1:]
    price = pool[b][0] - pool[a][0]
    advantage = pool[a][1] - pool[b][1]
    waived = (pool[b][0] - pool[b][1]) - (pool[a][0] - pool[a][1])
    assert price >= 0 and advantage >= 0 and 0 < waived <= 350 + 1e-9
    assert math.isclose(waived, price + advantage, abs_tol=1e-9)
    assert cb["distance_m"] <= 2 and cb["heading_deg"] <= 30
    commit = r["commit"]
    assert 1 <= commit["changed_ticks"] <= 1000
    assert all(math.isfinite(x) and x >= 0 for x in commit.values()) and commit["heading_gap_deg"] <= 180
    # Additional work includes replay from the start to each of the two segment endpoints.
    assert (
        frozen["base_ms"] + 2 * (at + 1000)
        < r["ticks"]
        <= (frozen["base_ms"] + (1 + at // 1000) * 517000 + 2 * (at + 1000))
    )
    return dict(
        track=r["track"],
        seed=r["seed"],
        worker=r["worker"],
        at_ms=at,
        standard_index=a,
        relaxed_index=b,
        standard_unedited=d["choices"][0] == 0,
        relaxed_unedited=d["choices"][1] == 0,
        **commit,
        base_score_ms=pool[0][0],
        standard_disadvantage_of_b_ms=price,
        relaxed_advantage_of_b_ms=advantage,
        extra_waiver_ms=waived,
        projection_ms=-pool[b][1],
        progress_ms=cb["matched_ms"] - cb["elapsed_ms"],
        distance_m=cb["distance_m"],
        heading_deg=cb["heading_deg"],
        speed_penalty_ms=20 * max(0, cb["speed_deficit_mps"]),
        distance_penalty_ms=100 * cb["distance_m"],
        heading_penalty_ms=5 * cb["heading_deg"],
        standard_distance_m=ca["distance_m"],
        standard_heading_deg=ca["heading_deg"],
        ticks=r["ticks"],
    )


def descriptive(rows):
    metrics = (
        "changed_ticks",
        "position_gap_m",
        "speed_gap_mps",
        "heading_gap_deg",
        "base_score_ms",
        "standard_disadvantage_of_b_ms",
        "relaxed_advantage_of_b_ms",
        "extra_waiver_ms",
        "projection_ms",
        "progress_ms",
        "distance_m",
        "heading_deg",
        "speed_penalty_ms",
        "distance_penalty_ms",
        "heading_penalty_ms",
        "standard_distance_m",
        "standard_heading_deg",
    )
    values = np.array([[r[k] for k in metrics] for r in rows])
    quantiles = np.quantile(values, [0, 0.25, 0.5, 0.75, 1], axis=0, method="linear")
    return {
        "cases": len(rows),
        "steps": sum(r["ticks"] for r in rows),
        "first_at_ms": dict(Counter(str(r["at_ms"]) for r in rows)),
        "standard_unedited": sum(r["standard_unedited"] for r in rows),
        "relaxed_unedited": sum(r["relaxed_unedited"] for r in rows),
        "strict_standard": sum(r["standard_disadvantage_of_b_ms"] > 0 for r in rows),
        "strict_relaxed": sum(r["relaxed_advantage_of_b_ms"] > 0 for r in rows),
        "positive_projection": sum(r["projection_ms"] > 0 for r in rows),
        "distinct_position": sum(r["position_gap_m"] > 0 for r in rows),
        "distinct_pose_or_speed": sum(
            any(r[k] > 0 for k in ("position_gap_m", "heading_gap_deg", "speed_gap_mps")) for r in rows
        ),
        "min_q1_median_q3_max": {k: quantiles[:, i].tolist() for i, k in enumerate(metrics)},
    }


def results():
    p = study.read(study.OUT / "splits.json")
    assert study.sha(study.PAPER / "split-plan.md") == p["plan_sha256"] == PLAN
    assert study.sha(study.OUT / "development.json") == p["source_sha256"] == SOURCE
    assert study.sha(study.ROOT / "tools/polysim/acg_split_check.mjs") == p["sim_sha256"]
    assert study.sha(study.ROOT / "tools/acg_split_runs.py") == p["runner_sha256"]
    assert study.valid_hash(p["manifest_sha256"])
    archived = study.read(study.OUT / "development.json")["rows"]

    def key(row):
        return tuple(row[x] for x in study.ID)

    first = {key(r): r for r in archived if r["scheme"] == "relaxed"}
    measured = {key(r): r for r in p["rows"]}
    assert len(first) == len(measured) == len(p["rows"]) == 400
    rows = [audit_row(measured[k], first[k]) for k in product(study.DEV, study.SEEDS, range(16))]
    summary = {t: descriptive([r for r in rows if t == "all" or r["track"] == t]) for t in ["all", *study.DEV]}
    return {
        study.OUT / "split_cases.csv": study.csv_bytes(rows),
        study.OUT / "split_summary.json": study.json_bytes(summary),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    for path, data in results().items():
        if args.write:
            path.write_bytes(data)
        assert path.read_bytes() == data, path
    print("Reconstructed all 400 first differences and verified both score rankings in all candidate pools.")
