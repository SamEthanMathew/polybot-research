"""Repeat every Fastest cell with three new proposal streams using the original worker."""

import argparse
import hashlib
import json
import os
from dataclasses import dataclass, replace
from itertools import product
from pathlib import Path

import acg_fast_generate as g
import acg_fast_trials as trial
import acg_fixed_runs as x
import acg_layout_generate as original

PHASE = "fast/streams"
PLAN = x.DOC / "fast/streams-plan.md"
PLAN_SHA = "b020c4baf4c92e09252695a8aaab354989f511273f51c2099f6fcc9d8b0150e0"
PARENT_SHA = "32d911671a49a8376ae71cd186b454044aca5b6d082f2eb1944f5e5e0554ca22"
LABEL_SHA = "29ff301ae25757cd1b316cadf8170b198c654e49984a55b3dc1fa8f6396e8f2e"
ROUNDS = (1, 2, 3)
RESERVE = 12_364_247_928
BOUND = 20_716_753
TEST = x.ROOT / "tests/test_acg_fast_streams.py"
# All other keys, including the full handoff and scores, precede the new search draws.
VARIABLE = {
    "stream",
    "draws",
    "path",
    "terminal",
    "ticks",
    "end_frame",
    "cpu_us",
    "wall_ms",
    "finish_ms",
    "verified",
    "input_sha256",
}


def schedule(selected):
    pairs = sorted(selected, key=lambda p: (-selected[p]["base_ms"], p))
    return [(*p, a, o, k) for p, k, a, o in product(pairs, ROUNDS, trial.ARMS, trial.ORDERS)]


def history():
    original_labels, prior = g.labels()
    return sorted(set(prior) | {r[k] for r in original_labels for k in ("generation", "recovery")})


def spaced(prior, pairs):
    ring = 1 << 32
    inverse = pow(0x6D2B79F5, -1, ring)
    starts = [n * inverse % ring for n in prior]
    guard = g.STREAM_SPAN
    result = []
    for k in ROUNDS:
        for i, (t, r) in enumerate(sorted(pairs)):
            first = 883_000_000 + 200_000 * k + 1000 * i
            for n in range(first, first + 1000):
                position = n * inverse % ring
                if all(guard <= (position - s) % ring <= ring - guard for s in starts):
                    result.append(dict(track=t, replicate=r, round=k, stream=n))
                    starts.append(position)
                    break
            else:
                raise ValueError("no label satisfies the planned guard")
    return result


def unchanged(row, parent):
    assert row.keys() == parent.keys()
    assert row["stream"] != parent["stream"]
    assert all(row[key] == parent[key] for key in parent.keys() - VARIABLE), "changed playback or handoff"


def with_streams(base, labels, k):
    # OB still has to reproduce every probe field through handoff. The saved
    # probe includes the *old* seed as metadata, although it used no draws.
    probes = {j: {key: v for key, v in probe.items() if key != "stream"} for j, probe in base.probes.items()}
    info = {(s["track"], s["replicate"]): dict(recovery=s["stream"]) for s in labels if s["round"] == k}
    assert info.keys() == base.selected.keys()
    return replace(base, streams=info, probes=probes)


@dataclass
class Repeats:
    runner: x.FixedStudy
    parent: dict
    studies: dict

    def acquire(self, job):
        return self.studies[job[-1]].acquire(job[:-1])

    def validate(self, job, data):
        assignment, k = job[:-1], job[-1]
        reduced = self.studies[k].validate(assignment, data)
        unchanged(reduced["row"], self.parent[assignment])
        return reduced

    def audit(self, rows):
        assert [tuple(e["job"]) for e in rows] == self.runner.jobs
        for k in ROUNDS:
            batch = [e["row"] for e in rows if e["job"][-1] == k]
            assert len(batch) == 552 and sum(r["handoff"]["early"] for r in batch) == 34
            assert sum(r["ticks"] + g.extra(r) for r in batch) <= RESERVE // 3
            assert len(set(r["stream"] for r in batch)) == 69


def prepare():
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    assert x.sha(PLAN) == PLAN_SHA
    base = trial.prepare("play")
    old = base.finished()
    assert x.sha(base.study.target) == PARENT_SHA and old["parameters"]["total_reserve"] * 3 == RESERVE
    parent = {tuple(e["job"]): e["row"] for e in old["jobs"]}
    jobs = schedule(base.selected)
    assert len(parent) == 552 and len(jobs) == 1656 and {j[:-1] for j in jobs} == parent.keys()
    reserve = [trial.suffices(r["base_ms"], r["b"] + 8000, r["reference_ticks"], True) for r in parent.values()]
    assert max(reserve) == BOUND < g.CAP and sum(reserve) * 3 == RESERVE
    prior = history()
    labels = spaced(prior, base.selected)
    raw = json.dumps(labels, sort_keys=True, separators=(",", ":")) + "\n"
    assert hashlib.sha256(raw.encode()).hexdigest() == LABEL_SHA and len(prior) == 2556 and len(labels) == 207
    assert len({r["stream"] for r in labels} | set(prior)) == 2763
    studies = {k: with_streams(base, labels, k) for k in ROUNDS}
    params = dict(
        plan_sha256=PLAN_SHA,
        parent_sha256=PARENT_SHA,
        generation_sha256=old["parameters"]["generation_sha256"],
        decisions_sha256=x.sha(trial.DECISIONS),
        streams=labels,
        prior_labels=prior,
        total_reserve=RESERVE,
        maximum_reserve=BOUND,
        cap=g.CAP,
        max_workers=8,
    )
    files = [*base.study.manifest["files"], *trial.bind(base.study), Path(__file__), PLAN, TEST]
    manifest = x.make_manifest(PHASE, jobs, files, **params)
    return Repeats(x.FixedStudy(PHASE, manifest), parent, studies)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["check", "seal", "run", "audit"])
    p.add_argument("--workers", type=int, default=6)
    args = p.parse_args()
    os.chdir(x.ROOT)
    study = prepare()
    runner = study.runner
    if args.action == "check":
        print(len(runner.jobs), "jobs,", len(runner.manifest["files"]), "bound inputs. Reserve", RESERVE)
    elif args.action == "seal":
        runner.seal()
    elif args.action == "run":
        if args.workers > 6:
            assert x.read(x.RAW / "layouts/trace-control/dispatch.json")["completed"]
        runner.run(study.acquire, study.validate, study.audit, workers=args.workers)
    else:
        original.check_private(runner, study.validate, study.audit)
        print("Verified all repeated searches against the exact initial assignments.")


if __name__ == "__main__":
    main()
