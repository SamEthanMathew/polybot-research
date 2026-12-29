"""Check the effect of intermediate checkpoint pruning on the four primary playback cells."""

import argparse
from pathlib import Path

if __package__:
    from . import acg_release_runs as release
else:
    import acg_release_runs as release

s = release.study
OUT = release.OUT
PHASE = "deadline"
JS = release.JS.with_name("acg_deadline.mjs")
PLAN = release.PLAN.with_name("deadline-plan.md")
BASE = OUT / "release.json"
EXTRA = (PLAN, JS, Path(__file__).resolve(), Path(release.__file__).resolve(), BASE, *release.EXTRA)


def template():
    before = release.JS.read_text()
    line = "  const opts = config(ref);"
    assert before.count(line) == 1
    return before.replace(line, line + "\n  opts.cpLimits = [];  // Keep checkpoints mandatory, remove early cutoffs.")


def schedule(pairs, arms):
    assert s.digest(PLAN) == "52e3963f043fe5e117c404e7b1d8ba46e5c23767dff5a4532574b321eba680e3"
    assert s.digest(BASE) == "55e96c7432a82038f25a91cdc8bd1e2b5c036d66b8ce6802cb6979e758f3946e"
    assert s.digest(release.JS) == "400a015cee5fb5f6e4932384da8ebd5b29ca332e8effe8ca0d5c556b5ca1ee8e"
    assert JS.read_text() == template()
    jobs = [k for k in release.schedule(pairs, arms)[1] if k[4] in (3000, 8000)]
    assert len(jobs) == len(set(jobs)) == 976
    # Start with one short job in each cell to validate the driver.
    checks = [
        min((k for k in jobs if k[4:] == (h, mode)), key=lambda k: arms[k[:4]]["base_ms"])
        for h in (3000, 8000)
        for mode in ("own", "exchange")
    ]
    return checks + [k for k in jobs if k not in checks]


def key(row):
    return tuple(row[k] for k in ("track", "seed", "worker", "receiver", "h", "mode"))


def comparisons():
    old = {key(r): r for r in s.read(BASE)["rows"] if r["h"] in (3000, 8000) and not r["control"]}
    assert len(old) == 976
    return old


def verify(row, job, pairs, arms, old):
    release.verify(row, job, pairs, arms)
    assert key(row) == job
    assert row["h"] in (3000, 8000) and not row["control"]
    prev = old[job]
    for k in ("prefix_sha256", "lock_sha256", "stream", "draws", "base_ms", "b"):
        assert row[k] == prev[k]
    assert row["prefix_ticks"] == row["b"] + row["h"] and row["release"] is not None
    if prev["release"] is not None:
        assert row["release"] == prev["release"]
    # Up to the first possible pruning, every rollout ran its full length in both
    # conditions. The two searches must then have identical choices and charges.
    common = True
    limit = row["base_ms"] + 300
    for a, b in zip(prev["path"], row["path"], strict=False):
        assert (a["a"], a["draws"]) == (b["a"], b["draws"])
        remaining = limit - a["a"]
        maximum = min(1000, remaining) + 129 * min(4000, remaining)
        if common and a["steps"] == maximum:
            assert a == b
        common = common and a == b
    if common and len(prev["path"]) == len(row["path"]):
        assert release.signed(row) == release.signed(prev)


def run(count, part):
    pairs, arms = release.source()
    for path, value in s.read(release.DEV)["provenance"]["hashes"].items():
        assert s.digest(s.ROOT / path) == value, path
    jobs = schedule(pairs, arms)
    old = comparisons()
    seal = s.manifest(PHASE, s.DEV, jobs, EXTRA)

    def load(job):
        raw = s.read(s.path_for(PHASE, *job))
        assert raw["manifest_sha256"] == seal
        row = raw["row"]
        assert (row["finish_ms"] is not None) == ("recording" in row)
        verify(row, job, pairs, arms, old)
        return row

    def launch(*job):
        start = s.now()
        row = s.node(JS, payload=release.payload(job, arms))
        verify(row, job, pairs, arms, old)
        s.write(s.path_for(PHASE, *job), dict(row=row, manifest_sha256=seal, start=start, end=s.now()))
        return row["ticks"]

    todo = []
    for job in jobs:
        if s.path_for(PHASE, *job).exists():
            load(job)
        else:
            todo.append(job)
    print(s.now(), "sealed", seal)
    s.launch(todo if part is None else todo[:part], count, launch)
    if part is not None and len(todo) > part:
        print(s.now(), len(todo) - part, "still pending")
        return
    assert s.manifest(PHASE, s.DEV, jobs, EXTRA) == seal
    rows = [load(k) for k in jobs]
    verified = s.verify_finished(rows, count)
    for row in rows:
        row.pop("recording", None)
    s.write(
        OUT / f"{PHASE}.json",
        dict(
            rows=rows,
            manifest_sha256=seal,
            verified=verified,
            hashes={str(p.relative_to(s.ROOT)): s.digest(p) for p in EXTRA},
        ),
    )
    print(s.now(), "validated", len(rows), "jobs", sum(r["ticks"] for r in rows), "steps")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=12)
    parser.add_argument("--part", type=int)
    args = parser.parse_args()
    assert args.jobs > 0 and (args.part is None or args.part > 0)
    run(args.jobs, args.part)
