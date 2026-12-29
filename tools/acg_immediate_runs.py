"""Immediate donor-centred edits paired with fresh replanning at the disputed state."""

import argparse
import hashlib
from pathlib import Path

if __package__:
    from . import acg_editable_runs as editable
else:
    import acg_editable_runs as editable

s = editable.s
release = editable.release
PLAN = editable.PLAN.with_name("immediate-plan.md")
JS = s.JS.with_name("acg_immediate.mjs")
PHASE = "immediate"
EXTRA = (PLAN, JS, Path(__file__).resolve(), Path(editable.__file__).resolve(), *editable.EXTRA)
EMPTY = hashlib.sha256(b"").hexdigest()


def twins():
    """The locked driver must not change. Share its mutation code and require identical search."""
    assert s.digest(PLAN) == "0935ccf360f26bc3a2c35824cb7b54726d2ed2f4dc9bb7b243801b2c04a532ab"
    assert s.digest(editable.JS) == "f7f31958d0ac2fd608517902594e58926a24e7cb756225e1b6d2b5b51a6ef3a7"
    old = editable.JS.read_text()
    new = JS.read_text()
    imports = old[old.index("import assert") : old.index("const code")].strip()
    wrapper = old[old.index("function measure(") :]
    expected = wrapper.replace('h===3000 && mode==="exchange"', 'h===0 && mode==="immediate"')
    assert expected != wrapper
    assert new[new.index("import assert") :] == (
        imports + '\nimport { donorCentres } from "./acg_editable.mjs";\n\n' + expected
    )


def schedule(pairs, arms):
    twins()
    _, jobs = release.schedule(pairs, arms)
    tasks = [job for job in jobs if job[-2:] == (0, "immediate")]
    assert len(tasks) == 244
    assert {k[:4] for k in tasks} == {k[:4] for k in editable.schedule(pairs, arms)}
    return tasks


def verify(row, job, pairs, arms):
    release.verify(row, job, pairs, arms)
    assert not row["control"] and job[-2:] == (0, "immediate")
    assert row["lock_sha256"] == EMPTY and row["release"] is not None
    assert row["path"][0]["a"] == row["prefix_ticks"] == row["b"]
    other = release.RECEIVERS[1 - release.RECEIVERS.index(row["receiver"])]
    assert row["donor_sha256"] == arms[*job[:3], other]["input_sha256"]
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


def run(count, part):
    pairs, arms = release.source()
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
            editable.compare(row, s.read(base)["row"])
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
        release.OUT / "immediate.json",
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
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--part", type=int)
    args = parser.parse_args()
    assert args.jobs > 0 and (args.part is None or args.part > 0)
    run(args.jobs, args.part)
