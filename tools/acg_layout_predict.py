"""Select a guide without running the search. Seal these predictions before recovery."""

import argparse
import math
import os
import re
from datetime import datetime
from pathlib import Path

import acg_fixed_runs as x
import acg_layout_generate as gen
import acg_layout_qualify as qual

PHASE = "layouts/prediction"
PLAN = gen.PLAN.with_name("choice-plan.md")
INTENT = x.OUT / "layouts/choice-intent.json"
WORKER = x.ROOT / "tools/acg_layout_predict.mjs"
GUIDES = ("source", *gen.ARMS)
KEYS = ("track", "replicate", "receiver", "mode", "h")
CAP = 160_000


def prepare():
    qualification, inputs, arms, streams = qual.prepare()
    output = gen.check_private(qualification, lambda j, d: qual.validate(j, d, arms), qual.audit)
    intent = x.read(INTENT)
    assert intent["plan_sha256"] == x.sha(PLAN)
    assert not intent["qualification_started"] and not intent["recovery_started"]
    assert intent["generation_manifest"] == x.sha(x.RAW / gen.PHASE / "manifest.json")
    assert datetime.fromisoformat(intent["recorded_utc"]) < datetime.fromisoformat(
        x.read(qualification.ledger)["started"]
    )
    pairs = {tuple(e["job"]): e["qualification"] for e in output["jobs"] if e["qualification"]["eligible"]}
    pairs_sorted = sorted(pairs, key=lambda key: (-pairs[key]["base_ms"], key))
    jobs = [
        (*key, r, m, h) for key in pairs_sorted for r in gen.ARMS for m in ("own", "exchange") for h in (3000, 8000)
    ]
    if not jobs:
        raise ValueError("No eligible pairs. Do not generate replacements or report a recovery rate.")
    files = [
        *qualification.manifest["files"],
        Path(__file__),
        WORKER,
        x.ROOT / "tools/acg_guide_choice.mjs",
        x.ROOT / "tests/test_acg_guide_choice.mjs",
        INTENT,
        PLAN,
        qualification.plan,
        qualification.ledger,
        qualification.target,
        *[qualification.row_path(i) for i in range(len(gen.LABELS))],
    ]
    manifest = x.make_manifest(
        PHASE,
        jobs,
        files,
        max_workers=6,
        plan_sha256=x.sha(PLAN),
        intent_sha256=x.sha(INTENT),
        generation_sha256=qualification.manifest["parameters"]["generation_sha256"],
        qualification_sha256=x.sha(qualification.target),
        cap=CAP,
        guides=list(GUIDES),
    )
    return x.FixedStudy(PHASE, manifest), inputs, arms, streams, pairs


def check_choice(choice, handoff, durations, crossings, signatures):
    if handoff["early"] or handoff["finished_during_playback"]:
        assert choice is None
        return
    assert set(choice) == {"scores", "by_score", "by_time"}
    scores = choice["scores"]
    assert set(scores) == set(GUIDES)
    same = {}
    for guide in GUIDES:
        s = scores[guide]
        assert set(s) == {
            "duration",
            "matched_tick",
            "lag",
            "checkpoint",
            "same_checkpoint",
            "distance_m",
            "heading_deg",
            "signed_deficit_mps",
            "value",
            "estimate",
        }
        assert s["duration"] == durations[guide] and 0 < s["matched_tick"] <= s["duration"]
        assert s["lag"] == handoff["frame"] - s["matched_tick"] and abs(s["lag"]) <= 4000
        assert s["checkpoint"] == sum(t <= s["matched_tick"] for t in crossings[guide])
        assert s["same_checkpoint"] is (s["checkpoint"] == handoff["checkpoint"])
        assert 0 <= s["distance_m"] and 0 <= s["heading_deg"] <= 180
        assert all(math.isfinite(v) for v in s.values())
        cost = s["lag"] + 100 * s["distance_m"] + 20 * max(0, s["signed_deficit_mps"]) + 5 * s["heading_deg"]
        assert s["value"] == cost and s["estimate"] == cost + durations[guide]
        # The same actual recording must give the same component scores whatever its role.
        assert same.setdefault((signatures[guide], durations[guide]), s) == s
    for rule, field in [("by_score", "estimate"), ("by_time", "duration")]:
        best = min(scores[g][field] for g in GUIDES)
        selected = [g for g in GUIDES if scores[g][field] == best]
        assert choice[rule] == dict(guide=selected[0], ties=len(selected))


def validate(job, data, arms, pairs):
    assert set(data) == {"row"}
    row = data["row"]
    assert set(row) == set(KEYS) | {
        "b",
        "base_ms",
        "donor",
        "cap",
        "guide_sha256",
        "prefix_sha256",
        "lock_sha256",
        "handoff",
        "choice",
        "ticks",
        "reference_ticks",
        "cpu_us",
        "wall_ms",
    }
    assert tuple(row[k] for k in KEYS) == job
    t, rep, receiver, mode, h = job
    pair = pairs[t, rep]
    geom, b, T = pair["geometry"], pair["b"], pair["base_ms"]
    donor = receiver if mode == "own" else next(a for a in gen.ARMS if a != receiver)
    assert row["b"] == b and row["base_ms"] == T and row["donor"] == donor
    signatures = {"source": arms[t, rep, "standard"]["row"]["source_sha256"]}
    durations = {"source": T}
    crossings = {"source": arms[t, rep, "standard"]["verification"]["reference_crossings"]}
    for arm in gen.ARMS:
        ref = arms[t, rep, arm]
        assert ref["verification"]["reference_crossings"] == crossings["source"]
        assert ref["row"]["source_sha256"] == signatures["source"]
        durations[arm] = ref["row"]["finish_ms"]
        signatures[arm] = ref["row"]["input_sha256"]
        crossings[arm] = ref["verification"]["candidate_crossings"]
    assert row["guide_sha256"] == signatures
    assert row["prefix_sha256"] == geom["cut"][receiver]["prefix_sha256"]
    assert row["lock_sha256"] == geom["windows"][str(h)][donor]
    assert row["cap"] == CAP and row["reference_ticks"] == sum(durations.values())
    handoff = row["handoff"]
    assert set(handoff) == {
        "frame",
        "checkpoint",
        "early",
        "finished_during_playback",
        "input_sha256",
        "state_sha256",
        "position_sha256",
        "heading_deg",
    }
    for name in ("state_sha256", "position_sha256", "input_sha256"):
        assert re.fullmatch(r"[a-f0-9]{64}", handoff[name])
    frame, cp = handoff["frame"], handoff["checkpoint"]
    assert math.isfinite(handoff["heading_deg"]) and b <= frame <= b + h < min(durations[a] for a in gen.ARMS)
    assert row["ticks"] == sum(durations.values()) + frame <= CAP
    assert row["cpu_us"] > 0 and row["wall_ms"] >= 0
    locked = handoff["finished_during_playback"]
    assert type(locked) is bool and 0 <= cp <= len(crossings["source"])
    missed = cp < len(crossings["source"]) and frame > crossings["source"][cp] + 2000
    assert handoff["early"] is (not locked and missed)
    if not locked and not missed:
        assert frame == b + h
    if mode == "own":
        assert not locked and not missed
    check_choice(row["choice"], handoff, durations, crossings, signatures)
    return data


def audit(entries):
    windows, inputs, groups = {}, {}, {}
    for entry in entries:
        key, row = tuple(entry["job"]), entry["row"]
        groups.setdefault(key[:2], set()).add(key[2:])
        ident = (*key[:3], key[4], row["lock_sha256"])
        observed = {k: v for k, v in row.items() if k not in ("mode", "donor", "cpu_us", "wall_ms")}
        assert windows.setdefault(ident, observed) == observed
        # Compare identical prefixes under identical guide triples in the same layout.
        handoff = row["handoff"]
        ident = (key[0], handoff["input_sha256"], *[row["guide_sha256"][g] for g in GUIDES])
        assert inputs.setdefault(ident, (handoff, row["choice"])) == (handoff, row["choice"])
    assert len(entries) == 8 * len(groups) and all(len(v) == 8 for v in groups.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["seal", "run", "audit"])
    parser.add_argument("--workers", type=int, default=5)
    args = parser.parse_args()
    os.chdir(x.ROOT)
    study, inputs, arms, _, pairs = prepare()

    def acquire(job):
        payload = dict(zip(KEYS, job, strict=True))
        selected = inputs(job[:2])
        payload.update(pair={arm: e["row"] for arm, e in selected.items()}, cap=CAP, b=pairs[job[:2]]["b"])
        return dict(row=x.node(WORKER, payload, timeout=300))

    def check(job, data):
        return validate(job, data, arms, pairs)

    if args.action == "seal":
        assert not (x.RAW / "layouts/recovery/manifest.json").exists()
        study.seal()
    elif args.action == "run":
        assert not (x.RAW / "layouts/recovery/manifest.json").exists()
        study.run(acquire, check, audit, workers=args.workers)
    else:
        out = gen.check_private(study, check, audit)
        print(
            "Validated",
            len(out["jobs"]),
            "handoffs including",
            sum(e["row"]["choice"] is None for e in out["jobs"]),
            "without search.",
        )


if __name__ == "__main__":
    main()
