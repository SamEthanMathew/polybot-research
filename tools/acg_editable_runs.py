"""A matched comparator for the 3-second exchanged condition. Checkpoints stay private."""

import argparse
from pathlib import Path

if __package__:
    from . import acg_penalty_runs as s
    from . import acg_release_runs as release
else:
    import acg_penalty_runs as s
    import acg_release_runs as release

PLAN = release.PLAN.with_name("editable-plan.md")
JS = s.JS.with_name("acg_editable.mjs")
PHASE = "editable"
EXTRA = (PLAN, JS, Path(__file__).resolve(), Path(release.__file__).resolve(), *release.EXTRA)


def schedule(pairs, arms):
    _, jobs = release.schedule(pairs, arms)
    tasks = [job for job in jobs if job[-2:] == (3000, "exchange")]
    assert len(tasks) == 244
    return tasks


def verify(row, job, pairs, arms):
    release.verify(row, job, pairs, arms)
    assert not row["control"] and job[-2:] == (3000, "exchange")
    other = release.RECEIVERS[1 - release.RECEIVERS.index(row["receiver"])]
    assert row["donor_sha256"] == arms[(*job[:3], other)]["input_sha256"]
    for d, c in zip(row["path"], row["centres"], strict=True):
        assert c["a"] == d["a"] and 0 <= c["unique"] <= c["changed"] <= 64
        assert c["seeded"] == (d["index"] > 64)
        assert c["used"] == (0 if d["index"] == -1 else min(1000, row["end_frame"] - d["a"]))
        assert not c["new_used"] or c["novel"]
        assert not c["edited_used"] or c["mutated"]
        if c["used"] == min(1000, row["base_ms"] + 300 - d["a"]):
            assert (c["new_used"], c["edited_used"]) == (c["novel"], c["mutated"])
        assert not c["mutated"] or c["seeded"]
        assert not c["novel"] or (c["unique"] > 0 and c["seeded"])


def compare(row, base):
    """Prefix, stream and draws match the ordinary replan. Outcomes may depend on edited pools."""
    for field in (
        "track",
        "seed",
        "worker",
        "b",
        "receiver",
        "h",
        "mode",
        "control",
        "stream",
        "base_ms",
        "prefix_sha256",
        "lock_sha256",
        "draws",
        "prefix_ticks",
        "release",
    ):
        assert row[field] == base[field], field
    divergence = next((i for i, c in enumerate(row["centres"]) if c["changed"]), len(row["centres"]))
    assert row["path"][:divergence] == base["path"][:divergence]
    for d, q in zip(row["path"], base["path"], strict=False):
        assert (d["a"], d["draws"]) == (q["a"], q["draws"])
    if divergence == len(row["centres"]):
        reduced = {k: v for k, v in row.items() if k not in ("centres", "donor_sha256")}
        assert release.signed(reduced) == release.signed(base)
    else:
        assert len(base["path"]) > divergence
    return divergence


def run(count, part):
    pairs, arms = release.source()
    assert s.digest(PLAN) == "ea2bcae63ede1932ce0fa8889dc61e0c15b5abf797858a11a7ed071d241744ee"
    for path, value in s.read(release.DEV)["provenance"]["hashes"].items():
        assert s.digest(s.ROOT / path) == value, path
    jobs = schedule(pairs, arms)
    seal = s.manifest(PHASE, s.DEV, jobs, EXTRA)

    def load(job):
        data = s.read(s.path_for(PHASE, *job))
        assert data["manifest_sha256"] == seal
        row = data["row"]
        assert (row["finish_ms"] is not None) == ("recording" in row)
        verify(row, job, pairs, arms)
        base = s.path_for(release.PHASE, *job)
        if base.exists():
            compare(row, s.read(base)["row"])
        return row

    def launch(*job):
        start = s.now()
        row = s.node(JS, payload=release.payload(job, arms))
        verify(row, job, pairs, arms)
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
        release.OUT / "editable.json",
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
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--part", type=int)
    args = parser.parse_args()
    assert args.jobs > 0 and (args.part is None or args.part > 0)
    run(args.jobs, args.part)
