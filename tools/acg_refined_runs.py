"""Run the post hoc Refined Once sensitivity check on exactly the 200 old paired streams.

Private jobs contain inputs. Only the reduced output and original fixed-pool
records are required for the public numerical checks.
"""

import argparse
from pathlib import Path

if __package__:
    from . import acg_penalty_runs as study
else:
    import acg_penalty_runs as study

PLAN = study.PLAN.with_name("refined-plan.md")
DEV = study.OUT / "development.json"
SPLITS = study.OUT / "splits.json"
CLOCK = study.OUT / "timing.json"
JS = study.JS.with_name("acg_refined.mjs")
EXTRA = (PLAN, DEV, SPLITS, CLOCK, JS, JS.with_name("acg_time_check.mjs"), Path(__file__).resolve())
PHASE = "refined"


def key(r):
    return r["track"], r["seed"], r["worker"]


def selected(once, timing):
    decision = once["decisions"][once["first_split"] // 1000]
    index = timing["refined_winners"][1]
    choice = timing["classes"][index]
    assert choice != decision["choices"][0]
    return dict(index=index, choice=choice, changed=choice != decision["choices"][1])


def verify(row, once, timing):
    assert row["selected"] == selected(once, timing)
    assert row["scheme"] == "refined"
    for k in ("track", "seed", "worker", "base_ms", "stream", "prefix_sha256", "first_split"):
        assert row[k] == once[k], k
    assert (row["finish_ms"] is not None) == (row["verified"] is True) == ("recording" in row)
    n = once["first_split"] // 1000 + 1
    assert row["decisions"][:n] == once["decisions"][:n]
    for a, b in zip(row["decisions"], once["decisions"], strict=False):
        assert a["draws"] == b["draws"] and a["s"] == b["s"]
    if not row["selected"]["changed"]:
        for k, v in once.items():
            if k not in {"scheme", "wall_ms", "cpu_us"}:
                assert row[k] == v, k


def run(count):
    assert study.digest(PLAN) == "82508e93f530a75d68fd9a24fb995c0bf4718979efcbc0432b9dde34de4f29ca"
    assert study.digest(DEV) == "13e862f7c9b5b8a5f2f1b0fbd8b00f40f5c18748fcb90c22f6f8ee356f9361ce"
    assert study.digest(SPLITS) == "a8614b2f21f838f69a44a7c8cedbccb6b85ebda813d7591f92d28ddaf610fed0"
    assert study.digest(CLOCK) == "775ada5fa9e3fd059781d5b8983affdd0c1f6fe8443bb592351728667509f6b7"
    data = study.read(DEV)
    for path, value in data["provenance"]["hashes"].items():
        assert study.digest(study.ROOT / path) == value, path
    clock = study.read(CLOCK)
    assert study.digest(EXTRA[-2]) == clock["sim_sha256"]
    once = {key(r): r for r in data["rows"] if r["scheme"] == "once"}
    measured = {key(r): r for r in study.read(SPLITS)["rows"]}
    timing = {key(r): r for r in clock["rows"]}
    assert len(once) == 200 and len(measured) == len(timing) == 400
    changed = {k for k, r in once.items() if selected(r, timing[k])["changed"]}
    sentinels = [min(k for k in once if k[0] == t and k not in changed) for t in study.DEV]
    assert len(changed) == 84 and len(sentinels) == 5

    def order(job):
        return -once[job]["base_ms"], job

    jobs = sorted(sentinels, key=order, reverse=True) + sorted(changed, key=order)
    fingerprint = study.manifest(PHASE, study.DEV, jobs, EXTRA)

    def load(job):
        state = study.read(study.path_for(PHASE, *job))
        assert state["manifest_sha256"] == fingerprint
        verify(state["row"], once[job], timing[job])
        return state["row"]

    def launch(*job):
        start = study.now()
        payload = dict(once=once[job], measured=measured[job], timing=timing[job])
        row = study.node(JS, payload=payload)
        verify(row, once[job], timing[job])
        study.write(
            study.path_for(PHASE, *job), dict(start=start, end=study.now(), manifest_sha256=fingerprint, row=row)
        )
        return row["ticks"]

    print(study.now(), "sealed", fingerprint)
    pending = []
    for job in jobs:
        if study.path_for(PHASE, *job).exists():
            load(job)
        else:
            pending.append(job)
    study.launch(pending, count, launch)
    assert study.manifest(PHASE, study.DEV, jobs, EXTRA) == fingerprint
    rows = [load(k) for k in jobs]
    verified = study.verify_finished(rows, count)
    for r in rows:
        r.pop("recording", None)
    report = dict(
        rows=rows,
        manifest_sha256=fingerprint,
        verified=verified,
        hashes={str(p.relative_to(study.ROOT)): study.digest(p) for p in EXTRA},
    )
    study.write(study.OUT / "refined.json", report)
    print(study.now(), "validated", len(rows), "additional passes, total steps", sum(r["ticks"] for r in rows))


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--jobs", type=int, default=2)
    jobs = args.parse_args().jobs
    assert jobs > 0
    run(jobs)
