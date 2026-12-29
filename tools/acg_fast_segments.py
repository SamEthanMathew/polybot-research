"""Acquire missing four-position assignments on the original Fresh openings."""

import argparse
import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

import acg_fast_generate as gen
import acg_fast_trials as coarse
import acg_fixed_runs as x
import acg_layout_generate as original
import acg_layout_predict as pred
import acg_segments as blocks

PHASE = "fast/segments"
PLAN = x.DOC / "fast/segments-plan.md"
PLAN_SHA = "198ef591e7d060189f7744fa988b4e34fbe4f113725808296f44e12795796340"
PARENT = "32d911671a49a8376ae71cd186b454044aca5b6d082f2eb1944f5e5e0554ca22"
SCHEDULE = "3ce683adfb88c09ea95b71342984d3ae2440e5e345e87fd62785a26bc7c8b9b3"
WORKER = x.ROOT / "tools/acg_fast_segments.mjs"
PEAK = 21_555_139
RESERVE = 14_034_380_784
META = (
    "track replicate receiver b h stream base_ms guide guide_ms guide_sha256 "
    "guide_window_covers_final limit_ms checkpoint_limits prefix_sha256 reference_ticks cap draws windows_sha256"
).split()


def anchors(records):
    """Index absolute suppliers irrespective of receiver, preserving even early exits."""
    rows, probes = {}, {}
    for e in records:
        r = e["row"]
        p = r["track"], r["replicate"], r["receiver"]
        sides = coarse.series(r["order"], p[-1])
        assert e["job"] == [*p, r["order"]] and list(sides) == r["block_donors"]
        word = "".join("AA" if side == "standard" else "BB" for side in sides)
        assert (*p, word) not in rows and word in blocks.ANCHORS
        rows[*p, word] = r
        if sides[0] == sides[1]:
            mode = "own" if p[-1] == sides[0] else "exchange"
            assert r["mode"] == mode
            probes[*p, mode, 8000] = r
    return rows, probes


def schedule(selections):
    jobs = blocks.schedule(selections)
    raw = (json.dumps(jobs, separators=(",", ":")) + "\n").encode()
    assert len(selections) == 69 and len(jobs) == 1656 and hashlib.sha256(raw).hexdigest() == SCHEDULE
    bounds = [blocks.bound(selections[j[:2]]) for j in jobs]
    assert max(bounds) == PEAK < gen.CAP and sum(bounds) == RESERVE
    return jobs


def request(job, selected, streams, pair):
    key = job[:2]
    assert job[2] in gen.ARMS and job[3] in blocks.ORDERS and selected[key]["eligible"]
    return dict(
        **dict(zip(blocks.KEYS, job, strict=True)),
        b=selected[key]["b"],
        stream=streams[key]["recovery"],
        cap=gen.CAP,
        pair=pair,
    )


def check(job, data, base, source, probes):
    assert set(data) == {"row", "verification"}
    row, fresh = data["row"], data["verification"]
    assert tuple(row[k] for k in blocks.KEYS) == job and job[3] in blocks.ORDERS
    pair, arm = job[:2], job[2]
    q = base.selected[pair]
    anchor = source[*pair, arm, "AAAA"]
    assert all(row[k] == anchor[k] for k in META)
    assert row["cap"] == gen.CAP and row["mode"] == "mixed"
    assert row["cpu_us"] > 0 and row["wall_ms"] >= 0
    b, t = q["b"], q["base_ms"]
    assert q["eligible"] and row["b"] == b and row["base_ms"] == t
    assert row["stream"] == base.streams[pair]["recovery"] and row["guide"] == "source"
    durations, digests, crossings = dict(source=t), {}, {}
    for name in gen.ARMS:
        rec = base.arms[*pair, name]
        saved, v = rec["row"], rec["verification"]
        assert saved["verified"] and v["fresh_process_verified"] and not v["strict_violations"]
        durations[name] = saved["finish_ms"]
        assert b + 8000 < durations[name] <= t + 300
        digests[name] = saved["input_sha256"]
        digests["source"] = saved["source_sha256"]
        assert digests["source"] == row["guide_sha256"]
        assert crossings.setdefault("source", v["reference_crossings"]) == v["reference_crossings"]
        crossings[name] = v["candidate_crossings"]
    assert sum(durations.values()) == row["reference_ticks"]
    hand = row["handoff"]
    frame, cp = hand["frame"], hand["checkpoint"]
    assert all(blocks.digest(hand[k + "_sha256"]) for k in ("input", "position", "state"))
    assert -180 <= hand["heading_deg"] <= 180
    limits = row["checkpoint_limits"]
    assert limits == [v + 2000 for v in crossings["source"]]
    assert b <= frame <= b + 8000 and q["geometry"]["cut"][arm]["checkpoint"] <= cp <= len(limits)
    assert type(hand["finished_during_playback"]) is bool
    assert hand["early"] is (not hand["finished_during_playback"] and cp < len(limits) and frame > limits[cp])
    assert hand["early"] is (row["terminal"] == "deadline")
    if hand["early"]:
        assert frame == limits[cp] + 1
    elif not hand["finished_during_playback"]:
        assert frame == b + 8000
    blocks.check_mix(row, q["geometry"], probes, source)
    pred.check_choice(row["choice"], hand, durations, crossings, digests)
    coarse.check_path(row, fresh)
    assert row["ticks"] + gen.extra(row) <= blocks.bound(q) <= gen.CAP
    if row["verified"]:
        assert fresh["reference_crossings"] == crossings["source"]
        assert [v for v in fresh["candidate_crossings"] if v <= b] == [v for v in crossings[arm] if v <= b]
    return original.verified(row, fresh, t + 300)


@dataclass
class Acquisition:
    study: x.FixedStudy
    base: coarse.Stage
    source: dict
    probes: dict

    def acquire(self, job):
        pair = {a: x.read(self.base.paths[*job[:2], a])["data"]["row"] for a in gen.ARMS}
        task = request(job, self.base.selected, self.base.streams, pair)
        return gen.check_success(x.node(WORKER, task, timeout=5400))

    def validate(self, job, data):
        return check(job, data, self.base, self.source, self.probes)

    def audit(self, entries):
        assert [e["job"] for e in entries] == self.study.manifest["schedule"]
        rows = self.source | {tuple(e["job"]): e["row"] for e in entries}
        assert len(rows) == 69 * 32
        assert sum(e["row"]["ticks"] + gen.extra(e["row"]) for e in entries) <= RESERVE
        for pair in self.base.selected:
            base = rows[*pair, gen.ARMS[0], blocks.ORDERS[0]]
            for arm in gen.ARMS:
                planned, histories = {}, {}
                for word in blocks.ALL:
                    r = rows[*pair, arm, word]
                    assert r["lock_sha256"] == rows[*pair, blocks.other(arm), word]["lock_sha256"]
                    if word in blocks.ORDERS:
                        for k in (
                            "source_blocks_sha256",
                            "source_halves_sha256",
                            "between_tape_changes",
                            "anchors_sha256",
                        ):
                            assert base[k] == r[k]
                    sig = tuple(
                        r[k]
                        for k in (
                            "handoff",
                            "choice",
                            "path",
                            "ticks",
                            "terminal",
                            "finish_ms",
                            "end_frame",
                            "input_sha256",
                        )
                    )
                    assert histories.setdefault(r["handoff"]["input_sha256"], sig) == sig
                    assert planned.setdefault(r["lock_sha256"], sig) == sig
                assert len(planned) == 2 ** sum(n > 0 for n in base["between_tape_changes"])


def prepare():
    if not __debug__:
        raise RuntimeError("Enable integrity assertions")
    assert x.sha(PLAN) == PLAN_SHA and gen.ARMS == blocks.gen.ARMS
    base = coarse.prepare("play")
    prior = base.finished()
    assert x.sha(base.study.target) == PARENT
    source, probes = anchors(prior["jobs"])
    assert set(source) == {(*p, a, w) for p in base.selected for a in gen.ARMS for w in blocks.ANCHORS}
    assert len(probes) == 276
    jobs = schedule(base.selected)
    files = [
        *base.study.manifest["files"],
        *coarse.bind(base.study),
        PLAN,
        WORKER,
        Path(__file__),
        Path(blocks.__file__),
        blocks.WORKER,
        x.ROOT / "tools/acg_blocks.py",
        *(
            x.ROOT / "tests" / f"test_acg_{name}.{ext}"
            for name in ("segments", "fast_segments")
            for ext in ("py", "mjs")
        ),
        x.ROOT / "tests/test_acg_blocks.py",
    ]
    manifest = x.make_manifest(
        PHASE,
        jobs,
        files,
        max_workers=8,
        plan_sha256=PLAN_SHA,
        parent_sha256=PARENT,
        qualification_sha256=prior["parameters"]["qualification_sha256"],
        decisions_sha256=x.sha(coarse.DECISIONS),
        cap=gen.CAP,
        guide="source",
        h=8000,
        block_ms=2000,
        orders=list(blocks.ORDERS),
        max_steps=PEAK,
        total_reserve=RESERVE,
    )
    return Acquisition(x.FixedStudy(PHASE, manifest), base, source, probes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "seal", "run", "audit"])
    parser.add_argument("--workers", type=int, default=4, choices=range(1, 9))
    args = parser.parse_args()
    os.chdir(x.ROOT)
    phase = prepare()
    runner = phase.study
    if args.action == "check":
        print(len(runner.jobs), "jobs,", len(runner.manifest["files"]), "inputs", x.sha(PLAN))
    elif args.action == "seal":
        runner.seal()
    elif args.action == "run":
        runner.run(phase.acquire, phase.validate, phase.audit, workers=args.workers)
    else:
        data = original.check_private(runner, phase.validate, phase.audit)
        print("Verified", len(data["jobs"]), "four-block assignments on Fresh.")


if __name__ == "__main__":
    main()
