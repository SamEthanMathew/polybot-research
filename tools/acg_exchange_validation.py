"""Extend the frozen GJS ledger without altering observations in the first review."""

import argparse
import concurrent.futures
import hashlib
import json
import re
import subprocess
from collections import defaultdict
from pathlib import Path

if __package__:
    from . import acg_clock_runs as clock
    from . import acg_cut_runs as cuts
    from . import acg_deadline_runs as deadline
    from . import acg_exchange as x
    from . import acg_runtime_checks as rt
else:
    import acg_clock_runs as clock
    import acg_cut_runs as cuts
    import acg_deadline_runs as deadline
    import acg_exchange as x
    import acg_runtime_checks as rt

s = x.s
OUT = x.OUT
TASKS = {m.PHASE: m for m in (cuts, clock, deadline)}
MEASUREMENTS = OUT / "runtime.json"


def signature(module):
    return {
        str(p.relative_to(s.ROOT)): s.digest(p)
        for p in (
            Path(__file__).resolve(),
            module.PLAN,
            rt.PLAN,
            rt.HARNESS,
            rt.CONVERT,
            MEASUREMENTS,
            OUT / (module.PHASE + ".json"),
        )
    }


def entries(m, private=False):
    phase = m.PHASE
    doc = s.read(OUT / (phase + ".json"))
    jobs = x.manifest(phase, doc["manifest_sha256"])
    out = []
    for job, row in zip(jobs, doc["rows"], strict=True):
        if private:
            raw = s.read(s.path_for(phase, *job))
            assert raw["manifest_sha256"] == doc["manifest_sha256"]
            old = raw["row"]
        if m is cuts:
            values = row["trials"]
            if private:
                pairs = old["trials"]
        else:
            values = [row]
            if private:
                pairs = [old]
        if private:
            assert len(pairs) == len(values)
        for i, r in enumerate(values):
            if private:
                assert r == {k: v for k, v in pairs[i].items() if k != "recording"}
            if r["finish_ms"] is None:
                assert not r["verified"]
                continue
            assert r["verified"] and re.fullmatch("[a-f0-9]{64}", r["input_sha256"])
            track = r["track"]
            assert track == job[0] and track in s.DEV
            if m is cuts:
                ident = rt.join(phase, *job, r["receiver"], r["cut"], r["policy"])
                label = r["policy"]
            else:
                assert clock.key(r) == job
                ident = rt.join(phase, *job)
                label = phase
            item = dict(id=ident, track=track, group=label, finish=r["finish_ms"], offset=0, digest=r["input_sha256"])
            if private:
                item["replay"] = pairs[i]["recording"]
            out.append(item)
    assert len(out) == doc["verified"] == len({r["id"] for r in out})
    return out


def fingerprint(batch):
    return [hashlib.sha256(q["recording"].encode()).hexdigest() for q in batch]


def collect(m, workers):
    identity = rt.runtime()
    prev = s.read(MEASUREMENTS)
    assert identity == prev["runtime"]
    spec = signature(m)
    manifest = s.read(rt.AUDIT)
    assert all(s.digest(rt.CACHE / k) == digest for k, digest in manifest["engine"].items())
    incoming = entries(m, private=True)
    req = rt.prepare(incoming)
    for name in s.DEV:
        assert s.digest(rt.CACHE / "tracks" / (name + ".json")) == manifest["tracks"][name]["sha256"]

    def check_batch(track, ids):
        batch = [req[k] for k in ids]
        labels = [dict(id=k, encoding=d) for k, d in zip(ids, fingerprint(batch), strict=True)]
        key = hashlib.sha256(json.dumps(labels, sort_keys=True).encode()).hexdigest()
        path = rt.LOCAL / m.PHASE / (key + ".json")
        if not path.exists():
            start = s.now()
            for attempt in range(1, 4):
                try:
                    flags = rt.call_worker(rt.CACHE, track, batch)
                    break
                except (RuntimeError, subprocess.TimeoutExpired) as err:
                    # Repeat only an incomplete process. Never retry a negative result.
                    print(s.now(), "Incomplete batch", track, len(batch), attempt, type(err).__name__, flush=True)
                    if attempt == 3:
                        raise
            s.write(path, dict(runtime=identity, source=spec, labels=labels, flags=flags, start=start, end=s.now()))
        raw = s.read(path)
        assert raw["labels"] == labels and raw["runtime"] == identity and raw["source"] == spec
        assert all(type(v) is bool for v in raw["flags"])
        return [dict(**a, accepted=b) for a, b in zip(labels, raw["flags"], strict=True)]

    by_track = defaultdict(set)
    for r in incoming:
        by_track[r["track"]].add(rt.key(r))
    todo = [(t, sorted(keys)[j : j + 20]) for t, keys in sorted(by_track.items()) for j in range(0, len(keys), 20)]
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        tasks = [executor.submit(check_batch, *job) for job in todo]
        for i, task in enumerate(concurrent.futures.as_completed(tasks), 1):
            results.extend(task.result())
            print(s.now(), m.PHASE, i, "/", len(todo), "batches", len(results), "checks", flush=True)
    assert identity == rt.runtime() and spec == signature(m) and len(results) == len(req)
    s.write(
        OUT / f"runtime_{m.PHASE}.json",
        dict(runtime=identity, source=spec, results=sorted(results, key=lambda r: r["id"])),
    )


def add(existing, items, doc):
    reps = {r["id"]: r for r in doc["results"]}
    assert len(reps) == len(doc["results"])
    assert set(reps) == {rt.key(r) for r in items}
    count = len(existing)
    for k, r in reps.items():
        assert isinstance(r["accepted"], bool) and re.fullmatch("[0-9a-f]{64}", r["encoding"])
        if k in existing:
            assert existing[k]["accepted"] == r["accepted"], k
        else:
            existing[k] = r
    return dict(
        checked=len(reps),
        additional=len(existing) - count,
        accepted=sum(t["accepted"] for t in reps.values()),
        observations=len(items),
    )


def calculate(phases, write=False):
    previous = s.read(MEASUREMENTS)
    assert previous["runtime"]["source"] == rt.signed()
    book = {r["id"]: r for r in previous["results"]}
    rows = rt.ledger()
    base = rt.summarize(rows, book)
    # Offsets are integers in memory and object keys are strings on disk.
    assert json.loads(json.dumps(base)) == s.read(OUT / "runtime_summary.json")
    extra = {}
    exports = []
    for name in phases:
        m = TASKS[name]
        doc = s.read(OUT / f"runtime_{name}.json")
        assert doc["runtime"] == previous["runtime"] and doc["source"] == signature(m)
        batch = entries(m)
        extra[name] = add(book, batch, doc)
        rows.extend(batch)
        for r in batch:
            k = rt.key(r)
            exports.append(
                dict(
                    id=r["id"],
                    track=r["track"],
                    group=r["group"],
                    target=r["finish"],
                    offset=0,
                    check=k,
                    accepted=int(book[k]["accepted"]),
                )
            )
    assert len({r["id"] for r in rows}) == len(rows)
    report = rt.summarize(rows, book)
    print(
        "Runtime checks on successful outputs",
        report["accepted"],
        "/",
        report["distinct"],
        "across",
        report["observations"],
        "observations.",
    )
    if tuple(phases) == tuple(TASKS):
        x.record("runtime_additions.csv", exports, write)
        x.record("runtime_combined.json", dict(prior=base, extensions=extra, combined=report), write)
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--collect", action="store_true", help="Use the local offline worker. Private cache required.")
    cli.add_argument("--only", nargs="+", choices=TASKS)
    cli.add_argument("--jobs", type=int, default=3)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    assert args.jobs > 0
    selected = args.only or tuple(TASKS)
    assert len(selected) == len(set(selected))
    if args.collect:
        for name in selected:
            collect(TASKS[name], args.jobs)
    calculate(selected, args.write)
