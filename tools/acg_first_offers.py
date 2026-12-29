"""Repeat just the Partner first decisions to count offered and finite exclusive edits."""

import argparse
from pathlib import Path

if __package__:
    from . import acg_clock_audit as pools
    from . import acg_exchange as x
else:
    import acg_clock_audit as pools
    import acg_exchange as x

c, s = pools.c, pools.s
PHASE = "offers"
JS = s.JS.with_name("acg_first_offers.mjs")
PLAN = c.PLAN.with_name("first-offers-plan.md")
PRIOR = x.OUT / "pools.json"
EXTRA = (PLAN, JS, Path(__file__).resolve(), Path(pools.__file__).resolve(), PRIOR, *pools.EXTRA)


def schedule():
    assert s.digest(PLAN) == "ca322870b8f3bc9bcc60db4d4fc9558f09e2363f87c7da759f2e5830eb8755ac"
    assert s.digest(PRIOR) == "be94d30fed28df80636a75c23e91245f96ce7ea52f4f45a75590dcd00277407e"
    pairs, arms = c.release.source()
    jobs = c.schedule(pairs, arms)
    audit = s.read(PRIOR)
    assert x.manifest("pools", audit["manifest_sha256"]) == jobs
    _, partner = c.comparisons()
    before = {}
    for k, r in zip(jobs, audit["rows"], strict=True):
        pools.verify(r, k, partner[k], pairs)
        assert partner[k]["centres"][0]["used"] == 1000
        before[k] = r["checks"][0]
    assert len(before) == 488
    return arms, jobs, partner, before


def verify(row, job, old, comparison):
    assert job == c.key(row)
    d = old["path"][0]
    for j in ("a", "index", "draws"):
        assert row[j] == d[j]
    assert d["a"] == old["b"] + old["h"]
    assert 0 <= row["index"] <= 128 and row["stream"] == old["stream"]
    assert row["ticks"] == old["base_ms"] + d["a"] + d["steps"]
    assert 0 <= row["beatsAligned"] <= row["finite"] <= row["distinct"] <= row["slots"] <= comparison["different"] <= 64
    assert row["distinct"] <= old["centres"][0]["unique"]
    assert row["finite"] <= row["totalFinite"] <= 129
    assert (row["slots"] == 0) == (row["distinct"] == 0)
    assert 1 <= row["totalFinite"] <= 129
    assert row["chosenExclusive"] is comparison["neither"]
    assert not row["chosenExclusive"] or row["beatsAligned"] > 0
    assert not row["exclusiveMinimum"] or (row["chosenExclusive"] and not row["sharedMinimum"])
    assert not row["chosenExclusive"] or row["exclusiveMinimum"] or row["sharedMinimum"]
    assert not row["sharedMinimum"] or row["finite"] > 0
    assert row["alignedSurvived"] or row["beatsAligned"] == row["finite"]
    if old["h"] == 0:
        assert row["totalFinite"] == 129
    assert "recording" not in row


def run(collect, count):
    arms, jobs, old, compare = schedule()
    where = x.OUT / (PHASE + ".json")
    if collect:
        seal = s.manifest(PHASE, s.DEV, jobs, EXTRA)

        def load(k):
            raw = s.read(s.path_for(PHASE, *k))
            assert raw["manifest_sha256"] == seal
            row = raw["row"]
            verify(row, k, old[k], compare[k])
            return row

        def launch(*k):
            pair = c.release.payload(k, arms)["pair"]
            start = s.now()
            result = s.node(JS, payload=dict(pair=pair, previous=old[k], comparison=compare[k]))
            verify(result, k, old[k], compare[k])
            s.write(s.path_for(PHASE, *k), dict(row=result, manifest_sha256=seal, start=start, end=s.now()))
            return result["ticks"]

        todo = []
        for k in jobs:
            if s.path_for(PHASE, *k).exists():
                load(k)
            else:
                todo.append(k)
        print(s.now(), "sealed", seal)
        s.launch(todo, count, launch)
        assert s.manifest(PHASE, s.DEV, jobs, EXTRA) == seal
        meta = PHASE + "-manifest.json"
        (x.PROV / meta).write_bytes((s.RAW / meta).read_bytes())
        s.write(where, dict(rows=[load(k) for k in jobs], manifest_sha256=seal))
    data = s.read(where)
    assert x.manifest(PHASE, data["manifest_sha256"]) == jobs
    for r, k in zip(data["rows"], jobs, strict=True):
        verify(r, k, old[k], compare[k])
    print(s.now(), len(jobs), "first decisions,", sum(r["ticks"] for r in data["rows"]), "diagnostic steps")
    return data["rows"]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--collect", action="store_true")
    cli.add_argument("--jobs", type=int, default=2)
    args = cli.parse_args()
    assert args.jobs > 0
    run(args.collect, args.jobs)
