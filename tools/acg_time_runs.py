"""Reconstruct prior pools and retain local time refinements. No outcomes enter search."""

from pathlib import Path

if __package__:
    from . import acg_penalty_runs as study
else:
    import acg_penalty_runs as study

PLAN = study.PLAN.with_name("timing-plan.md")
DEV = study.OUT / "development.json"
PREVIOUS = study.OUT / "splits.json"
JS = study.JS.with_name("acg_time_check.mjs")
EXTRA = [PLAN, DEV, PREVIOUS, JS, Path(__file__).resolve()]


def key(r):
    return r["track"], r["seed"], r["worker"]


def main():
    assert study.digest(PLAN) == "65e234799655d6cc3f97cdd539f2e614abcc9873ba5889bb6d6c0b3408d1ebd9"
    assert study.digest(DEV) == "13e862f7c9b5b8a5f2f1b0fbd8b00f40f5c18748fcb90c22f6f8ee356f9361ce"
    assert study.digest(PREVIOUS) == "a8614b2f21f838f69a44a7c8cedbccb6b85ebda813d7591f92d28ddaf610fed0"
    jobs = study.dev_jobs()
    frozen = {key(r): r for r in study.read(DEV)["rows"] if r["scheme"] == "relaxed"}
    measured = {key(r): r for r in study.read(PREVIOUS)["rows"]}
    assert len(frozen) == len(jobs) == len(measured) == 400
    fingerprint = study.manifest("timing", study.DEV, jobs, EXTRA)

    def replay(*job):
        path = study.path_for("timing", *job)
        if not path.exists():
            start = study.now()
            out = study.node(JS, payload=dict(frozen=frozen[job], measured=measured[job]))
            study.write(path, dict(start=start, end=study.now(), manifest_sha256=fingerprint, row=out))
        raw = study.read(path)
        assert raw["manifest_sha256"] == fingerprint
        obs = raw["row"]
        assert key(obs) == job
        assert obs["prefix_sha256"] == frozen[job]["prefix_sha256"]
        return obs["ticks"]

    print(study.now(), "sealed", fingerprint)
    study.launch(jobs, 1, replay)
    assert study.manifest("timing", study.DEV, jobs, EXTRA) == fingerprint
    rows = [study.read(study.path_for("timing", *j))["row"] for j in jobs]
    summary = dict(
        manifest_sha256=fingerprint,
        plan_sha256=study.digest(PLAN),
        source_sha256=study.digest(PREVIOUS),
        sim_sha256=study.digest(JS),
        runner_sha256=study.digest(Path(__file__)),
        rows=rows,
    )
    study.write(study.OUT / "timing.json", summary)
    print(study.now(), "Verified all pools, cost", sum(r["ticks"] for r in rows), "steps")


if __name__ == "__main__":
    main()
