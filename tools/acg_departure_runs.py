"""Run the two first-departure controls. Never publish private job checkpoints."""

import argparse
import random
from pathlib import Path

if __package__:
    from . import acg_penalty_runs as study
else:
    import acg_penalty_runs as study

PLAN = study.ROOT / "docs/paper/acg2027/exchange/departure-plan.md"
JS = study.JS.with_name("acg_departure.mjs")
WORK = study.ROOT / "results/research/acg-exchange"
HISTORY = study.ROOT / "results/research/acg-dec24"
DEV = study.OUT / "development.json"
SPLITS = study.OUT / "splits.json"
CLOCK = study.OUT / "timing.json"
PRIOR = [HISTORY / f"swap-{t}.json" for t in study.DEV]
EXTRA = (PLAN, JS, Path(__file__).resolve(), DEV, SPLITS, CLOCK, *PRIOR)
PHASE = "departure"
ARMS = ("forced", "uniform")


def key(r):
    return r["track"], r["seed"], r["worker"]


def ordinal(k, size):
    name, seed, worker = k
    return random.Random(270000000 + 100000 * study.DEV.index(name) + 1000 * seed + worker).randrange(size)


def same_run(x, y):
    for field in ("path_sha256", "input_sha256", *study.OUTCOME, "decisions"):
        assert x[field] == y[field], field


def verify(row, scheme, once, measured, timing, prior):
    assert row["scheme"] == scheme
    for k in ("track", "seed", "worker", "base_ms", "stream", "prefix_sha256", "first_split"):
        assert row[k] == once[k], k
    assert (row["finish_ms"] is not None) == (row["verified"] is True)
    n = once["first_split"] // 1000 + 1
    assert row["decisions"][:n] == once["decisions"][:n]
    for a, b in zip(row["decisions"], once["decisions"], strict=False):
        assert a["draws"] == b["draws"] and a["s"] == b["s"]
    selected = row["selected"]
    assert len(selected["gate"]) == 129 and sum(selected["gate"]) == once["decisions"][n - 1]["gated"]
    assert timing["prefix_sha256"] == measured["prefix_sha256"] == once["prefix_sha256"]
    choices = [i for i, c in enumerate(timing["classes"]) if i == c and i > 0 and selected["gate"][i]]
    assert selected["eligible"] == choices and len(choices) == prior["n"]
    assert prior["once"] in choices and prior["once"] == once["decisions"][n - 1]["choices"][1]
    assert prior["forced"] == min(choices, key=lambda i: measured["scores"][i][0]) == selected["forced"]
    assert selected["ordinal"] == ordinal(key(once), len(choices))
    assert selected["index"] == (prior["forced"] if scheme == "forced" else choices[selected["ordinal"]])
    assert prior["forced"] != prior["once"]
    if selected["index"] == prior["once"]:
        same_run(once, row)


def inputs():
    assert study.digest(PLAN) == "ad1f98967d4a108e883703613c986a2dc1436b429193b86de964d4341128fa90"
    assert study.digest(DEV) == "13e862f7c9b5b8a5f2f1b0fbd8b00f40f5c18748fcb90c22f6f8ee356f9361ce"
    assert study.digest(SPLITS) == "a8614b2f21f838f69a44a7c8cedbccb6b85ebda813d7591f92d28ddaf610fed0"
    assert study.digest(CLOCK) == "775ada5fa9e3fd059781d5b8983affdd0c1f6fe8443bb592351728667509f6b7"
    data = study.read(DEV)
    once = {key(r): r for r in data["rows"] if r["scheme"] == "once"}
    measured = {key(r): r for r in study.read(SPLITS)["rows"]}
    timing = {key(r): r for r in study.read(CLOCK)["rows"]}
    known = {
        (t, r["seed"], r["worker"]): r
        for t, p in zip(study.DEV, PRIOR, strict=True)
        for r in study.read(p)["choices"]
        if r["worker"] < 8
    }
    assert len(once) == len(known) == 200 and len(timing) == len(measured) == 400
    return {k: dict(once=r, measured=measured[k], timing=timing[k], prior=known[k]) for k, r in once.items()}


def run(count):
    cases = inputs()
    for path, value in study.read(DEV)["provenance"]["hashes"].items():
        assert study.digest(study.ROOT / path) == value, path
    order = sorted(cases, key=lambda k: (-cases[k]["once"]["base_ms"], k))
    jobs = [(*k, arm) for k in order for arm in ARMS]
    seal = study.manifest(PHASE, study.DEV, jobs, EXTRA)

    def load(job):
        state = study.read(study.path_for(PHASE, *job))
        assert state["manifest_sha256"] == seal
        row = state["row"]
        assert (row["finish_ms"] is not None) == ("recording" in row)
        verify(row, job[-1], **cases[job[:3]])
        return row

    def launch(*job):
        start = study.now()
        k, scheme = job[:3], job[-1]
        case = cases[k]
        payload = dict(**case, scheme=scheme, ordinal=ordinal(k, case["prior"]["n"]))
        row = study.node(JS, payload=payload)
        verify(row, scheme, **case)
        study.write(study.path_for(PHASE, *job), dict(row=row, manifest_sha256=seal, start=start, end=study.now()))
        return row["ticks"]

    pending = []
    for job in jobs:
        if study.path_for(PHASE, *job).exists():
            load(job)
        else:
            pending.append(job)
    print(study.now(), "sealed", seal)
    study.launch(pending, count, launch)
    assert study.manifest(PHASE, study.DEV, jobs, EXTRA) == seal
    rows = [load(k) for k in jobs]
    for a, b in zip(rows[::2], rows[1::2], strict=True):
        assert key(a) == key(b)
        if a["selected"]["index"] == b["selected"]["index"]:
            same_run(a, b)
    verified = study.verify_finished(rows, count)
    for r in rows:
        r.pop("recording", None)
    study.write(
        WORK / "departure.json",
        dict(
            rows=rows,
            manifest_sha256=seal,
            verified=verified,
            hashes={str(p.relative_to(study.ROOT)): study.digest(p) for p in EXTRA},
        ),
    )
    print(study.now(), "validated", len(rows), "passes", sum(r["ticks"] for r in rows), "steps")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=12)
    args = parser.parse_args()
    assert args.jobs > 0
    run(args.jobs)
