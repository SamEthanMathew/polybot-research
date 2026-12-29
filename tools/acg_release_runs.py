"""Run the playback and replanning study. Private transcripts never enter the reduced data."""

import argparse
from collections import defaultdict
from pathlib import Path

if __package__:
    from . import acg_penalty_runs as study
else:
    import acg_penalty_runs as study

PLAN = study.ROOT / "docs/paper/acg2027/exchange/release-plan.md"
JS = study.JS.with_name("acg_release.mjs")
OUT = study.ROOT / "results/research/acg-exchange"
HISTORY = study.ROOT / "results/research/acg-dec24"
DEV = study.OUT / "development.json"
EXTRA = (PLAN, JS, Path(__file__).resolve(), DEV, *sorted(HISTORY.glob("swap-*.json")))
PHASE = "release"
RECEIVERS = ("standard", "once")
CELLS = (
    (0, "immediate"),
    (3000, "own"),
    (3000, "exchange"),
    (8000, "own"),
    (8000, "exchange"),
    (1000, "own"),
    (1000, "exchange"),
)


def source():
    assert study.digest(PLAN) == "9020b616d0264478b2773c2af4dd98675fd6dbb8de5b0c1b92c420e431ebb316"
    assert study.digest(DEV) == "13e862f7c9b5b8a5f2f1b0fbd8b00f40f5c18748fcb90c22f6f8ee356f9361ce"
    dev = study.read(DEV)["rows"]
    arms = {(r["track"], r["seed"], r["worker"], r["scheme"]): r for r in dev if r["scheme"] in RECEIVERS}
    assert len(arms) == 400
    pairs = {}
    for name in study.DEV:
        archive = study.read(HISTORY / f"swap-{name}.json")
        for x in archive["cases"]:
            k = (name, x["seed"], x["worker"])
            for j in RECEIVERS:
                assert (x[j] is not None) == bool(arms[*k, j]["verified"])
                assert x["b"] == arms[*k, j]["first_split"] + 1000
            if all(x[j] for j in RECEIVERS):
                assert all(x[j]["cross"] is None for j in RECEIVERS)
                pairs[k] = x
    assert len(pairs) == 122
    return pairs, arms


def schedule(pairs, arms):
    starts = [min(k for k in pairs if k[0] == t) for t in study.DEV]
    controls = [(*k, j, 0, "control") for k in starts for j in RECEIVERS]
    controls.sort(key=lambda job: arms[job[:4]]["base_ms"])
    jobs = [(*k, j, h, mode) for k in sorted(pairs) for h, mode in CELLS for j in RECEIVERS]
    jobs.sort(key=lambda job: -(arms[job[:4]]["base_ms"] - job[4]))
    assert len(jobs) == 1708 and len(controls) == 10
    return controls, jobs


def signed(row):
    return {k: v for k, v in row.items() if k not in ("recording", "cpu_us", "wall_ms", "mode")}


def verify(row, job, pairs, arms):
    name, seed, worker, j, h, policy = job
    control = policy == "control"
    mode = "immediate" if control else policy
    x = pairs[job[:3]]
    original = arms[job[:4]]
    stream = (0 if control else 280000000 + 100000 * study.DEV.index(name)) + 1000 * seed + worker
    assert [row[k] for k in ("track", "seed", "worker", "receiver", "h", "mode", "control", "stream")] == [
        name,
        seed,
        worker,
        j,
        h,
        mode,
        control,
        stream,
    ]
    assert row["base_ms"] == original["base_ms"] and row["b"] == x["b"]
    assert row["prefix_sha256"] == x["prefix"][RECEIVERS.index(j)]
    limit = row["base_ms"] + 300
    stop = x["b"] + h
    a = row["prefix_ticks"]
    assert x["b"] <= a <= stop < limit
    assert (row["terminal"] == "deadline") == (row["release"] is None) == (len(row["path"]) == 0)
    if row["release"] is not None:
        assert a == stop
        m = row["release"]
        assert m["distance"] >= 0 and 0 <= m["heading"] <= 180
        assert m["value"] == m["lag"] + 100 * m["distance"] + 20 * max(0, m["speed_deficit"]) + 5 * m["heading"]
    steps = a + row["base_ms"]
    draws = row["draws"]
    for n, d in enumerate(row["path"]):
        assert d["a"] == stop + n * 1000 and d["a"] < limit
        assert -1 <= d["index"] <= 128 and d["draws"] > draws
        if d["index"] < 0:
            assert n == len(row["path"]) - 1
        draws = d["draws"]
        remaining = limit - d["a"]
        assert 0 < d["steps"] <= min(remaining, 1000) + 129 * min(remaining, 4000)
        steps += d["steps"]
    assert steps == row["ticks"]
    assert row["terminal"] in ("finish", "deadline", "limit", "no_candidate")
    assert (
        (row["verified"] is True)
        == (row["input_sha256"] is not None)
        == (row["finish_ms"] is not None)
        == (row["terminal"] == "finish")
    )
    if row["finish_ms"] is not None:
        assert row["end_frame"] == row["finish_ms"] <= limit
        assert row["path"][-1]["index"] >= 0
    if row["terminal"] == "no_candidate":
        assert row["path"][-1]["index"] == -1
    if row["terminal"] == "limit":
        assert row["end_frame"] == limit
    if control:
        skip = stop // 1000
        assert row["draws"] == original["decisions"][skip - 1]["draws"]
        assert row["ticks"] + skip * 129 * 4000 == original["ticks"]
        assert row["input_sha256"] == original["input_sha256"] and row["finish_ms"] == original["finish_ms"]
        for q, p in zip(row["path"], original["decisions"][skip:], strict=True):
            assert (q["draws"], q["a"], q["index"]) == (p["draws"], p["s"], p["winners"][0])


def consistency(rows):
    draws = {}
    groups = defaultdict(dict)
    locks = {}
    for row in rows:
        if row["control"]:
            continue
        pair = row["track"], row["seed"], row["worker"]
        j = row["receiver"]
        h = row["h"]
        donor = RECEIVERS[1 - RECEIVERS.index(j)] if row["mode"] == "exchange" else j
        assert locks.setdefault((pair, h, donor), row["lock_sha256"]) == row["lock_sha256"]
        groups[pair, j][h, row["mode"]] = row
        for t, d in [(row["b"] + h, row["draws"]), *((p["a"] + 1000, p["draws"]) for p in row["path"])]:
            assert draws.setdefault((pair, t), d) == d
    same = 0
    assert len(groups) == 244
    for group in groups.values():
        assert set(group) == set(CELLS)
        for h in (1000, 3000, 8000):
            own, cross = group[h, "own"], group[h, "exchange"]
            if own["lock_sha256"] == cross["lock_sha256"]:
                assert h == 1000 and signed(own) == signed(cross)
                same += 1
    assert same == 32


def payload(job, arms):
    name, seed, worker, j, h, policy = job
    logs = study.read(study.path_for("dev", name, seed, worker))["rows"]
    pair = dict(track=name, seed=seed, worker=worker, split=arms[job[:4]]["first_split"])
    for arm in RECEIVERS:
        row = next(r for r in logs if r["scheme"] == arm)
        assert {k: v for k, v in row.items() if k != "recording"} == arms[name, seed, worker, arm]
        pair[arm] = {k: row[k] for k in ("finish_ms", "input_sha256", "recording")}
    return dict(
        pair=pair, receiver=j, h=h, mode=("immediate" if policy == "control" else policy), control=policy == "control"
    )


def main(count, checks_only, part):
    pairs, arms = source()
    for path, value in study.read(DEV)["provenance"]["hashes"].items():
        assert study.digest(study.ROOT / path) == value, path
    controls, jobs = schedule(pairs, arms)
    seal = study.manifest(PHASE, study.DEV, controls + jobs, EXTRA)

    def load(job):
        state = study.read(study.path_for(PHASE, *job))
        assert state["manifest_sha256"] == seal
        row = state["row"]
        assert (row["finish_ms"] is not None) == ("recording" in row)
        verify(row, job, pairs, arms)
        return row

    def launch(*job):
        start = study.now()
        row = study.node(JS, payload=payload(job, arms))
        verify(row, job, pairs, arms)
        study.write(study.path_for(PHASE, *job), dict(row=row, manifest_sha256=seal, start=start, end=study.now()))
        return row["ticks"]

    def pending(tasks):
        todo = []
        for k in tasks:
            if study.path_for(PHASE, *k).exists():
                load(k)
            else:
                todo.append(k)
        return todo

    print(study.now(), "sealed", seal)
    study.launch(pending(controls), count, launch)
    assert not pending(controls)
    if checks_only:
        print("All ten historical controls reproduced.")
        return
    todo = pending(jobs)
    study.launch(todo if part is None else todo[:part], count, launch)
    if part is not None and len(todo) > part:
        print(study.now(), len(todo) - part, "still pending")
        return
    assert study.manifest(PHASE, study.DEV, controls + jobs, EXTRA) == seal
    rows = [load(k) for k in controls + jobs]
    consistency(rows)
    verified = study.verify_finished(rows, count)
    for r in rows:
        r.pop("recording", None)
    study.write(
        OUT / "release.json",
        dict(
            rows=rows,
            manifest_sha256=seal,
            verified=verified,
            hashes={str(p.relative_to(study.ROOT)): study.digest(p) for p in EXTRA},
        ),
    )
    print(study.now(), "validated", len(rows), "jobs", sum(r["ticks"] for r in rows), "steps")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=14)
    parser.add_argument("--checks-only", action="store_true")
    parser.add_argument("--part", type=int)
    args = parser.parse_args()
    assert args.jobs > 0 and (args.part is None or args.part > 0)
    main(args.jobs, args.checks_only, args.part)
