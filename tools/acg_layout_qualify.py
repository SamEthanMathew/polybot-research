"""Determine eligibility for the predeclared panel and run reciprocal whole replays."""

import argparse
import os
from itertools import product
from pathlib import Path

import acg_fixed_runs as x
import acg_layout_generate as gen

PHASE = "layouts/qualification"
WORKER = x.ROOT / "tools/acg_layout_qualify.mjs"


def prepare():
    generation, streams = gen.prepare()
    output = gen.check_private(generation, lambda j, d: gen.validate(j, d, streams), gen.audit)
    index = {job: i for i, job in enumerate(generation.jobs)}
    public_arms = {tuple(e["job"]): e for e in output["jobs"]}
    files = [
        *generation.manifest["files"],
        Path(__file__),
        WORKER,
        generation.target,
        generation.plan,
        generation.ledger,
        *[generation.row_path(i) for i in range(len(index))],
    ]
    manifest = x.make_manifest(
        PHASE,
        gen.LABELS,
        files,
        max_workers=10,
        plan_sha256=x.sha(gen.PLAN),
        generation_sha256=x.sha(generation.target),
        generation_manifest=x.sha(generation.plan),
        arms=list(gen.ARMS),
        replay_allowance_ms=2000,
    )

    def inputs(job):
        return {arm: x.read(generation.row_path(index[*job, arm]))["data"] for arm in gen.ARMS}

    return x.FixedStudy(PHASE, manifest), inputs, public_arms, streams


def reasons(arms):
    failed = []
    split = arms["standard"]["row"]["first_split"]
    for arm, record in arms.items():
        time = record["row"]["finish_ms"]
        if time is None:
            failed.append(arm + "_no_finish")
            continue
        if record["verification"]["strict_violations"]:
            failed.append(arm + "_late_crossing")
        if split is not None and time <= split + 9000:
            failed.append(arm + "_insufficient_tape")
    if split is None:
        failed.append("no_disagreement")
    return failed


def validate(job, data, public_arms):
    arms = {a: public_arms[*job, a] for a in gen.ARMS}
    std = arms["standard"]["row"]
    assert (data["track"], data["replicate"]) == job and data["base_ms"] == std["base_ms"]
    assert data["stream"] == std["stream"]
    split = std["first_split"]
    b = None if split is None else split + 1000
    assert data["b"] == b
    reasons_expected = reasons(arms)
    assert reasons_expected == data["exclusion_reasons"]
    g = data["geometry"]
    assert data["eligible"] == (not reasons_expected) == (g is not None)
    assert data["cut_ticks"] == (2 * b if g is not None else 0)
    assert data["ticks"] == data["cut_ticks"] + sum(e["row"]["end_frame"] for e in data["full"])
    reduced = {k: v for k, v in data.items() if k != "full"}
    reduced["full"] = []
    if g is None:
        assert not data["full"]
    else:
        assert 0 < g["prefix_differing_ticks"] <= 1000
        assert g["distance_m"] >= 0 and 0 <= g["heading_deg"] <= 180
        assert g["cut"]["standard"]["prefix_sha256"] != g["cut"]["once"]["prefix_sha256"]
        for a in gen.ARMS:
            assert g["cut"][a]["matches_source"] == (g["cut"][a]["prefix_sha256"] == g["source_prefix_sha256"])
        for h in (3000, 8000):
            w = g["windows"][str(h)]
            assert 0 <= w["differing_ticks"] <= h
            assert (w["standard"] == w["once"]) == (w["differing_ticks"] == 0)
        for (receiver, donor), entry in zip(product(gen.ARMS, repeat=2), data["full"], strict=True):
            row = entry["row"]
            assert (row["track"], row["replicate"], row["receiver"], row["donor"]) == (*job, receiver, donor)
            assert row["b"] == b and row["base_ms"] == std["base_ms"]
            assert row["end_frame"] == (row["finish_ms"] or row["base_ms"] + 2000)
            original = arms[receiver]["row"]
            if receiver == donor:
                assert row["first_difference_ms"] is None and row["finish_ms"] == original["finish_ms"]
                assert row["input_sha256"] == original["input_sha256"]
            elif row["first_difference_ms"] is not None:
                assert 0 <= row["first_difference_ms"] < min(row["end_frame"], original["finish_ms"]) - b
            reduced["full"].append(gen.verified(row, entry["verification"], row["base_ms"] + 2000))
    return dict(qualification=reduced)


def audit(entries):
    assert [tuple(e["job"]) for e in entries] == list(gen.LABELS)
    for entry in entries:
        full = entry["qualification"]["full"]
        for donor in gen.ARMS:
            assert len({e["row"]["lock_sha256"] for e in full if e["row"]["donor"] == donor}) == bool(full)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["seal", "run", "audit"])
    parser.add_argument("--workers", type=int, default=5)
    args = parser.parse_args()
    os.chdir(x.ROOT)
    study, inputs, arms, _ = prepare()

    def acquire(job):
        t, r = job
        result = x.node(WORKER, dict(track=t, replicate=r, arms=inputs(job)), timeout=3600)
        result["full"] = [dict(row=row, verification=gen.verify_recording(row)) for row in result["full"]]
        return result

    def check(job, data):
        return validate(job, data, arms)

    if args.action == "seal":
        study.seal()
    elif args.action == "run":
        study.run(acquire, check, audit, workers=args.workers)
    else:
        output = gen.check_private(study, check, audit)
        print(
            "Revalidated all generation, eligibility and replay entries.",
            sum(e["qualification"]["eligible"] for e in output["jobs"]),
            "eligible pairs.",
        )


if __name__ == "__main__":
    main()
