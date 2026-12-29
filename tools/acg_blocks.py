"""Fixed offline mixed-block phase on all qualified additional layouts.

Read the existing generation, qualification and prediction records only.
Neither a completed search nor a predicted winner is passed to the child.
"""

import argparse
import math
import os
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

import acg_fixed_runs as x
import acg_layout_generate as gen
import acg_layout_predict as predict
from acg_factorial_audit import pulse_counts

PHASE = "layouts/blocks"
PLAN = gen.PLAN.with_name("blocks-plan.md")
WORKER = x.ROOT / "tools/acg_blocks.mjs"
KEYS = ("track", "replicate", "receiver", "order")
ORDERS = ("OB", "BO")
PREDICTION = "fa0ae3f44f7034b7990a8c9b9d56767224409d2fe90e9791b834ffc1711fdd93"
PREDICTION_MANIFEST = "f390c190c1f25427a6f6cbd6a1d6ec8c039007ffbac82fc140adc95002374d89"


def schedule(pairs):
    ordered = sorted(pairs, key=lambda p: (-pairs[p]["base_ms"], p))
    return [(*p, r, order) for p in ordered for r in gen.ARMS for order in ORDERS]


def bound(q):
    limit, stop = q["base_ms"] + 300, q["b"] + 8000
    assert stop < limit
    return 7 * limit + stop + math.ceil((limit - stop) / 1000) * 517_000


def prepare():
    if not __debug__:
        raise RuntimeError("Use Python with integrity checks enabled")
    prediction, inputs, arms, streams, pairs = predict.prepare()
    assert x.sha(prediction.target) == PREDICTION and x.sha(prediction.plan) == PREDICTION_MANIFEST
    ready = gen.check_private(prediction, lambda j, d: predict.validate(j, d, arms, pairs), predict.audit)
    probes = {tuple(e["job"]): e["row"] for e in ready["jobs"]}
    jobs = schedule(pairs)
    assert len(jobs) == 216 and len(pairs) == 54 and len(probes) == 432
    assert [sum(t == track for t, _ in pairs) for track in gen.TRACKS] == [8, 7, 6, 3, 8, 7, 1, 8, 6]
    assert Counter(q["b"] for q in pairs.values()) == {1000: 26, 2000: 24, 3000: 3, 4000: 1}
    for r, n in zip(gen.ARMS, (19, 54), strict=True):
        assert len({(t, q["b"], q["geometry"]["cut"][r]["prefix_sha256"]) for (t, _), q in pairs.items()}) == n
    reserves = [bound(pairs[job[:2]]) for job in jobs]
    assert max(reserves) == 13_714_855 < gen.CAP and sum(reserves) == 1_635_994_312
    files = [
        *prediction.manifest["files"],
        prediction.plan,
        prediction.ledger,
        prediction.target,
        *(prediction.row_path(i) for i in range(len(prediction.jobs))),
        PLAN,
        PLAN.with_name("incumbent-plan.md"),
        Path(__file__),
        WORKER,
        x.ROOT / "tools/acg_factorial_audit.py",
        x.ROOT / "tests/test_acg_blocks.py",
        x.ROOT / "tests/test_acg_blocks.mjs",
    ]
    manifest = x.make_manifest(
        PHASE,
        jobs,
        files,
        max_workers=4,
        plan_sha256=x.sha(PLAN),
        layout_plan_sha256=x.sha(gen.PLAN),
        incumbent_plan_sha256=x.sha(PLAN.with_name("incumbent-plan.md")),
        generation_sha256=prediction.manifest["parameters"]["generation_sha256"],
        qualification_sha256=prediction.manifest["parameters"]["qualification_sha256"],
        prediction_sha256=PREDICTION,
        prediction_manifest=PREDICTION_MANIFEST,
        cap=gen.CAP,
        guides=list(predict.GUIDES),
        guide="source",
        h=8000,
        block_ms=4000,
        orders=list(ORDERS),
        reserve_with_checks=sum(reserves),
    )
    return x.FixedStudy(PHASE, manifest), inputs, arms, streams, pairs, probes


def payload(job, records, streams, pairs):
    pair = job[:2]
    assert job[2] in gen.ARMS and job[3] in ORDERS and pairs[pair]["eligible"]
    return dict(
        **dict(zip(KEYS, job, strict=True)),
        pair={arm: records[arm]["row"] for arm in gen.ARMS},
        stream=streams[pair]["recovery"],
        b=pairs[pair]["b"],
        cap=gen.CAP,
    )


def other(receiver):
    return next(a for a in gen.ARMS if a != receiver)


def digest(v):
    return isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v) is not None


def check_mix(row, geom, probes):
    pair = row["track"], row["replicate"]
    r, order, hand = row["receiver"], row["order"], row["handoff"]
    b, frame = row["b"], hand["frame"]
    partner = other(r)
    assert row["donor"] == partner and row["prefix_sha256"] == geom["cut"][r]["prefix_sha256"]
    assigned = [r if code == "O" else partner for code in order]
    assert row["block_donors"] == assigned
    w, halves = geom["windows"]["8000"], row["source_blocks_sha256"]
    assert row["windows_sha256"] == {g: w[g] for g in predict.GUIDES}
    assert set(halves) == set(predict.GUIDES)
    assert all(len(arr) == 2 and all(map(digest, arr)) for arr in halves.values())
    selected = [halves[label][i] for i, label in enumerate(assigned)]
    assert row["block_sha256"] == selected and digest(row["lock_sha256"])
    for label in predict.GUIDES:
        assert (selected == halves[label]) == (row["lock_sha256"] == w[label])
    differences = row["between_tape_changes"]
    assert len(differences) == 2 and sum(differences) == w["differing_ticks"]
    for i, n in enumerate(differences):
        assert type(n) is int and 0 <= n <= 4000
        assert (halves["standard"][i] == halves["once"][i]) == (n == 0)
    elapsed, part = frame - b, order.index("B")
    played = [min(4000, elapsed), max(0, elapsed - 4000)]
    assert row["played_block_ticks"] == played and 0 <= elapsed <= 8000
    assert row["planned_borrowed_ticks"] == 4000 and row["planned_changed_ticks"] == differences[part]
    count, changed = played[part], row["actual_changed_ticks"]
    assert count == row["actual_borrowed_ticks"] and type(changed) is int
    assert max(0, differences[part] - (4000 - count)) <= changed <= min(count, differences[part])
    pure = row["pure_history_sha256"]
    assert set(pure) == set(gen.ARMS) and all(map(digest, pure.values()))
    assert (hand["input_sha256"] == pure[r]) == (changed == 0)
    for arm, mode in [(r, "own"), (partner, "exchange")]:
        probe = probes[*pair, r, mode, 8000]
        assert probe["prefix_sha256"] == row["prefix_sha256"] and probe["lock_sha256"] == w[arm]
        shared = hand["input_sha256"] == pure[arm]
        if elapsed == 8000:
            assert shared == (selected == halves[arm])
        if shared:
            assert probe["handoff"] == hand and probe["choice"] == row["choice"]
        if probe["handoff"]["frame"] == frame:
            assert probe["handoff"]["input_sha256"] == pure[arm]
    assert row["lock_matches_guide"] is (selected == halves["source"])
    match = geom["cut"][r]["matches_source"] and row["lock_matches_guide"]
    assert row["prefix_through_handoff_matches_guide"] is (match if row["path"] else None)


@lru_cache(maxsize=72)
def draw_counts(stream, limit):
    return pulse_counts(stream, math.ceil(limit / 1000))


def validate(job, data, arms, streams, pairs, probes):
    assert set(data) == {"row", "verification"}
    row, fresh = data["row"], data["verification"]
    assert tuple(row[k] for k in KEYS) == job
    pair, r = job[:2], job[2]
    q = pairs[pair]
    b, T = q["b"], q["base_ms"]
    limit, stop = T + 300, b + 8000
    assert q["eligible"] and row["h"] == 8000 and row["mode"] == "mixed" and row["guide"] == "source"
    assert row["stream"] == streams[pair]["recovery"] and row["cap"] == gen.CAP
    assert row["b"] == b and row["base_ms"] == row["guide_ms"] == T and row["limit_ms"] == limit
    assert row["guide_window_covers_final"] is True and row["cpu_us"] > 0 and row["wall_ms"] >= 0
    lengths, signatures = {"source": T}, {"source": row["guide_sha256"]}
    crossings = {"source": arms[*pair, "standard"]["verification"]["reference_crossings"]}
    for label in gen.ARMS:
        entry = arms[*pair, label]
        ref = entry["verification"]
        assert entry["row"]["verified"] and ref["fresh_process_verified"] and not ref["strict_violations"]
        assert ref["reference_crossings"] == crossings["source"]
        assert entry["row"]["source_sha256"] == signatures["source"]
        lengths[label] = entry["row"]["finish_ms"]
        crossings[label] = ref["candidate_crossings"]
        signatures[label] = entry["row"]["input_sha256"]
        assert stop < lengths[label] <= limit
    assert row["reference_ticks"] == sum(lengths.values())
    limits = row["checkpoint_limits"]
    assert limits == [t + 2000 for t in crossings["source"]]
    hand, path = row["handoff"], row["path"]
    frame, cp, early, locked = (hand[k] for k in ("frame", "checkpoint", "early", "finished_during_playback"))
    assert b <= frame <= stop and q["geometry"]["cut"][r]["checkpoint"] <= cp <= len(limits)
    assert -180 <= hand["heading_deg"] <= 180 and type(locked) is bool
    assert all(digest(hand[k + "_sha256"]) for k in ("input", "position", "state"))
    assert early is (not locked and cp < len(limits) and frame > limits[cp])
    assert early is (row["terminal"] == "deadline")
    assert (not path) == (early or locked)
    if early:
        assert frame == limits[cp] + 1
    elif locked:
        assert row["terminal"] == "finish"
    else:
        assert frame == stop
    check_mix(row, q["geometry"], probes)
    predict.check_choice(row["choice"], hand, lengths, crossings, signatures)
    counts = draw_counts(row["stream"], limit)
    assert row["draws"] == counts[stop // 1000] and counts[-1] < 100_000
    end = row["end_frame"]
    assert frame <= end <= limit
    ticks = row["reference_ticks"] + frame
    for i, d in enumerate(path):
        a = stop + 1000 * i
        assert d["a"] == a < limit and -1 <= d["index"] <= 128
        assert d["draws"] == counts[a // 1000 + 1]
        assert (d["index"] == -1) == (a == end)
        committed = min(1000, end - a)
        assert 0 <= committed and 129 + committed <= d["steps"] <= 129 * min(limit - a, 4000) + committed
        ticks += d["steps"]
    if not path:
        assert end == frame
    elif row["terminal"] == "no_candidate":
        assert end == path[-1]["a"]
    else:
        assert path[-1]["a"] < end <= path[-1]["a"] + 1000
        assert row["terminal"] == "finish" or (row["terminal"] == "limit" and end == limit)
    if row["terminal"] == "finish":
        assert end == row["finish_ms"] and fresh["reference_crossings"] == crossings["source"]
        assert [t for t in fresh["candidate_crossings"] if t <= b] == [t for t in crossings[r] if t <= b]
        assert cp == sum(t <= frame for t in fresh["candidate_crossings"])
        if locked:
            assert row["input_sha256"] == hand["input_sha256"]
    reserve = row["reference_ticks"] + stop + math.ceil((limit - stop) / 1000) * 517_000
    direct = T + 3 * row["finish_ms"] if row["finish_ms"] is not None else 0
    assert row["ticks"] == ticks <= reserve
    assert ticks + direct <= reserve + T + 3 * limit <= bound(q) <= gen.CAP
    return gen.verified(row, fresh, limit)


def audit(entries):
    rows, pairs, draws = {}, {}, {}
    for entry in entries:
        key, row = tuple(entry["job"]), entry["row"]
        assert key not in rows
        rows[key] = row
        baseline = pairs.setdefault(key[:2], row)
        for field in (
            "b",
            "base_ms",
            "stream",
            "reference_ticks",
            "guide_sha256",
            "draws",
            "checkpoint_limits",
            "windows_sha256",
            "source_blocks_sha256",
            "between_tape_changes",
        ):
            assert baseline[field] == row[field]
        for d in row["path"]:
            assert draws.setdefault((*key[:2], d["a"]), d["draws"]) == d["draws"]
    assert list(rows) == schedule(pairs)
    for pair in pairs:
        for r in gen.ARMS:
            ob, bo = (rows[*pair, r, o] for o in ORDERS)
            cross = rows[*pair, other(r), "BO"]
            assert ob["prefix_sha256"] == bo["prefix_sha256"] != cross["prefix_sha256"]
            for field in ("block_donors", "block_sha256", "lock_sha256"):
                assert ob[field] == cross[field]
            assert (ob["lock_sha256"] == bo["lock_sha256"]) == (sum(ob["between_tape_changes"]) == 0)
            if ob["handoff"]["input_sha256"] == bo["handoff"]["input_sha256"]:
                for field in ("handoff", "choice", "path", "ticks", "terminal", "finish_ms", "input_sha256"):
                    assert ob[field] == bo[field]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "seal", "run", "audit"])
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=4)
    args = parser.parse_args()
    os.chdir(x.ROOT)
    study, inputs, arms, streams, pairs, probes = prepare()

    def acquire(job):
        task = payload(job, inputs(job[:2]), streams, pairs)
        row = x.node(WORKER, task, timeout=3600)
        return dict(row=row, verification=gen.verify_recording(row))

    def check(job, data):
        return validate(job, data, arms, streams, pairs, probes)

    if args.action == "check":
        print(len(study.jobs), "mixed jobs,", len(study.manifest["files"]), "named inputs,", x.sha(PLAN))
    elif args.action == "seal":
        study.seal()
    elif args.action == "run":
        study.run(acquire, check, audit, workers=args.workers)
    else:
        result = gen.check_private(study, check, audit)
        print("All sealed files, private inputs and", len(result["jobs"]), "mixed jobs verified.")


if __name__ == "__main__":
    main()
