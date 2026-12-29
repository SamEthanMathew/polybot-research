"""Check the original Partner choices against both other candidate pools at its own states."""

import argparse
from pathlib import Path

if __package__:
    from . import acg_clock_runs as c
else:
    import acg_clock_runs as c

s, release = c.s, c.release
PHASE = "pools"
OUT = release.OUT
JS = s.JS.with_name("acg_clock_audit.mjs")
EXTRA = (JS, Path(__file__).resolve(), *c.EXTRA)


def verify(row, job, prior, pairs):
    assert c.key(row) == job and row["stream"] == prior["stream"]
    for field in ("terminal", "end_frame", "input_sha256", "b"):
        assert row[field] == prior[field]
    assert len(bytes.fromhex(row["hash"])) == 32
    if prior["finish_ms"] is not None:
        assert row["input_sha256"] == row["hash"]
    assert row["draws"] == (prior["path"][-1]["draws"] if prior["path"] else prior["draws"])
    total = row["end_frame"] + prior["base_ms"]
    assert total <= row["ticks"] <= total + len(prior["path"]) * 4000
    for d, prev, decision in zip(row["checks"], prior["centres"], prior["path"], strict=True):
        assert d["a"] == prev["a"] == decision["a"]
        assert 0 <= d["different"] <= 64
        assert d["neither"] == (prev["new_used"] and d["outsideClock"])
        assert not d["outsideClock"] or (prev["used"] > 0 and prev["seeded"] and d["different"] > 0)
        if not pairs[job[:3]][c.partner(job)]["changed"]:
            assert d["different"] == 0 and not d["outsideClock"]


def run(count):
    pairs, arms = release.source()
    jobs = c.schedule(pairs, arms)
    _, prior = c.comparisons()
    seal = s.manifest(PHASE, s.DEV, jobs, EXTRA)

    def load(job):
        raw = s.read(s.path_for(PHASE, *job))
        assert raw["manifest_sha256"] == seal
        row = raw["row"]
        verify(row, job, prior[job], pairs)
        return row

    def launch(*job):
        start = s.now()
        row = s.node(JS, payload=dict(pair=release.payload(job, arms)["pair"], previous=prior[job]))
        verify(row, job, prior[job], pairs)
        s.write(s.path_for(PHASE, *job), dict(row=row, manifest_sha256=seal, start=start, end=s.now()))
        return row["ticks"]

    todo = []
    for k in jobs:
        if s.path_for(PHASE, *k).exists():
            load(k)
        else:
            todo.append(k)
    print(s.now(), "sealed", seal)
    s.launch(todo, count, launch)
    rows = [load(k) for k in jobs]
    assert s.manifest(PHASE, s.DEV, jobs, EXTRA) == seal
    s.write(
        OUT / f"{PHASE}.json",
        dict(rows=rows, manifest_sha256=seal, hashes={str(p.relative_to(s.ROOT)): s.digest(p) for p in EXTRA}),
    )
    print(s.now(), "validated", len(rows), "choice reconstructions", sum(r["ticks"] for r in rows), "steps")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    assert args.jobs > 0
    run(args.jobs)
