"""Collect the exploratory first-disagreement reconstruction under fixed local conditions."""

import argparse
from pathlib import Path

if __package__:
    from . import acg_penalty_runs as study
else:
    import acg_penalty_runs as study

PLAN = study.PLAN.with_name("split-plan.md")
REPORT = study.OUT / "development.json"
JS = study.JS.with_name("acg_split_check.mjs")
EXTRA = [PLAN, REPORT, JS, Path(__file__).resolve()]


def main(workers):
    assert study.digest(PLAN) == "f078d401a0db2aabb235db24d13f3829f65d8dd74a34a26a6480704a39ae0bb9"
    assert study.digest(REPORT) == "13e862f7c9b5b8a5f2f1b0fbd8b00f40f5c18748fcb90c22f6f8ee356f9361ce"
    jobs = study.dev_jobs()
    rows = study.read(REPORT)["rows"]
    frozen = {(r["track"], r["seed"], r["worker"]): r for r in rows if r["scheme"] == "relaxed"}
    assert len(frozen) == len(jobs) == 400
    assert all(frozen[j]["first_split"] in (0, 1000) for j in jobs)
    fingerprint = study.manifest("split", study.DEV, jobs, EXTRA)

    def replay(*job):
        path = study.path_for("split", *job)
        if not path.exists():
            start = study.now()
            out = study.node(JS, payload=frozen[job])
            study.write(path, dict(start=start, end=study.now(), manifest_sha256=fingerprint, row=out))
        packet = study.read(path)
        assert packet["manifest_sha256"] == fingerprint
        obs = packet["row"]
        assert (obs["track"], obs["seed"], obs["worker"]) == job
        assert obs["prefix_sha256"] == frozen[job]["prefix_sha256"]
        return obs["ticks"]

    print(study.now(), "sealed", fingerprint)
    study.launch(jobs, workers, replay)
    assert study.manifest("split", study.DEV, jobs, EXTRA) == fingerprint
    data = [study.read(study.path_for("split", *j))["row"] for j in jobs]
    assert len(data) == 400
    summary = dict(
        manifest_sha256=fingerprint,
        plan_sha256=study.digest(PLAN),
        source_sha256=study.digest(REPORT),
        sim_sha256=study.digest(JS),
        runner_sha256=study.digest(Path(__file__)),
        rows=data,
    )
    study.write(study.OUT / "splits.json", summary)
    print(study.now(), "Completed 400 first-split reconstructions", sum(r["ticks"] for r in data), "steps")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    assert args.jobs > 0
    main(args.jobs)
