"""Acquire the missing 12 windows on both openings in each eligible Nine pair."""

import argparse
import hashlib
import json
import math
import os
from itertools import product
from pathlib import Path

import acg_blocks as previous
import acg_fixed_runs as x
import acg_layout_generate as gen
import acg_layout_predict as predict
from acg_blocks import KEYS, bound, digest, draw_counts, other

PHASE = "layouts/segments"
PLAN = gen.PLAN.with_name("segments-plan.md")
PLAN_SHA = "38766f68d3338d9957f970e2879f2611773b736c3e86522a61f7b43b5fe81f84"
WORKER = x.ROOT / "tools/acg_segments.mjs"
SCHEDULE_SHA = "5e193d4ed5254c2b592caf05cde24b1ee4549b3f1d4280e7b6e00c1829f10da8"
PARENTS = {
    "blocks": "4b7e038b280a99e2b3bcb5705d9ad0bd7a2f657515fd7459aa0c88648162e84b",
    "recovery": "03d95a3cb0bdbbae178616dc76bbbdd57146d973f4a026c29c28195b6ad6d3cd",
}
SUPPLIERS = dict(zip("AB", gen.ARMS, strict=True))
ANCHORS = ("AAAA", "AABB", "BBAA", "BBBB")
ALL = tuple(map("".join, product("AB", repeat=4)))
ORDERS = tuple(v for v in ALL if v not in ANCHORS)


def schedule(pairs):
    ordered = sorted(pairs, key=lambda p: (-pairs[p]["base_ms"], p))
    return [(*p, r, order) for p in ordered for r in gen.ARMS for order in ORDERS]


def parent_rows():
    """Return the 432 earlier assignments with absolute donor codes, including exits."""
    rows = {}
    for phase, expected in PARENTS.items():
        path = x.OUT / "layouts" / phase / "results.json"
        assert x.sha(path) == expected
        data = x.read(path)
        assert data["completed"] and data["study"] == "layouts/" + phase
        for item in data["jobs"]:
            r = item["row"]
            if r["guide"] != "source" or r["h"] != 8000:
                continue
            who = r["receiver"]
            if phase == "blocks":
                sides = r["block_donors"]
            else:
                assert r["mode"] in ("own", "exchange")
                sides = [who if r["mode"] == "own" else other(who)] * 2
            absolute = "".join("AA" if a == "standard" else "BB" for a in sides)
            k = (r["track"], r["replicate"], who, absolute)
            assert k not in rows and absolute in ANCHORS
            rows[k] = r
    assert len(rows) == 432
    return rows


def prepare():
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    assert x.sha(PLAN) == PLAN_SHA
    prior, inputs, arms, streams, pairs, probes = previous.prepare()
    prior.check(full=True)
    assert len(pairs) == 54 and gen.ARMS == ("standard", "once")
    source = parent_rows()
    assert set(source) == {(*p, a, o) for p in pairs for a in gen.ARMS for o in ANCHORS}
    for (track, i, a, _), r in source.items():
        q = pairs[track, i]
        assert q["b"] == r["b"] and r["stream"] == streams[track, i]["recovery"]
        assert q["geometry"]["cut"][a]["prefix_sha256"] == r["prefix_sha256"]
    jobs = schedule(pairs)
    encoded = (json.dumps(jobs, separators=(",", ":")) + "\n").encode()
    assert len(jobs) == 1296 and hashlib.sha256(encoded).hexdigest() == SCHEDULE_SHA
    reserves = [bound(pairs[j[:2]]) for j in jobs]
    assert max(reserves) == 13_714_855 < gen.CAP and sum(reserves) == 9_815_965_872
    files = [
        *prior.manifest["files"],
        prior.plan,
        prior.ledger,
        PLAN,
        Path(__file__),
        WORKER,
        x.ROOT / "tests/test_acg_segments.mjs",
        x.ROOT / "tests/test_acg_segments.py",
        *(x.OUT / "layouts" / phase / "results.json" for phase in PARENTS),
        x.OUT / "layouts/qualification/results.json",
    ]
    manifest = x.make_manifest(
        PHASE,
        jobs,
        files,
        max_workers=8,
        plan_sha256=PLAN_SHA,
        parent_sha256=PARENTS,
        qualification_sha256=prior.manifest["parameters"]["qualification_sha256"],
        cap=gen.CAP,
        guide="source",
        h=8000,
        block_ms=2000,
        orders=list(ORDERS),
        max_steps=max(reserves),
        total_reserve=sum(reserves),
    )
    return x.FixedStudy(PHASE, manifest), inputs, arms, streams, pairs, probes, source


def payload(job, records, streams, pairs):
    p = job[:2]
    assert job[2] in gen.ARMS and job[3] in ORDERS and pairs[p]["eligible"]
    return dict(
        **dict(zip(KEYS, job, strict=True)),
        pair={a: records[a]["row"] for a in gen.ARMS},
        stream=streams[p]["recovery"],
        b=pairs[p]["b"],
        cap=gen.CAP,
    )


def check_mix(row, geom, probes, source):
    pair = row["track"], row["replicate"]
    b, arm, order, hand = row["b"], row["receiver"], row["order"], row["handoff"]
    assert arm in gen.ARMS and order in ORDERS
    assert row["donor"] == other(arm) and row["prefix_sha256"] == geom["cut"][arm]["prefix_sha256"]
    block = row["source_blocks_sha256"]
    halves = row["source_halves_sha256"]
    assert set(block) == set(predict.GUIDES) and all(len(v) == 4 and all(map(digest, v)) for v in block.values())
    w = geom["windows"]["8000"]
    assert row["windows_sha256"] == {name: w[name] for name in predict.GUIDES}
    anchors = {k: source[*pair, arm, k]["lock_sha256"] for k in ANCHORS}
    assert row["anchors_sha256"] == anchors
    prior = source[*pair, arm, "AABB"]
    assert halves == prior["source_blocks_sha256"]
    parts = row["between_tape_changes"]
    assert len(parts) == 4 and all(type(i) is int and 0 <= i <= 2000 for i in parts)
    assert [sum(parts[:2]), sum(parts[2:])] == prior["between_tape_changes"]
    assert sum(parts) == w["differing_ticks"]
    for i, v in enumerate(parts):
        assert (v == 0) == (block["standard"][i] == block["once"][i])
    donors = [SUPPLIERS[c] for c in order]
    selected = [block[name][i] for i, name in enumerate(donors)]
    assert row["block_donors"] == donors and row["block_sha256"] == selected
    assert digest(row["lock_sha256"])
    for name in predict.GUIDES:
        assert (selected == block[name]) == (row["lock_sha256"] == w[name])
    for name in ANCHORS:
        same = all(a == c or parts[i] == 0 for i, (a, c) in enumerate(zip(order, name, strict=True)))
        assert same == (row["lock_sha256"] == anchors[name])
    elapsed = hand["frame"] - b
    played = [max(0, min(2000, elapsed - 2000 * i)) for i in range(4)]
    taken = [i for i, d in enumerate(donors) if d != arm]
    assert row["played_block_ticks"] == played and sum(played) == elapsed
    assert row["planned_borrowed_ticks"] == 2000 * len(taken)
    assert row["planned_changed_ticks"] == sum(parts[i] for i in taken)
    assert row["actual_borrowed_ticks"] == sum(played[i] for i in taken)
    low = sum(max(0, parts[i] + played[i] - 2000) for i in taken)
    high = sum(min(parts[i], played[i]) for i in taken)
    assert type(row["actual_changed_ticks"]) is int and low <= row["actual_changed_ticks"] <= high
    pure = row["pure_history_sha256"]
    assert set(pure) == set(gen.ARMS) and all(map(digest, pure.values()))
    assert (hand["input_sha256"] == pure[arm]) == (row["actual_changed_ticks"] == 0)
    for name, mode in [(arm, "own"), (other(arm), "exchange")]:
        probe = probes[*pair, arm, mode, 8000]
        assert probe["prefix_sha256"] == row["prefix_sha256"] and probe["lock_sha256"] == w[name]
        if probe["handoff"]["frame"] == hand["frame"]:
            assert probe["handoff"]["input_sha256"] == pure[name]
        if elapsed == 8000:
            assert (selected == block[name]) == (hand["input_sha256"] == pure[name])
    assert row["lock_matches_guide"] is (selected == block["source"])
    match = geom["cut"][arm]["matches_source"] and row["lock_matches_guide"]
    assert row["prefix_through_handoff_matches_guide"] is (match if row["path"] else None)


def validate(job, data, arms, streams, pairs, probes, source):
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
    check_mix(row, q["geometry"], probes, source)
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


def audit(entries, source):
    rows = dict(source)
    for e in entries:
        key = tuple(e["job"])
        assert key not in rows
        rows[key] = e["row"]
    pairs = {k[:2]: r for k, r in rows.items()}
    assert len(pairs) == 54 and [tuple(e["job"]) for e in entries] == schedule(pairs)
    for p in pairs:
        base = rows[*p, gen.ARMS[0], ORDERS[0]]
        draws = {}
        for arm in gen.ARMS:
            played, planned = {}, {}
            for pattern in ALL:
                r = rows[*p, arm, pattern]
                for field in (
                    "b",
                    "base_ms",
                    "stream",
                    "reference_ticks",
                    "guide_sha256",
                    "draws",
                    "checkpoint_limits",
                ):
                    assert r[field] == base[field]
                for d in r["path"]:
                    assert draws.setdefault(d["a"], d["draws"]) == d["draws"]
                assert r["lock_sha256"] == rows[*p, other(arm), pattern]["lock_sha256"]
                if pattern in ORDERS:
                    for field in (
                        "windows_sha256",
                        "source_blocks_sha256",
                        "source_halves_sha256",
                        "between_tape_changes",
                        "anchors_sha256",
                    ):
                        assert r[field] == base[field]
                obs = tuple(
                    r[k]
                    for k in (
                        "handoff",
                        "choice",
                        "path",
                        "ticks",
                        "terminal",
                        "finish_ms",
                        "end_frame",
                        "input_sha256",
                    )
                )
                # Equal histories for a given receiving opening face the same draw schedule.
                assert played.setdefault(r["handoff"]["input_sha256"], obs) == obs
                assert planned.setdefault(r["lock_sha256"], obs) == obs
            assert len(planned) == 2 ** sum(v > 0 for v in base["between_tape_changes"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "seal", "run", "audit"])
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=2)
    args = parser.parse_args()
    os.chdir(x.ROOT)
    study, inputs, arms, streams, pairs, probes, source = prepare()

    def acquire(job):
        task = payload(job, inputs(job[:2]), streams, pairs)
        row = x.node(WORKER, task, timeout=5400)
        return dict(row=row, verification=gen.verify_recording(row))

    def check(job, data):
        return validate(job, data, arms, streams, pairs, probes, source)

    def finish(entries):
        return audit(entries, source)

    if args.action == "check":
        print(len(study.jobs), "jobs", len(study.manifest["files"]), "named inputs", x.sha(PLAN))
    elif args.action == "seal":
        study.seal()
    elif args.action == "run":
        study.run(acquire, check, finish, workers=args.workers)
    else:
        result = gen.check_private(study, check, finish)
        print("Verified all inputs and", len(result["jobs"]), "four-block assignments.")


if __name__ == "__main__":
    main()
