"""Characterize the 122 original pairs and run the two fixed-action controls."""

import argparse
from pathlib import Path

if __package__:
    from . import acg_release_runs as release
else:
    import acg_release_runs as release

s = release.study
OUT = release.OUT
PLAN = release.PLAN.with_name("cut-checks-plan.md")
PHASE = "cuts"
JS = s.JS.with_name("acg_cut_checks.mjs")
EXTRA = (
    PLAN,
    JS,
    Path(__file__).resolve(),
    Path(release.__file__).resolve(),
    s.JS.with_name("acg_late.mjs"),
    PLAN.with_name("late-plan.md"),
    *(OUT / f"late-{t}.json" for t in s.DEV),
    *release.EXTRA,
)


def schedule(pairs):
    assert s.digest(PLAN) == "53fee9c81b45dd07a956884dfe9d968b9631bd2719968fa438b688d11548d8d0"
    records = {}
    for t in s.DEV:
        data = s.read(OUT / f"late-{t}.json")
        assert data["script"] == s.digest(s.JS.with_name("acg_late.mjs"))
        assert data["plan"] == s.digest(PLAN.with_name("late-plan.md"))
        for r in data["results"]:
            k = t, r["seed"], r["worker"]
            assert k not in records and r["b"] == pairs[k]["b"]
            records[k] = r
    assert records.keys() == pairs.keys()
    return sorted(pairs), records


def verify(row, k, pairs, arms, records):
    name, seed, worker = k
    assert (row["track"], row["seed"], row["worker"]) == k
    b = pairs[k]["b"]
    t = arms[*k, "standard"]["base_ms"]
    assert row["T"] == t and row["b"] == b
    x, y = row["openings"]
    for z in (x, y):
        assert len(z["contact"]) == 4 and all(type(f) is bool for f in z["contact"])
        assert z["fdSpeed"] >= 0
    assert abs(x["speed"] - y["speed"]) == records[k]["stages"][0]["speed"]
    assert abs(x["fdSpeed"] - y["fdSpeed"]) <= row["fdGap"] + 1e-8
    locks = records[k]["locks"]
    n = prev = 0
    for h, count in zip((1, 3, 8), row["changed"], strict=True):
        assert (count == 0) == (locks[0][str(h)] == locks[1][str(h)])
        assert 0 <= count - n <= (h - prev) * 1000
        n, prev = count, h
    assert len(row["trials"]) == 16
    expected = {
        (cut, a, p)
        for cut in (b, t - 8000, t - 3000, t - 1000)
        for a in release.RECEIVERS
        for p in ("hold", "throttle")
    }
    ticks = 2 * b
    for q in row["trials"]:
        assert (q["track"], q["seed"], q["worker"]) == k
        receiver = q["receiver"]
        expected.remove((q["cut"], receiver, q["policy"]))
        original = arms[*k, receiver]
        stop = q["finish_ms"] or t + 2000
        assert q["cut"] < stop <= t + 2000
        ticks += stop
        assert (q["verified"] is True) == (q["input_sha256"] is not None) == (q["finish_ms"] is not None)
        assert len(bytes.fromhex(q["digest"])) == 32
        if q["finish_ms"] is not None:
            assert q["digest"] == q["input_sha256"]
        if q["change"] is None:
            assert q["digest"] == original["input_sha256"] and q["finish_ms"] == original["finish_ms"]
        else:
            assert 0 <= q["change"] < min(stop, original["finish_ms"]) - q["cut"]
            assert q["digest"] != original["input_sha256"]
    assert not expected and ticks == row["ticks"]


def run(count):
    pairs, arms = release.source()
    for path, value in s.read(release.DEV)["provenance"]["hashes"].items():
        assert s.digest(s.ROOT / path) == value, path
    jobs, records = schedule(pairs)
    seal = s.manifest(PHASE, s.DEV, jobs, EXTRA)

    def load(k):
        raw = s.read(s.path_for(PHASE, *k))
        assert raw["manifest_sha256"] == seal
        row = raw["row"]
        verify(row, k, pairs, arms, records)
        for q in row["trials"]:
            assert ("recording" in q) == (q["finish_ms"] is not None)
        return row

    def launch(*k):
        payload = release.payload((*k, "standard", 0, "immediate"), arms)
        start = s.now()
        row = s.node(JS, payload=dict(pair=payload["pair"], expected=records[k]))
        verify(row, k, pairs, arms, records)
        s.write(s.path_for(PHASE, *k), dict(row=row, manifest_sha256=seal, start=start, end=s.now()))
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
    trials = [r for item in rows for r in item["trials"]]
    assert len(trials) == 1952
    verified = s.verify_finished(trials, count)
    for q in trials:
        q.pop("recording", None)
    assert s.manifest(PHASE, s.DEV, jobs, EXTRA) == seal
    s.write(
        OUT / f"{PHASE}.json",
        dict(
            rows=rows,
            verified=verified,
            manifest_sha256=seal,
            hashes={str(p.relative_to(s.ROOT)): s.digest(p) for p in EXTRA},
        ),
    )
    print(s.now(), "validated", len(trials), "simple trials", sum(r["ticks"] for r in rows), "steps")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    assert args.jobs > 0
    run(args.jobs)
