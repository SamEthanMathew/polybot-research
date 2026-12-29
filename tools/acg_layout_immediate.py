"""Offline immediate Standard control for the additional qualified layout pairs."""

import argparse
import hashlib
import math
import os
import re
from datetime import datetime
from pathlib import Path

import acg_fixed_runs as x
import acg_incumbent_choices as incumbent
import acg_layout_generate as gen
import acg_layout_predict as predict

PHASE = "layouts/immediate"
WORKER = x.ROOT / "tools/acg_layout_immediate.mjs"
TEST = x.ROOT / "tests/test_acg_layout_immediate.mjs"
KEYS = ("track", "replicate", "receiver", "mode", "h", "guide")
EMPTY = hashlib.sha256(b"").hexdigest()
INTENT = "6b24ccce3f2654c949048b741b64611d0896fd55b70653238cfd4cd973e79379"


def schedule(pairs):
    """Qualification order, two receivers per eligible pair irrespective of predicted choice."""
    return [(*p, r, "immediate", 0, "source") for p in gen.LABELS if p in pairs for r in gen.ARMS]


def prepare():
    if not __debug__:
        raise RuntimeError("Acquisition requires integrity checks enabled")
    assert x.sha(incumbent.INTENT) == INTENT
    intent = x.read(incumbent.INTENT)
    assert intent["plan_sha256"] == x.sha(incumbent.PLAN)
    assert intent["generation_manifest_sha256"] == x.sha(x.RAW / gen.PHASE / "manifest.json")
    assert all(intent[k + "_started"] is False for k in ("qualification", "prediction", "recovery"))
    assert datetime.fromisoformat(intent["recorded_utc"]) < datetime.fromisoformat(
        x.read(x.RAW / "layouts/qualification/dispatch.json")["started"]
    )
    prediction, inputs, arms, streams, pairs = predict.prepare()
    ready = gen.check_private(prediction, lambda j, d: predict.validate(j, d, arms, pairs), predict.audit)
    policy = incumbent.confirm()
    jobs = schedule(pairs)
    assert 0 < len(jobs) == 2 * len(pairs) and 4 * len(jobs) == len(ready["jobs"])
    assert len(policy["rows"]) == 2 * len(jobs)
    assert {tuple(r["key"]) for r in policy["rows"]} == {(*j[:3], h) for j in jobs for h in (3000, 8000)}
    # The policy is bound in the seal. Neither its decisions nor the predictions
    # are sent to the worker. No recovery outcomes are read here.
    files = [
        *prediction.manifest["files"],
        prediction.plan,
        prediction.ledger,
        prediction.target,
        *(prediction.row_path(i) for i in range(len(prediction.jobs))),
        *(x.ROOT / path for path in policy["inputs"]),
        incumbent.PLAN,
        incumbent.INTENT,
        incumbent.POLICY,
        Path(__file__),
        WORKER,
        TEST,
    ]
    manifest = x.make_manifest(
        PHASE,
        jobs,
        files,
        max_workers=3,
        plan_sha256=x.sha(incumbent.PLAN),
        intent_sha256=INTENT,
        policy_sha256=x.sha(incumbent.POLICY),
        layout_plan_sha256=x.sha(gen.PLAN),
        generation_sha256=prediction.manifest["parameters"]["generation_sha256"],
        qualification_sha256=prediction.manifest["parameters"]["qualification_sha256"],
        prediction_sha256=x.sha(prediction.target),
        prediction_manifest=x.sha(prediction.plan),
        cap=gen.CAP,
        h=0,
        guide="source",
        guides=list(predict.GUIDES),
    )
    return x.FixedStudy(PHASE, manifest), inputs, arms, streams, pairs


def payload(job, private_arms, streams, pairs):
    pair = job[:2]
    assert job[2] in gen.ARMS and job[3:] == ("immediate", 0, "source") and pairs[pair]["eligible"]
    return dict(
        **dict(zip(KEYS, job, strict=True)),
        pair={arm: private_arms[arm]["row"] for arm in gen.ARMS},
        stream=streams[pair]["recovery"],
        b=pairs[pair]["b"],
        cap=gen.CAP,
    )


def validate(job, data, arms, streams, pairs):
    assert set(data) == {"row", "verification"}
    row, fresh = data["row"], data["verification"]
    assert tuple(row[k] for k in KEYS) == job
    assert job[3:] == ("immediate", 0, "source")
    assert "cutoff" not in row and "cutoff_recording" not in row
    pair, receiver = job[:2], job[2]
    q = pairs[pair]
    b, base = q["b"], q["base_ms"]
    limit = base + 300
    assert q["eligible"] and row["donor"] == receiver and row["b"] == b
    assert row["base_ms"] == base == row["guide_ms"] and row["limit_ms"] == limit
    assert row["cap"] == gen.CAP and row["stream"] == streams[pair]["recovery"]
    assert row["guide_window_covers_final"] is True
    assert row["cpu_us"] > 0 and row["wall_ms"] >= 0
    geom = q["geometry"]
    cut = geom["cut"][receiver]
    assert row["lock_sha256"] == EMPTY and row["lock_matches_guide"] is True
    assert row["prefix_through_handoff_matches_guide"] is cut["matches_source"]
    hand = row["handoff"]
    assert hand["frame"] == b and hand["early"] is hand["finished_during_playback"] is False
    assert hand["input_sha256"] == row["prefix_sha256"] == cut["prefix_sha256"]
    # Qualification creates the cut car in a different order. Full state includes
    # a car ID. Compare the actual position and progress across those two jobs.
    assert hand["position_sha256"] == cut["position_sha256"] and hand["checkpoint"] == cut["checkpoint"]
    assert re.fullmatch("[0-9a-f]{64}", hand["state_sha256"]) and -180 <= hand["heading_deg"] <= 180
    lengths, signatures = {"source": base}, {"source": row["guide_sha256"]}
    crossings = {"source": arms[*pair, "standard"]["verification"]["reference_crossings"]}
    for arm in gen.ARMS:
        ref = arms[*pair, arm]
        verified = ref["verification"]
        assert ref["row"]["verified"] and verified["fresh_process_verified"] and not verified["strict_violations"]
        assert verified["reference_crossings"] == crossings["source"]
        assert ref["row"]["source_sha256"] == signatures["source"]
        lengths[arm] = ref["row"]["finish_ms"]
        crossings[arm] = verified["candidate_crossings"]
        signatures[arm] = ref["row"]["input_sha256"]
        assert b + 8000 < lengths[arm] <= limit
    assert row["reference_ticks"] == sum(lengths.values())
    assert row["checkpoint_limits"] == [t + 2000 for t in crossings["source"]]
    assert hand["checkpoint"] == sum(t <= b for t in crossings[receiver])
    predict.check_choice(row["choice"], hand, lengths, crossings, signatures)
    ticks = row["reference_ticks"] + b
    reserve = ticks + math.ceil((limit - b) / 1000) * 517000
    end, path, draws = row["end_frame"], row["path"], row["draws"]
    assert b <= end <= limit and path and 0 < draws < 100000
    for i, d in enumerate(path):
        a = b + 1000 * i
        assert d["a"] == a < limit and -1 <= d["index"] <= 128 and draws < d["draws"] < 100000
        assert (d["index"] == -1) == (a == end)
        commit = min(1000, end - a)
        assert 0 <= commit and 129 + commit <= d["steps"] <= 129 * min(limit - a, 4000) + commit
        ticks += d["steps"]
        draws = d["draws"]
    if row["terminal"] == "no_candidate":
        assert end == path[-1]["a"]
    else:
        assert path[-1]["a"] < end <= path[-1]["a"] + 1000
        if row["terminal"] == "finish":
            assert end == row["finish_ms"] and fresh["reference_crossings"] == crossings["source"]
            assert [t for t in fresh["candidate_crossings"] if t <= b] == [t for t in crossings[receiver] if t <= b]
        else:
            assert row["terminal"] == "limit" and end == limit
    assert row["ticks"] == ticks <= reserve
    direct = base + 3 * row["finish_ms"] if row["finish_ms"] is not None else 0
    assert ticks + direct <= reserve + base + 3 * limit <= gen.CAP
    return gen.verified(row, fresh, limit)


def audit(entries):
    cases = {}
    for entry in entries:
        key, row = tuple(entry["job"]), entry["row"]
        index = cases.setdefault(key[:2], {})
        assert key[2] not in index
        index[key[2]] = row
    assert [tuple(e["job"]) for e in entries] == schedule(cases)
    for pair in cases.values():
        a, b = (pair[r] for r in gen.ARMS)
        assert a["prefix_sha256"] != b["prefix_sha256"]
        for field in ("b", "stream", "reference_ticks", "draws", "checkpoint_limits", "guide_sha256"):
            assert a[field] == b[field]
        for first, second in zip(a["path"], b["path"], strict=False):
            assert first["a"] == second["a"] and first["draws"] == second["draws"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "seal", "run", "audit"])
    parser.add_argument("--workers", type=int, choices=(1, 2, 3), default=3)
    args = parser.parse_args()
    os.chdir(x.ROOT)
    study, inputs, arms, streams, pairs = prepare()

    def acquire(job):
        task = payload(job, inputs(job[:2]), streams, pairs)
        row = x.node(WORKER, task, timeout=3600)
        return dict(row=row, verification=gen.verify_recording(row))

    def check(job, data):
        return validate(job, data, arms, streams, pairs)

    if args.action == "check":
        print(len(study.jobs), "immediate controls from", len(pairs), "qualified pairs")
    elif args.action == "seal":
        study.seal()
    elif args.action == "run":
        study.run(acquire, check, audit, workers=args.workers)
    else:
        confirmed = gen.check_private(study, check, audit)
        print("Private inputs, completed controls and verification matched for", len(confirmed["jobs"]), "jobs.")


if __name__ == "__main__":
    main()
