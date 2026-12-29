"""Evaluate selective short scoring only after the original planner has no choice."""

import argparse
import math
import os
from collections import Counter
from pathlib import Path

import acg_fixed_runs as x
import acg_release_runs as release

BASE = "fallback"
FIELDS = ("track", "seed", "worker", "receiver", "h", "mode")
SCRIPT = x.ROOT / "tools/acg_fallback.mjs"
VERIFY = x.ROOT / "tools/acg_pruning_verify.mjs"
PLAN = x.DOC / BASE / "protocol.md"
ORIGINAL = release.OUT / "release.json"
STOPS = release.OUT / "stops.json"
CAP = 24_000_000


def key(r):
    return tuple(r[k] for k in FIELDS)


def bound(row, after=False):
    a = row["end_frame"] if after else row["b"] + row["h"]
    limit = row["base_ms"] + 300
    if after and row["terminal"] != "no_candidate":
        return 0
    start = min(1000, limit - a) if after else row["base_ms"] + a
    return start + sum(
        129 * min(4000, limit - t) + min(1000, limit - t) for t in range(a + (1000 if after else 0), limit, 1000)
    )


def prepare():
    if not __debug__:
        raise RuntimeError("Integrity checks require standard Python")
    pairs, arms = release.source()
    old = {}
    for row in x.read(ORIGINAL)["rows"]:
        if row["control"] or row["h"] not in (3000, 8000):
            continue
        job = key(row)
        release.verify(row, job, pairs, arms)
        assert job not in old
        old[job] = row
    assert len(old) == 976 and x.sha(ORIGINAL) == "55e96c7432a82038f25a91cdc8bd1e2b5c036d66b8ce6802cb6979e758f3946e"
    assert max(map(bound, old.values())) == 23_094_334
    assert Counter(r["terminal"] for r in old.values()) == dict(finish=591, limit=98, deadline=6, no_candidate=281)
    selected = {}
    early, empty = [], []
    for j in sorted(old, key=lambda j: (j[1], j[2], int(j[3] == "once"))):
        term = old[j]["terminal"]
        if term == "no_candidate":
            empty.append(j)
        elif term == "deadline":
            early.append(j)
        else:
            selected.setdefault((j[0], j[4], j[5]), j)
    assert len(selected) == 19 and ("winter-3", 8000, "exchange") not in selected
    controls = early + list(selected.values())
    assert Counter(old[j]["terminal"] for j in controls) == dict(deadline=6, limit=6, finish=13)
    stops = {key(r): r for r in x.read(STOPS)["rows"]}
    assert len(stops) == 146 and set(stops) == set(early + [j for j in empty if len(old[j]["path"]) == 1])
    scheduled = controls + empty
    assert sum(old[j]["ticks"] for j in scheduled) == 858_468_795
    assert sum(bound(old[j], True) for j in scheduled) == 3_215_061_593
    assert sum(bound(old[j]) for j in scheduled) == 4_200_982_552
    files = [
        *x.baseline_files(release.study.DEV),
        PLAN,
        SCRIPT,
        VERIFY,
        Path(__file__),
        Path(release.study.__file__),
        x.ROOT / "tools/acg_fallback_policy.mjs",
        x.ROOT / "tools/acg_pruning_contract.mjs",
        x.ROOT / "tests/test_acg_fallback.mjs",
        *release.EXTRA,
        ORIGINAL,
        STOPS,
        *[release.study.path_for("dev", *k) for k in pairs],
    ]
    result = {}
    for phase, jobs in (("controls", controls), ("empty", empty)):
        folder = f"{BASE}/{phase}"
        jobs.sort(key=lambda j: (-old[j]["ticks"], j))
        manifest = x.make_manifest(
            folder,
            jobs,
            files,
            max_workers=6,
            step_cap=CAP,
            plan_sha256=x.sha(PLAN),
            original_sha256=x.sha(ORIGINAL),
            stops_sha256=x.sha(STOPS),
            previous_ticks=sum(old[j]["ticks"] for j in jobs),
            max_extra_ticks=sum(bound(old[j], True) for j in jobs),
            max_ticks=sum(bound(old[j]) for j in jobs),
        )
        result[phase] = x.FixedStudy(folder, manifest)
    return result, pairs, arms, old, stops


def acquire(job, arms):
    row = x.node(SCRIPT, release.payload(job, arms), timeout=3600)
    verification = x.node(VERIFY, row, timeout=300) if row["finish_ms"] is not None else None
    return dict(row=row, verification=verification)


def check_pool(d, limit, deadlines):
    a = d["a"]
    c = min(limit, a + 1000)
    e = min(limit, c + 3000)
    assert 0 <= d["long_count"] <= d["short_count"] <= 129
    for n, i in [("long_count", "ordinary_index"), ("short_count", "short_index")]:
        assert -1 <= d[i] <= 128 and (d[n] > 0) == (d[i] >= 0)
    assert d["index"] == (d["ordinary_index"] if d["long_count"] else d["short_index"])
    assert 129 <= d["pool_steps"] <= 129 * (e - a)
    if d["long_count"]:
        assert d["slots"] is None and d["distinct_planned_segments"] is None
        return
    slots = d["slots"]
    assert [s["index"] for s in slots] == list(range(129))
    assert 1 <= d["distinct_planned_segments"] <= 129
    assert len({s["representative"] for s in slots}) == d["distinct_planned_segments"]
    live = []
    for s in slots:
        assert s["cp"] >= d["cp_start"] and s["deadline"] == deadlines[s["cp"]]
        assert a < s["frame"] < e and s["frame"] > s["deadline"] and s["frame"] != c
        assert 0 <= s["representative"] <= s["index"]
        rep = slots[s["representative"]]
        assert rep["representative"] == s["representative"] and rep["score_at_commitment"] == s["score_at_commitment"]
        value = s["score_at_commitment"]
        assert (value is not None) == (s["frame"] > c)
        if value is not None:
            assert math.isfinite(value)
            live.append((value, s["index"]))
    assert d["pool_steps"] == sum(s["frame"] - a for s in slots)
    assert len(live) == d["short_count"]
    assert min(live, default=(None, -1))[1] == d["short_index"]


def validate(job, data, pairs, arms, old, stops):
    row, proof = data["row"], data["verification"]
    release.verify(row, job, pairs, arms)
    assert key(row) == job and row["policy"] == "fallback" and row["cap"] == CAP
    prev = old[job]
    changed = prev["terminal"] == "no_candidate"
    for k in ("b", "prefix_ticks", "prefix_sha256", "lock_sha256", "stream", "draws", "base_ms", "release"):
        assert prev[k] == row[k], f"release mismatch {k}"
    assert len(row["playback_end_state_sha256"]) == 64 and len(row["path"]) >= len(prev["path"])
    assert prev["ticks"] <= row["ticks"] <= prev["ticks"] + bound(prev, True)
    assert row["ticks"] <= bound(row) <= CAP
    for p, q in zip(prev["path"], row["path"], strict=False):
        assert p["index"] == q["ordinary_index"]
        assert p["a"] == q["a"] and p["draws"] == q["draws"]
        assert p["steps"] == (q["pool_steps"] if p["index"] < 0 else q["steps"])
    if not changed:
        for k, v in prev.items():
            if k not in ("path", "cpu_us", "wall_ms"):
                assert row[k] == v, f"control mismatch {k}"
        assert len(row["path"]) == len(prev["path"])
    if job in stops:
        s = stops[job]
        assert s["initial"]["at"] == row["prefix_ticks"] and s["initial"]["cp"] == row["playback_end_cp"]
        assert row["checkpoint_limits"][s["initial"]["cp"]] == s["initial"]["cutoff"]
        if changed:
            counts = Counter((p["at"], p["cp"], p["cutoff"]) for p in s["stops"] for _ in range(p["n"]))
            assert counts == Counter((p["frame"], p["cp"], p["deadline"]) for p in row["path"][0]["slots"])
    limit = row["base_ms"] + 300
    deadlines = row["checkpoint_limits"]
    assert all((t + 1) % 1000 and t + 1 != limit for t in deadlines)
    assert len(row["playback_crossings"]) == row["playback_end_cp"] <= len(deadlines)
    assert sorted(row["playback_crossings"]) == row["playback_crossings"]
    assert all(0 < frame <= row["prefix_ticks"] for frame in row["playback_crossings"])
    start = row["prefix_ticks"]
    for cp, z in enumerate(row["committed_crossings"], row["playback_end_cp"]):
        assert z["cp"] == cp < len(deadlines) and start <= z["frame"] <= row["end_frame"]
        start = z["frame"]
    for d in row["path"]:
        check_pool(d, limit, deadlines)
        assert d["cp_start"] == row["playback_end_cp"] + sum(v["frame"] <= d["a"] for v in row["committed_crossings"])
        commit = min(1000, row["end_frame"] - d["a"])
        assert commit == d["steps"] - d["pool_steps"] and (d["index"] >= 0) == (commit > 0)
    if row["terminal"] == "no_candidate":
        assert row["end_frame"] == row["path"][-1]["a"]
    assert ("recording" in row) == (row["finish_ms"] is not None) == (proof is not None)
    if proof:
        assert proof["candidate_crossings"][: row["playback_end_cp"]] == row["playback_crossings"]
        assert proof["fresh_process_verified"] and not proof["strict_violations"]
        assert [t + 2000 for t in proof["reference_crossings"]] == deadlines
        assert [z["frame"] for z in row["committed_crossings"]] == proof["candidate_crossings"][
            row["playback_end_cp"] :
        ]
    return dict(
        row={k: v for k, v in row.items() if k != "recording"},
        verification=proof,
        acquisition_verifier_calls=int(proof is not None),
        acquisition_verification_replay_ticks=row["finish_ms"] or 0,
    )


def audit(entries):
    draws, limits = {}, {}
    for e in entries:
        r = e["row"]
        assert limits.setdefault(r["track"], r["checkpoint_limits"]) == r["checkpoint_limits"]
        for d in r["path"]:
            assert draws.setdefault((*e["job"][:3], d["a"]), d["draws"]) == d["draws"]


def check_private(study, check):
    seal = study.check(full=True)
    output, dispatch = x.read(study.target), x.read(study.ledger)
    assert dispatch["completed"] and output["completed"]
    assert dispatch["manifest_sha256"] == output["manifest_sha256"] == seal
    assert x.sha(study.target) == dispatch["result_sha256"]
    assert output["parameters"] == study.manifest["parameters"]
    for i, (job, e, s) in enumerate(zip(study.jobs, output["jobs"], dispatch["jobs"], strict=True)):
        private = x.read(study.row_path(i))
        assert s["private_sha256"] == x.sha(study.row_path(i)) and s["status"] == "completed"
        assert s["job"] == list(job) == private["job"] and private["manifest_sha256"] == seal
        assert e == dict(job=list(job), status="completed", wall_ms=s["wall_ms"], **check(job, private["data"]))
    audit(output["jobs"])
    print("Verified", len(study.jobs), "private and reduced records.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["seal", "controls", "empty", "audit"])
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    os.chdir(x.ROOT)
    studies, pairs, arms, old, stops = prepare()

    def check(job, data):
        return validate(job, data, pairs, arms, old, stops)

    if args.action == "seal":
        for study in studies.values():
            study.seal()
        return
    for study in studies.values():
        study.check(full=True)
    if args.action in ("empty", "audit"):
        check_private(studies["controls"], check)
    if args.action == "audit":
        check_private(studies["empty"], check)
        audit([e for study in studies.values() for e in x.read(study.target)["jobs"]])
        return
    studies[args.action].run(lambda job: acquire(job, arms), check, audit, args.workers)


if __name__ == "__main__":
    main()
