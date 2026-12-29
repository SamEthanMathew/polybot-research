"""Full eight-second 2 x 2 sensitivity study. Run from the repository root."""

import argparse
import os
from collections import Counter
from pathlib import Path

import acg_fixed_runs as fixed
import acg_release_runs as release


NAME = "short-panel"
SCRIPT = fixed.ROOT / "tools/acg_short_panel.mjs"
VERIFY = fixed.ROOT / "tools/acg_pruning_verify.mjs"
PLAN = fixed.DOC / NAME / "protocol.md"
PILOT = fixed.OUT / "pruning/pilot.json"
FIELDS = ("track", "seed", "worker", "receiver", "h", "mode", "cutoff")


def prepare():
    pairs, arms = release.source()
    jobs = [(*key, receiver, 8000, mode, cutoff)
            for key in sorted(pairs) for receiver in release.RECEIVERS
            for mode in ("exchange", "own") for cutoff in ("legacy", "disabled")]
    assert len(jobs) == 976
    files = fixed.baseline_files(release.study.DEV) + [
        PLAN, SCRIPT, VERIFY, PILOT, Path(__file__), Path(release.__file__), Path(release.study.__file__),
        fixed.ROOT / "tools/acg_pruning_contract.mjs", fixed.ROOT / "tools/acg_pruning_factorial_contract.mjs",
        *release.EXTRA, release.OUT / "stops.json", release.OUT / "stop_cases.csv",
        *[release.study.path_for("dev", *key) for key in sorted(pairs)],
    ]
    historical = {}
    for source, cutoff in (("release", "legacy"), ("deadline", "disabled")):
        path = release.OUT / f"{source}.json"
        files.append(path)
        for row in fixed.read(path)["rows"]:
            if row["h"] != 8000 or row["control"]:
                continue
            key = (*[row[k] for k in FIELDS[:-1]], cutoff)
            assert key not in historical
            historical[key] = row
    assert set(jobs) == set(historical)
    pilot = {tuple(e["job"][:6]) + ("legacy",): e["row"]
             for e in fixed.read(PILOT)["jobs"] if e["job"][-1] == "short"}
    assert len(pilot) == 4
    manifest = fixed.make_manifest(NAME, jobs, files, max_workers=6, cap=8000000, policy="short",
                                   historical_sha256={f:fixed.sha(release.OUT / f) for f in
                                                      ("release.json", "deadline.json", "stops.json")},
                                   plan_sha256=fixed.sha(PLAN))
    return fixed.FixedStudy(NAME, manifest), pairs, arms, historical, pilot


def acquire(job, arms):
    payload = release.payload(job[:6], arms)
    payload["cutoff"] = job[-1]
    row = fixed.node(SCRIPT, payload)
    verification = None
    if row["finish_ms"] is not None:
        verification = fixed.node(VERIFY, row, timeout=300)
    return dict(row=row, verification=verification)


def validate(job, data, pairs, arms, historical, pilot):
    row, verification = data["row"], data["verification"]
    assert tuple(row[k] for k in FIELDS) == job
    assert row["policy"] == "short" and row["cap"] == 8_000_000
    release.verify(row, job[:6], pairs, arms)
    old = historical[job]
    for k in ("stream", "base_ms", "b", "prefix_ticks", "prefix_sha256", "lock_sha256", "draws", "release"):
        assert row[k] == old[k], f"mismatch with original handoff: {k}"
    assert (row["terminal"] == "deadline") == (old["terminal"] == "deadline")
    for current, archived in zip(row["path"], old["path"]):
        assert current["a"] == archived["a"] and current["draws"] == archived["draws"]
    stop, limit = row["b"] + 8000, row["base_ms"] + 300
    assert row["ticks"] <= row["base_ms"] + stop + 130 * (limit - stop) <= row["cap"]
    for d in row["path"]:
        assert d["steps"] <= 130 * min(1000, limit - d["a"])
        assert 0 <= d["finite_expired"] <= d["expired_at_horizon"] <= 129
        assert 0 <= d["finite"] <= 129 and (d["finite"] > 0) == (d["index"] >= 0)
    assert len(row["playback_end_state_sha256"]) == 64
    last = row["prefix_ticks"]
    for i, crossing in enumerate(row["committed_crossings"], row["playback_end_cp"]):
        assert crossing["cp"] == i and last <= crossing["frame"] <= row["end_frame"]
        last = crossing["frame"]
    missing = row["terminal"] == "no_candidate"
    pool = row["final_pool"]
    assert missing == (pool is not None)
    if missing:
        assert job[-1] == "legacy"
        last_decision = row["path"][-1]
        assert last_decision["a"] == row["end_frame"]
        assert [x["index"] for x in pool] == list(range(129))
        assert all(x["deadline"] < x["frame"] < min(limit, row["end_frame"]+1000) for x in pool)
        assert sum(x["frame"] - row["end_frame"] for x in pool) == last_decision["steps"]
    assert (row["finish_ms"] is not None) == ("recording" in row) == (verification is not None)
    if verification:
        assert verification["fresh_process_verified"]
        assert job[-1] == "disabled" or not verification["strict_violations"]
        assert all(verification["candidate_crossings"][x["cp"]] == x["frame"] for x in row["committed_crossings"])
    if job in pilot:
        for k, previous in pilot[job].items():
            if k in ("cpu_us", "wall_ms"):
                continue
            if k == "path":
                assert [{a:b for a,b in p.items() if a != "finite_expired"} for p in row["path"]] == previous
            else:
                assert row[k] == previous
    return dict(row={k:v for k,v in row.items() if k != "recording"}, verification=verification,
                acquisition_verification_replay_ticks=row["finish_ms"] or 0,
                acquisition_verifier_calls=int(verification is not None), pilot_match=True if job in pilot else None)


def audit(entries):
    assert len(entries) == 976
    draws, states, locks = {}, {}, {}
    for e in entries:
        row = e["row"]
        key = tuple(e["job"][:3])
        for d in row["path"]:
            assert draws.setdefault((*key, d["a"]), d["draws"]) == d["draws"]
        if row["release"] is not None:
            assert states.setdefault(tuple(e["job"][:-1]), row["playback_end_state_sha256"]) == row["playback_end_state_sha256"]
        other = "once" if row["receiver"] == "standard" else "standard"
        tape = row["receiver"] if row["mode"] == "own" else other
        assert locks.setdefault((*key, tape), row["lock_sha256"]) == row["lock_sha256"]
    assert len(states) == 488 and len(locks) == 244
    assert sum(e["pilot_match"] is True for e in entries) == 4
    assert Counter(e["row"]["terminal"] for e in entries)["deadline"] == 6


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["seal", "run", "audit"])
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    os.chdir(fixed.ROOT)
    study, pairs, arms, historical, pilot = prepare()
    def check(job, data):
        return validate(job, data, pairs, arms, historical, pilot)
    if args.action == "seal":
        study.seal()
    elif args.action == "run":
        study.run(lambda job: acquire(job, arms), check, audit, args.workers)
    else:
        seal = study.check(full=True)
        public = fixed.read(study.target)
        dispatch = fixed.read(study.ledger)
        assert dispatch["completed"] and public["completed"] and dispatch["result_sha256"] == fixed.sha(study.target)
        assert public["manifest_sha256"] == seal == dispatch["manifest_sha256"]
        for i, (job, entry, status) in enumerate(zip(study.jobs, public["jobs"], dispatch["jobs"], strict=True)):
            assert entry["job"] == list(job) == status["job"] and status["status"] == entry["status"] == "completed"
            assert fixed.sha(study.row_path(i)) == status["private_sha256"]
            private = fixed.read(study.row_path(i))
            assert private["job"] == list(job) and private["manifest_sha256"] == seal
            assert entry == dict(job=list(job), status="completed", wall_ms=status["wall_ms"], **check(job, private["data"]))
        audit(public["jobs"])
        print("Rechecked seal, all 976 private/reduced pairs and common decision draws.")


if __name__ == "__main__":
    main()
