"""Forensic replay of every original eight-second case that could not act after handoff."""

import argparse
from pathlib import Path

if __package__:
    from . import acg_deadline_runs as d
    from . import acg_exchange as x
else:
    import acg_deadline_runs as d
    import acg_exchange as x

s = d.s
PHASE = "stops"
JS = s.JS.with_name("acg_first_empty.mjs")
EXTRA = (JS, Path(__file__).resolve(), Path(d.__file__).resolve(), *d.EXTRA)


def schedule():
    old = d.comparisons()
    jobs = [k for k, r in old.items() if k[4:] == (8000, "exchange") and (not r["path"] or r["path"][0]["index"] < 0)]
    assert len(jobs) == 146
    return old, sorted(jobs)


def verify(row, k, prev, checkpoints):
    assert d.key(row) == k
    for field in ("ticks", "b", "terminal"):
        assert row[field] == prev[field]
    assert row["draws"] == (prev["path"][0]["draws"] if prev["path"] else prev["draws"])
    initial = row["initial"]
    assert initial["at"] == prev["prefix_ticks"]
    assert initial["late"] == (prev["terminal"] == "deadline")
    for stop in [initial, *row["stops"]]:
        j = stop["cp"]
        assert 0 <= j <= len(checkpoints)
        limit = checkpoints[j] + 2000 if j < len(checkpoints) else None
        assert stop["cutoff"] == limit and stop["late"] == (limit is not None and stop["at"] > limit)
    if initial["late"]:
        assert not row["stops"]
    else:
        assert sum(q["n"] for q in row["stops"]) == 129
        assert all(q["n"] > 0 and 0 < q["at"] - initial["at"] <= 4000 for q in row["stops"])
        assert sum((q["at"] - initial["at"]) * q["n"] for q in row["stops"]) == prev["path"][0]["steps"]


def run(acquire, count):
    old, jobs = schedule()
    times = s.read(s.AUDIT / "replay.json")["tracks"]
    _, arms = d.release.source()
    output = x.OUT / (PHASE + ".json")
    if acquire:
        seal = s.manifest(PHASE, s.DEV, jobs, EXTRA)

        def load(job):
            data = s.read(s.path_for(PHASE, *job))
            assert data["manifest_sha256"] == seal
            row = data["row"]
            verify(row, job, old[job], times[job[0]]["tas"][-1]["crossings"])
            return row

        def launch(*job):
            start = s.now()
            value = s.node(JS, payload=dict(original=old[job], pair=d.release.payload(job, arms)["pair"]))
            verify(value, job, old[job], times[job[0]]["tas"][-1]["crossings"])
            s.write(s.path_for(PHASE, *job), dict(row=value, manifest_sha256=seal, start=start, end=s.now()))
            return value["ticks"]

        todo = []
        for job in jobs:
            if s.path_for(PHASE, *job).exists():
                load(job)
            else:
                todo.append(job)
        print(s.now(), "sealed", seal)
        s.launch(todo, count, launch)
        assert s.manifest(PHASE, s.DEV, jobs, EXTRA) == seal
        meta = PHASE + "-manifest.json"
        (x.PROV / meta).write_bytes((s.RAW / meta).read_bytes())
        s.write(output, dict(rows=[load(k) for k in jobs], manifest_sha256=seal))
    data = s.read(output)
    assert x.manifest(PHASE, data["manifest_sha256"]) == jobs
    for r, k in zip(data["rows"], jobs, strict=True):
        verify(r, k, old[k], times[k[0]]["tas"][-1]["crossings"])
    early = sum(r["initial"]["late"] for r in data["rows"])
    n = sum(z["n"] for r in data["rows"] for z in r["stops"])
    late = sum(z["n"] for r in data["rows"] for z in r["stops"] if z["late"])
    assert early == 6 and n == 140 * 129
    print(
        early,
        "expired before release.",
        late,
        "of",
        n,
        "first candidates hit a deadline.",
        sum(r["ticks"] for r in data["rows"]),
        "ticks rechecked.",
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--collect", action="store_true")
    cli.add_argument("--jobs", type=int, default=2)
    args = cli.parse_args()
    assert args.jobs > 0
    run(args.collect, args.jobs)
