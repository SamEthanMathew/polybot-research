"""Uniform-cap repetition of every fixed case in the 8M exploratory grid."""

import argparse
import os
from pathlib import Path

import acg_fixed_runs as x
import acg_pruning_factorial_runs as f
import acg_pruning_factorial16_test as checks

NAME = "pruning-factorial-16m"
JS = x.ROOT / "tools/acg_pruning_factorial16_run.mjs"
PLAN = x.DOC / NAME / "protocol.md"
OLD = f.OUT / "factorial.json"
CAP = 16_000_000


def common(row):
    return {k:v for k,v in row.items() if k not in ("cap", "recording", "cpu_us", "wall_ms")}


def validate(job, data, orig, historical):
    row, check, old = data["row"], data["verification"], orig[job]
    fields = ("track", "seed", "worker", "receiver", "h", "mode", "policy", "cutoff")
    assert tuple(row[k] for k in fields) == job
    assert row["cap"] == CAP and row["terminal"] in ("no_candidate", "limit", "finish")
    assert row["ticks"] == row["base_ms"] + row["prefix_ticks"] + sum(p["steps"] for p in row["path"]) <= CAP
    assert (row["terminal"] == "finish") == ("recording" in row) == (check is not None) == (row["verified"] is True)
    if check:
        assert check["fresh_process_verified"] and row["finish_ms"] <= row["base_ms"] + 300
        assert row["cutoff"] == "disabled" or not check["strict_violations"]
    if old["terminal"] == "budget":
        n = len(old["path"])
        assert row["path"][:n] == old["path"] and len(row["path"]) > n
        assert row["path"][n]["a"] == old["end_frame"]
        assert row["base_ms"] + row["prefix_ticks"] + sum(p["steps"] for p in row["path"][:n]) == old["ticks"]
        for k in ("prefix_ticks", "prefix_sha256", "lock_sha256", "base_ms", "b", "stream", "draws"):
            assert row[k] == old[k]
    else:
        assert common(row) == common(old)
    prior = None
    if job[-2:] == ("original", "disabled"):
        prior = historical[job[:6]]
        for k in ("terminal", "finish_ms", "end_frame", "ticks", "input_sha256", "prefix_ticks",
                  "prefix_sha256", "lock_sha256", "base_ms", "b", "stream", "draws"):
            assert row[k] == prior[k]
        assert [{k:p[k] for k in ("a", "index", "steps", "draws")} for p in row["path"]] == prior["path"]
    return dict(row={k:v for k,v in row.items() if k != "recording"}, verification=check,
                prior_terminal=old["terminal"], matched_prior_decisions=len(old["path"]),
                historical_match=True if prior else None, acquisition_verifier_calls=int(check is not None),
                acquisition_verification_replay_ticks=row["finish_ms"] or 0)


def main():
    if not __debug__:
        raise RuntimeError("Run the standard interpreter with all checks enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["seal", "run"])
    args = parser.parse_args()
    os.chdir(x.ROOT)
    checks.test_cap_only()
    checks.test_bound()
    pairs, arms, source = f.prepare()
    old_seal = f.sealcheck(source)
    archived = x.read(OLD)
    assert archived["completed"] and archived["manifest_sha256"] == old_seal
    assert x.sha(OLD) == "6cb5705543a4351addd8a28d75eeaf8d523da027a32dd0a3206ad57071d82dac"
    reference = x.read(f.R / "results/research/acg-exchange/deadline.json")
    pilot = x.read(f.pilot.OUT / "pilot.json")
    historical = {tuple(r[k] for k in ("track", "seed", "worker", "receiver", "h", "mode")):r for r in reference["rows"]}
    old = {}
    for entry in archived["jobs"]:
        job = tuple(entry["job"])
        assert entry["status"] == "completed"
        assert entry["comparison"] == f.validate(entry["row"], job, pairs, arms, pilot, reference)
        old[job] = entry["row"]
    assert list(old) == f.SCHEDULE
    files = [*source["files"], PLAN, JS, Path(__file__), Path(checks.__file__), Path(x.__file__),
             OLD, f.RAW / "manifest.json", *x.baseline_files(f.pilot.S.DEV)]
    manifest = x.make_manifest(NAME, f.SCHEDULE, files, max_workers=1, cap=CAP,
                               original_sha256=x.sha(OLD), plan_sha256=x.sha(PLAN))
    study = x.FixedStudy(NAME, manifest)
    if args.action == "seal":
        study.seal()
        return

    def acquire(job):
        payload = f.pilot.release.payload(job[:6], arms)
        payload.update(policy=job[6], cutoff=job[7])
        row = x.node(JS, payload)
        check = x.node(f.pilot.VERIFY, row, timeout=300) if row["finish_ms"] is not None else None
        return dict(row=row, verification=check)

    def audit(rows):
        assert [tuple(e["job"]) for e in rows] == f.SCHEDULE
        assert sum(e["historical_match"] is True for e in rows) == 4
        assert sum(e["prior_terminal"] == "budget" for e in rows) == 2
        assert f.sealcheck(source) == old_seal

    study.run(acquire, lambda job, data:validate(job, data, old, historical), audit)


if __name__ == "__main__":
    main()
