"""Measure the fixed assignments from new, fastest-reference searches in three successive stages."""

import argparse
import os
from dataclasses import dataclass
from itertools import product
from pathlib import Path

import acg_fast_generate as g
import acg_fixed_runs as x
import acg_layout_generate as original
import acg_layout_predict as pred
import acg_layout_qualify as qual
from acg_report_io import json_text

PHASES = ("qualification", "probes", "play")
DECISIONS = x.OUT / "fast/decisions.json"
ORDERS = ("OO", "OB", "BO", "BB")
ARMS = g.ARMS
TEST = x.ROOT / "tests/test_acg_fast_trials.py"


def rank(row):
    """Compare ranks on the recorded borrower's OB handoff before any search."""
    hand = row["handoff"]
    if hand["finished_during_playback"]:
        assert not hand["early"] and row["choice"] is None
        return 0, hand["frame"]
    if hand["early"]:
        assert row["choice"] is None
        return 2, 0
    return 1, row["choice"]["scores"]["source"]["value"]


def donor(pair, arms, probes):
    times = [arms[*pair, r]["row"]["finish_ms"] for r in ARMS]
    a, b = [rank(probes[*pair, r]) for r in ARMS]
    fast = "A" if times[0] <= times[1] else "B"
    probe = fast if a == b else "B" if a < b else "A"
    return dict(pair=list(pair), fast=fast, probe=probe, tie=a == b)


def suffices(t, start, trace, play):
    assert 9000 <= start < t + 300
    assert 2 * start + t < trace <= t + 2 * (t + 300)
    extra = g.search_bound(t + 300, start) + t + 3 * (t + 300) if play else 0
    amount = trace + start + extra
    assert amount <= g.reserve(t, "play" if play else "probes")
    return amount


def series(orders, r):
    assert r in ARMS and orders in ORDERS
    other = ARMS[1 - ARMS.index(r)]
    return tuple(r if char == "O" else other for char in orders)


def check_blocks(row, geom):
    r, order = row["receiver"], row["order"]
    labels = series(order, r)
    assert row["block_donors"] == list(labels)
    assert row["donor"] == (r if order == "OO" else ARMS[1 - ARMS.index(r)])
    assert row["mode"] == {"OO": "own", "BB": "exchange"}.get(order, "mixed")
    assert row["prefix_sha256"] == geom["cut"][r]["prefix_sha256"]
    halves = row["source_blocks_sha256"]
    windows = geom["windows"]["8000"]
    assert row["windows_sha256"] == {k: windows[k] for k in pred.GUIDES}
    assert all(len(halves[k]) == 2 for k in pred.GUIDES)
    assert row["block_sha256"] == [halves[k][j] for j, k in enumerate(labels)]
    diff = row["between_tape_changes"]
    assert sum(diff) == windows["differing_ticks"]
    assert all(0 <= n <= 4000 and (n == 0) == (halves["standard"][i] == halves["once"][i]) for i, n in enumerate(diff))
    elapsed = row["handoff"]["frame"] - row["b"]
    played = [min(4000, elapsed), max(0, elapsed - 4000)]
    assert row["played_block_ticks"] == played and 0 <= elapsed <= 8000
    assert row["planned_borrowed_ticks"] == order.count("B") * 4000
    assert row["planned_changed_ticks"] == sum(diff[i] for i in range(2) if order[i] == "B")
    assert row["actual_borrowed_ticks"] == sum(played[i] for i in range(2) if order[i] == "B")
    lo = sum(max(0, diff[i] + played[i] - 4000) for i in range(2) if order[i] == "B")
    hi = sum(min(diff[i], played[i]) for i in range(2) if order[i] == "B")
    assert lo <= row["actual_changed_ticks"] <= hi
    for name in pred.GUIDES:
        assert (row["lock_sha256"] == windows[name]) == (halves[name] == row["block_sha256"])
    assert row["lock_matches_guide"] == (row["block_sha256"] == halves["source"])
    same = geom["cut"][r]["matches_source"] and row["lock_matches_guide"]
    assert row["prefix_through_handoff_matches_guide"] is (same if row["path"] else None)


def check_path(row, fresh):
    t, start, hand, path = row["base_ms"], row["b"] + 8000, row["handoff"], row["path"]
    frame, end, limit = hand["frame"], row["end_frame"], t + 300
    assert row["limit_ms"] == limit and frame <= end <= limit
    counts = g.draws(row["stream"], limit)
    assert row["draws"] == counts[start // 1000]
    assert (not path) == (hand["early"] or hand["finished_during_playback"])
    total = row["reference_ticks"] + frame
    for i, d in enumerate(path):
        a = start + 1000 * i
        assert d["a"] == a < limit and -1 <= d["index"] <= 128
        assert d["draws"] == counts[a // 1000 + 1]
        assert (d["index"] == -1) == (a == end)
        commit = min(1000, end - a)
        assert 0 <= commit and 129 + commit <= d["steps"] <= 129 * min(4000, limit - a) + commit
        total += d["steps"]
    if not path:
        assert end == frame and row["terminal"] == ("deadline" if hand["early"] else "finish")
    elif row["terminal"] == "no_candidate":
        assert end == path[-1]["a"]
    else:
        assert path[-1]["a"] < end <= path[-1]["a"] + 1000
        assert row["terminal"] == "finish" or (row["terminal"] == "limit" and end == limit)
    if row["terminal"] == "finish":
        assert end == row["finish_ms"]
        assert hand["checkpoint"] == sum(m <= frame for m in fresh["candidate_crossings"])
        if not path:
            assert hand["input_sha256"] == row["input_sha256"]
    assert total == row["ticks"] and total + g.extra(row) <= suffices(t, start, row["reference_ticks"], True)


@dataclass
class Stage:
    name: str
    study: x.FixedStudy
    arms: dict
    paths: dict
    streams: dict
    selected: dict
    probes: dict

    def acquire(self, job):
        pair = job[:2]
        track, rep = pair
        sources = {r: x.read(self.paths[*pair, r])["data"] for r in ARMS}
        if self.name == "qualification":
            row = x.node(g.RUNNER, dict(event="qualify", track=track, replicate=rep, arms=sources), timeout=5400)
            row["full"] = [g.check_success(entry) for entry in row["full"]]
            return row
        probe = self.name == "probes"
        task = dict(
            event="probe" if probe else "play",
            track=track,
            replicate=rep,
            b=self.selected[pair]["b"],
            receiver=job[2],
            order="OB" if probe else job[3],
            stream=self.streams[pair]["recovery"],
            cap=g.CAP,
            pair={k: v["row"] for k, v in sources.items()},
        )
        row = x.node(g.RUNNER, task, timeout=5400)
        return dict(row=row) if probe else g.check_success(row)

    def validate(self, job, data):
        if self.name == "qualification":
            reduced = qual.validate(job, data, self.arms)
            charged = data["ticks"] + sum(g.extra(v["row"]) for v in data["full"])
            assert charged <= g.reserve(data["base_ms"], self.name)
            return reduced
        probe = self.name == "probes"
        assert set(data) == ({"row"} if probe else {"row", "verification"})
        row, pair, r = data["row"], job[:2], job[2]
        assert (row["track"], row["replicate"], row["receiver"]) == job[:3]
        assert row["order"] == ("OB" if probe else job[3])
        q = self.selected[pair]
        b, t = q["b"], q["base_ms"]
        assert row["b"] == b and row["base_ms"] == t and row["cap"] == g.CAP
        assert row["stream"] == self.streams[pair]["recovery"]
        durations, digests, crossings = dict(source=t), {}, {}
        for name in ARMS:
            rec = self.arms[*pair, name]
            durations[name] = rec["row"]["finish_ms"]
            digests[name] = rec["row"]["input_sha256"]
            source = rec["row"]["source_sha256"]
            assert digests.setdefault("source", source) == source
            v = rec["verification"]
            assert crossings.setdefault("source", v["reference_crossings"]) == v["reference_crossings"]
            crossings[name] = v["candidate_crossings"]
        assert row["reference_ticks"] == sum(durations.values())
        hand = row["handoff"]
        frame, cp = hand["frame"], hand["checkpoint"]
        limits = [c + 2000 for c in crossings["source"]]
        assert b <= frame <= b + 8000 and q["geometry"]["cut"][r]["checkpoint"] <= cp <= len(limits)
        assert hand["early"] is (not hand["finished_during_playback"] and cp < len(limits) and frame > limits[cp])
        if hand["early"]:
            assert frame == limits[cp] + 1
        elif not hand["finished_during_playback"]:
            assert frame == b + 8000
        pred.check_choice(row["choice"], hand, durations, crossings, digests)
        if probe:
            assert (
                row["ticks"] == row["reference_ticks"] + frame <= suffices(t, b + 8000, sum(durations.values()), False)
            )
            assert set(row) == {
                "track",
                "replicate",
                "b",
                "stream",
                "base_ms",
                "receiver",
                "order",
                "handoff",
                "choice",
                "ticks",
                "reference_ticks",
                "cap",
            }
            return data
        assert row["h"] == 8000 and row["guide"] == "source" and row["guide_ms"] == t
        assert row["guide_sha256"] == digests["source"] and row["checkpoint_limits"] == limits
        assert row["guide_window_covers_final"] is True
        check_blocks(row, q["geometry"])
        if row["order"] == "OB":
            previous = self.probes[job[:3]]
            assert all(row[k] == v for k, v in previous.items() if k != "ticks")
        check_path(row, data["verification"])
        if row["verified"]:
            assert data["verification"]["reference_crossings"] == crossings["source"]
            assert [i for i in data["verification"]["candidate_crossings"] if i <= b] == [
                i for i in crossings[r] if i <= b
            ]
        return original.verified(row, data["verification"], t + 300)

    def audit(self, entries):
        assert [e["job"] for e in entries] == self.study.manifest["schedule"]
        if self.name == "qualification":
            for entry in entries:
                variants = entry["qualification"]["full"]
                for a in ARMS:
                    assert len({v["row"]["lock_sha256"] for v in variants if v["row"]["donor"] == a}) == bool(variants)
        if self.name == "play":
            shared = {}
            for e in entries:
                pair, r = tuple(e["job"][:2]), e["row"]
                for k in ("between_tape_changes", "source_blocks_sha256", "windows_sha256"):
                    assert shared.setdefault((pair, k), r[k]) == r[k]
                key = (pair, "absolute", *r["block_donors"])
                assert shared.setdefault(key, r["lock_sha256"]) == r["lock_sha256"]
                state = (pair, "input", r["prefix_sha256"], r["lock_sha256"])
                perf = (r["terminal"], r["end_frame"], r["input_sha256"], r["ticks"])
                assert shared.setdefault(state, perf) == perf

    def finished(self):
        return original.check_private(self.study, self.validate, self.audit)


def schedule(phase, selected):
    if phase == "qualification":
        return list(g.PAIRS)
    if phase == "probes":
        return [(*p, r) for p, r in product(selected, ARMS)]
    if phase == "play":
        return [(*p, r, o) for p, r, o in product(selected, ARMS, ORDERS)]
    raise ValueError("bad phase")


def bind(study):
    return [
        study.plan,
        study.ledger,
        study.target,
        *(study.row_path(i) for i in range(len(study.jobs))),
    ]


def fixed_choices(params, selected, arms, probes, freeze):
    data = dict(
        plan_sha256=g.PLAN_SHA,
        generation_sha256=params["generation_sha256"],
        qualification_sha256=params["qualification_sha256"],
        probes_sha256=params["probes_sha256"],
        program_sha256=x.sha(Path(__file__)),
        choices=[donor(p, arms, probes) for p in selected],
    )
    raw = json_text(data).encode()
    if freeze:
        assert not (x.RAW / "fast/play").exists()
        with DECISIONS.open("xb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
    assert DECISIONS.read_bytes() == raw
    return x.sha(DECISIONS)


def prepare(phase, freeze=False):
    assert phase in PHASES and (phase == "play" or not freeze)
    gen, result, streams, refs = g.completed()
    paths = {j: gen.row_path(i) for i, j in enumerate(gen.jobs)}
    files = [
        *gen.manifest["files"],
        *bind(gen),
        Path(__file__),
        Path(qual.__file__),
        Path(pred.__file__),
        x.ROOT / "tools/acg_report_io.py",
        TEST,
    ]
    arms = {tuple(e["job"]): e for e in result["jobs"]}
    params = dict(plan_sha256=g.PLAN_SHA, max_workers=g.WORKERS, cap=g.CAP, generation_sha256=x.sha(gen.target))
    selected, probes = {}, {}
    for name in PHASES:
        jobs = schedule(name, selected)
        if not jobs:
            raise RuntimeError("No eligible pairs. Follow the selection-only reporting plan.")
        if name == "play":
            params["decisions_sha256"] = fixed_choices(params, selected, arms, probes, freeze)
            files.append(DECISIONS)
        bound = g.limits(refs)[name]
        if name != "qualification":
            cost = 0
            for p, q in selected.items():
                trace = q["base_ms"] + sum(arms[*p, a]["row"]["finish_ms"] for a in ARMS)
                cost += suffices(q["base_ms"], q["b"] + 8000, trace, name == "play")
            cost *= 8 if name == "play" else 2
            assert cost <= bound
            bound = cost
        study = "fast/" + name
        # Copy parameter values to avoid changing a bound manifest as the next stage is reconstructed.
        plan = x.make_manifest(study, jobs, files, **params, total_reserve=bound)
        runner = x.FixedStudy(study, plan)
        stage = Stage(name, runner, arms, paths, streams, selected, probes)
        if name == phase:
            return stage
        closed = stage.finished()
        files.extend(bind(runner))
        params[name + "_sha256"] = x.sha(runner.target)
        if name == "qualification":
            selected = {tuple(e["job"]): e["qualification"] for e in closed["jobs"] if e["qualification"]["eligible"]}
        else:
            probes = {tuple(e["job"]): e["row"] for e in closed["jobs"]}
    raise AssertionError("no matching phase")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "seal", "run", "audit", "freeze"))
    parser.add_argument("phase", choices=PHASES)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    os.chdir(x.ROOT)
    trial = prepare(args.phase, freeze=args.action == "freeze")
    runner = trial.study
    if args.action in ("check", "freeze"):
        print(len(runner.jobs), args.phase, "jobs, reserve", runner.manifest["parameters"]["total_reserve"])
        if args.action == "freeze":
            print("decisions", x.sha(DECISIONS))
    elif args.action == "seal":
        runner.seal()
    elif args.action == "run":
        runner.run(trial.acquire, trial.validate, trial.audit, workers=args.workers)
    else:
        data = trial.finished()
        print(args.phase, "verified", len(data["jobs"]), x.sha(runner.target))


if __name__ == "__main__":
    main()
