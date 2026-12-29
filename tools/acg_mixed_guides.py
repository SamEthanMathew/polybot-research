"""Run two extra guides after the sealed mixed eight-second playback histories.

The original mixed observations are validation controls. The simulator child
receives only the pair's generation records and the fixed assignment.
"""

import argparse
import math
import os
from pathlib import Path

import acg_blocks as blocks
import acg_fixed_runs as x
import acg_layout_generate as gen
import acg_layout_predict as predict

PHASE = "layouts/mixed-guides"
PLAN = gen.PLAN.with_name("mixed-guides-plan.md")
WORKER = x.ROOT / "tools/acg_mixed_guides.mjs"
GUIDES = gen.ARMS
KEYS = (*blocks.KEYS, "guide")
PLAN_HASH = "b3cd2a9284df5fd9374f301a13210662983db4ffc0ca55cf22368919d4c6ba4a"
BLOCKS = "4b7e038b280a99e2b3bcb5705d9ad0bd7a2f657515fd7459aa0c88648162e84b"
BLOCKS_MANIFEST = "c6a7110879ef639f162ac004408f4dbce86c283265ce9ca4731f5018836700ff"
OUTCOME = ("path", "ticks", "terminal", "end_frame", "finish_ms", "verified", "input_sha256")
GUIDE_FIELDS = (
    "guide",
    "guide_ms",
    "guide_sha256",
    "guide_window_covers_final",
    "lock_matches_guide",
    "prefix_through_handoff_matches_guide",
)
TIMERS = ("cpu_us", "wall_ms")
GENERATION = (
    "track",
    "replicate",
    "arm",
    "first_split",
    "base_ms",
    "finish_ms",
    "verified",
    "source_sha256",
    "input_sha256",
    "recording",
)


def schedule(pairs):
    return [(*k, g) for k in blocks.schedule(pairs) for g in GUIDES]


def prepare():
    if not __debug__:
        raise RuntimeError("Use Python with integrity checks enabled")
    assert x.sha(PLAN) == PLAN_HASH
    source, inputs, arms, streams, pairs, probes = blocks.prepare()
    assert x.sha(source.plan) == BLOCKS_MANIFEST and x.sha(source.target) == BLOCKS
    ready = gen.check_private(source, lambda j, d: blocks.validate(j, d, arms, streams, pairs, probes), blocks.audit)
    anchors = {tuple(e["job"]): e for e in ready["jobs"]}
    jobs = schedule(pairs)
    assert list(anchors) == source.jobs == blocks.schedule(pairs)
    assert len(pairs) == 54 and len(anchors) == 216 and len(jobs) == 432
    assert all(anchors[j]["row"]["guide"] == "source" for j in anchors)
    same = [j for j in jobs if same_guide(anchors[j[:-1]]["row"], arms[*j[:2], j[-1]]["row"])]
    assert len(same) == 128 and all(j[-1] == "standard" for j in same)
    assert len({j[:2] for j in same}) == 32
    reserves = [blocks.bound(pairs[j[:2]]) for j in jobs]
    assert max(reserves) == 13_714_855 < gen.CAP and sum(reserves) == 3_271_988_624
    files = [
        *source.manifest["files"],
        source.plan,
        source.ledger,
        source.target,
        *(source.row_path(i) for i in range(len(anchors))),
        PLAN,
        PLAN.with_name("sharing-plan.md"),
        PLAN.with_name("sharing-sensitivity.md"),
        Path(__file__),
        WORKER,
        x.ROOT / "tests/test_acg_mixed_guides.py",
        x.ROOT / "tests/test_acg_mixed_guides.mjs",
    ]
    upstream = source.manifest["parameters"]
    manifest = x.make_manifest(
        PHASE,
        jobs,
        files,
        max_workers=6,
        plan_sha256=PLAN_HASH,
        layout_plan_sha256=upstream["layout_plan_sha256"],
        blocks_plan_sha256=upstream["plan_sha256"],
        generation_sha256=upstream["generation_sha256"],
        qualification_sha256=upstream["qualification_sha256"],
        prediction_sha256=upstream["prediction_sha256"],
        prediction_manifest=upstream["prediction_manifest"],
        blocks_sha256=BLOCKS,
        blocks_manifest=BLOCKS_MANIFEST,
        cap=gen.CAP,
        guides=list(GUIDES),
        trace_order=list(predict.GUIDES),
        h=8000,
        block_ms=4000,
        orders=list(blocks.ORDERS),
        reserve_with_checks=sum(reserves),
    )
    return x.FixedStudy(PHASE, manifest), inputs, arms, streams, pairs, anchors


def payload(job, records, streams, pairs):
    assert len(job) == len(KEYS) and job[-1] in GUIDES
    task = blocks.payload(job[:-1], records, streams, pairs)
    task["pair"] = {a: {name: task["pair"][a][name] for name in GENERATION} for a in GUIDES}
    task["guide"] = job[-1]
    return task


def same_guide(source, generated):
    return (source["guide_ms"], source["guide_sha256"]) == (generated["finish_ms"], generated["input_sha256"])


def stable_check(fresh):
    return None if fresh is None else {k: v for k, v in fresh.items() if k not in TIMERS}


def check_handoff(row, source):
    """Match every common measurement, including the entire handoff and three scores."""
    assert source["guide"] == "source" and "recording" not in source
    assert set(row) - {"recording"} == set(source)
    fixed = set(source).difference(OUTCOME, GUIDE_FIELDS, TIMERS)
    for k in fixed:
        assert row[k] == source[k], k
    for d, original in zip(row["path"], source["path"], strict=False):
        assert (d["a"], d["draws"]) == (original["a"], original["draws"])


def check_search(row, q, fresh, receiver_crossings):
    base, b = q["base_ms"], q["b"]
    stop, limit = b + 8000, base + 300
    hand, path = row["handoff"], row["path"]
    frame, early, locked = hand["frame"], hand["early"], hand["finished_during_playback"]
    end = row["end_frame"]
    assert b <= frame <= stop < limit and frame <= end <= limit
    assert (not path) == (early or locked)
    assert early is (row["terminal"] == "deadline")
    if early:
        assert frame == row["checkpoint_limits"][hand["checkpoint"]] + 1
    if not path:
        assert end == frame and (locked or early)
        assert locked is (row["terminal"] == "finish")
    else:
        assert frame == stop and row["terminal"] in {"limit", "no_candidate", "finish"}
    counts = blocks.draw_counts(row["stream"], limit)
    assert row["draws"] == counts[stop // 1000] and counts[-1] < 100_000
    charge = row["reference_ticks"] + frame
    for i, decision in enumerate(path):
        start = stop + 1000 * i
        assert decision["a"] == start < limit and decision["draws"] == counts[start // 1000 + 1]
        assert -1 <= decision["index"] <= 128 and (decision["index"] == -1) == (start == end)
        played = min(end - start, 1000)
        assert 0 <= played and 129 + played <= decision["steps"] <= 129 * min(4000, limit - start) + played
        charge += decision["steps"]
    if row["terminal"] == "no_candidate":
        assert path and end == path[-1]["a"]
    elif path:
        assert path[-1]["a"] < end <= path[-1]["a"] + 1000
        if row["terminal"] == "limit":
            assert end == limit
    if row["terminal"] == "finish":
        assert row["finish_ms"] == end and [t + 2000 for t in fresh["reference_crossings"]] == row["checkpoint_limits"]
        actual = fresh["candidate_crossings"]
        assert [t for t in actual if t <= b] == [t for t in receiver_crossings if t <= b]
        assert hand["checkpoint"] == sum(t <= frame for t in actual)
        if locked:
            assert hand["input_sha256"] == row["input_sha256"]
    else:
        assert row["finish_ms"] is row["verified"] is row["input_sha256"] is fresh is None
    reserve = row["reference_ticks"] + stop + math.ceil((limit - stop) / 1000) * 517_000
    explicit = base + 3 * end if fresh is not None else 0
    assert row["ticks"] == charge <= reserve
    assert charge + explicit <= reserve + base + 3 * limit <= blocks.bound(q) <= gen.CAP


def validate(job, data, arms, streams, pairs, anchors):
    assert set(data) == {"row", "verification"}
    row, fresh = data["row"], data["verification"]
    assert tuple(row[k] for k in KEYS) == job
    pair, receiver, guide = job[:2], job[2], job[-1]
    assert guide in GUIDES and receiver in gen.ARMS and job[3] in blocks.ORDERS
    original = anchors[job[:-1]]
    source = original["row"]
    check_handoff(row, source)
    q, chosen = pairs[pair], arms[*pair, guide]["row"]
    assert q["eligible"] and row["cap"] == gen.CAP and row["stream"] == streams[pair]["recovery"]
    assert row["limit_ms"] == q["base_ms"] + 300 and row["cpu_us"] > 0 and row["wall_ms"] >= 0
    assert row["guide_ms"] == chosen["finish_ms"] and row["guide_sha256"] == chosen["input_sha256"]
    assert row["guide_window_covers_final"] is (row["limit_ms"] <= row["guide_ms"] + 4000)
    match = row["lock_sha256"] == q["geometry"]["windows"]["8000"][guide]
    assert row["lock_matches_guide"] is match
    prefix = q["geometry"]["cut"][guide]["prefix_sha256"] == row["prefix_sha256"]
    assert row["prefix_through_handoff_matches_guide"] is (prefix and match if row["path"] else None)
    check_search(row, q, fresh, arms[*pair, receiver]["verification"]["candidate_crossings"])
    identical = same_guide(source, chosen)
    if identical or not source["path"]:
        for name in OUTCOME:
            assert row[name] == source[name], name
        assert stable_check(fresh) == stable_check(original["verification"])
    if identical:
        for name in GUIDE_FIELDS[1:]:
            assert row[name] == source[name], name
    return gen.verified(row, fresh, row["limit_ms"])


def audit(entries):
    """Check both aligned streams and any shared executed history within each pair."""
    scripted, jobs, repeated, common = {}, [], {}, {}
    by_guide = {g: [] for g in GUIDES}
    for entry in entries:
        key, row = tuple(entry["job"]), entry["row"]
        pair, guide = key[:2], key[-1]
        scripted[pair] = row
        jobs.append(key)
        by_guide[guide].append(dict(job=key[:-1], row=row))
        for d in row["path"]:
            assert common.setdefault((*pair, d["a"]), d["draws"]) == d["draws"]
        identity = (*pair, row["handoff"]["input_sha256"], row["guide_sha256"], row["guide_ms"])
        signature = (row["handoff"], *(row[f] for f in OUTCOME), stable_check(entry["verification"]))
        assert repeated.setdefault(identity, signature) == signature
    assert jobs == schedule(scripted)
    for group in by_guide.values():
        blocks.audit(group)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "seal", "run", "audit"))
    parser.add_argument("--workers", type=int, default=6, choices=range(1, 7))
    args = parser.parse_args()
    os.chdir(x.ROOT)
    study, inputs, arms, streams, pairs, anchors = prepare()

    def acquire(job):
        task = payload(job, inputs(job[:2]), streams, pairs)
        row = x.node(WORKER, task, timeout=3600)
        return dict(row=row, verification=gen.verify_recording(row))

    def check(job, data):
        return validate(job, data, arms, streams, pairs, anchors)

    if args.action == "check":
        print(len(study.jobs), "mixed-guide jobs,", len(study.manifest["files"]), "named inputs,", x.sha(PLAN))
    elif args.action == "seal":
        study.seal()
    elif args.action == "run":
        study.run(acquire, check, audit, workers=args.workers)
    else:
        result = gen.check_private(study, check, audit)
        print("Matched sealed mixed histories and all private checks for", len(result["jobs"]), "new jobs.")


if __name__ == "__main__":
    main()
