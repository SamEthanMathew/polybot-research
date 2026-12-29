"""After prediction. For each eligible pair, cross 8 handoffs with 3 guiding laps."""

import argparse
import hashlib
import os
from collections import defaultdict
from pathlib import Path

import acg_fixed_runs as x
import acg_incumbent_choices as incumbent
import acg_layout_generate as gen
import acg_layout_predict as predict
import acg_screen_flags as screen

PHASE = "layouts/recovery"
WORKER = x.ROOT / "tools/acg_layout_recover.mjs"
FINISH_PLAN = x.ROOT / "docs/research/acg-followup/layouts/finish-plan.md"
FINISH_INTENT = x.ROOT / "results/research/acg-followup/layouts/finish-intent.json"
BOUNDS_PLAN = FINISH_PLAN.parent / "bounds-plan.md"
BOUNDS_INTENT = FINISH_INTENT.parent / "bounds-intent.json"
GUIDES = ("source", *gen.ARMS)
KEYS = ("track", "replicate", "receiver", "mode", "h", "guide")


def prepare():
    assert x.sha(FINISH_INTENT) == "cc60593e5f13d047f6053b5e1562a883026dfbad62dd03b7b1bb26ff6e4bc2b8"
    assert x.sha(FINISH_PLAN) == x.read(FINISH_INTENT)["plan_sha256"]
    assert x.sha(BOUNDS_INTENT) == "206d01396eeb35e145fcc1d6612e964dd39a9682b91fc9a02d314f749cfbe00f"
    assert x.sha(BOUNDS_PLAN) == x.read(BOUNDS_INTENT)["plan_sha256"]
    prediction, inputs, arms, streams, pairs = predict.prepare()
    output = gen.check_private(prediction, lambda j, d: predict.validate(j, d, arms, pairs), predict.audit)
    predicted = {tuple(e["job"]): e["row"] for e in output["jobs"]}
    jobs = [(*j, g) for j in prediction.jobs for g in GUIDES]
    flags = screen.freeze() if not (x.RAW / PHASE / "manifest.json").exists() else screen.confirm()
    assert list(flags) == prediction.jobs
    assert len(incumbent.confirm()["rows"]) * 2 == len(prediction.jobs)
    files = [
        incumbent.PLAN,
        incumbent.INTENT,
        incumbent.POLICY,
        x.ROOT / "tools/acg_incumbent_choices.py",
        FINISH_PLAN,
        FINISH_INTENT,
        BOUNDS_PLAN,
        BOUNDS_INTENT,
        FINISH_PLAN.parent / "finish-measurement.md",
        x.ROOT / "tools/acg_finish_record.mjs",
        x.ROOT / "tests/test_acg_layout_finish.py",
        x.ROOT / "tests/test_acg_incumbent_choices.py",
        screen.PLAN,
        screen.INTENT,
        screen.FLAGS,
        x.ROOT / "tools/acg_report_io.py",
        x.ROOT / "tools/acg_screen_flags.py",
        *prediction.manifest["files"],
        Path(__file__),
        WORKER,
        prediction.plan,
        prediction.ledger,
        prediction.target,
        *[prediction.row_path(i) for i in range(len(predicted))],
    ]
    manifest = x.make_manifest(
        PHASE,
        jobs,
        files,
        max_workers=10,
        plan_sha256=x.sha(gen.PLAN),
        generation_sha256=prediction.manifest["parameters"]["generation_sha256"],
        qualification_sha256=prediction.manifest["parameters"]["qualification_sha256"],
        prediction_sha256=x.sha(prediction.target),
        prediction_manifest=x.sha(prediction.plan),
        screen_sha256=x.sha(screen.FLAGS),
        policy_sha256=x.sha(incumbent.POLICY),
        finish_intent_sha256=x.sha(FINISH_INTENT),
        bounds_intent_sha256=x.sha(BOUNDS_INTENT),
        cap=gen.CAP,
        guides=list(GUIDES),
    )
    return x.FixedStudy(PHASE, manifest), inputs, arms, streams, pairs, predicted


def validate(job, data, arms, streams, pairs, predicted):
    row, verification = data["row"], data["verification"]
    assert tuple(row[k] for k in KEYS) == job
    t, rep, receiver, mode, h, guide = job
    prediction = predicted[job[:-1]]
    for name in ("choice", "handoff", "b", "base_ms", "prefix_sha256", "lock_sha256", "donor", "reference_ticks"):
        assert row[name] == prediction[name], name
    assert row["guide_sha256"] == prediction["guide_sha256"][guide]
    pair = pairs[t, rep]
    b, T = pair["b"], pair["base_ms"]
    std = arms[t, rep, "standard"]
    geom, limit = pair["geometry"], T + 300
    tapes = {a: arms[t, rep, a]["row"] for a in gen.ARMS}
    donor = receiver if mode == "own" else ("once" if receiver == "standard" else "standard")
    assert row["b"] == b and row["base_ms"] == T and row["donor"] == donor
    assert row["cap"] == gen.CAP and row["limit_ms"] == limit
    assert row["reference_ticks"] == T + sum(a["finish_ms"] for a in tapes.values())
    assert row["guide_ms"] == (T if guide == "source" else tapes[guide]["finish_ms"])
    assert row["guide_window_covers_final"] == (limit <= row["guide_ms"] + 4000)
    assert row["guide_sha256"] == (std["row"]["source_sha256"] if guide == "source" else tapes[guide]["input_sha256"])
    assert row["checkpoint_limits"] == [t + 2000 for t in std["verification"]["reference_crossings"]]
    assert row["stream"] == streams[t, rep]["recovery"]
    assert row["prefix_sha256"] == geom["cut"][receiver]["prefix_sha256"]
    w = geom["windows"][str(h)]
    assert row["lock_sha256"] == w[donor]
    assert row["lock_matches_guide"] == (w[donor] == w[guide])
    prefix_match = geom["cut"][receiver]["matches_source"] if guide == "source" else receiver == guide
    handoff, path = row["handoff"], row["path"]
    locked_finish = handoff["finished_during_playback"]
    assert (row["terminal"] == "deadline") == handoff["early"]
    assert (not path) == (handoff["early"] or locked_finish)
    assert b <= handoff["frame"] <= b + h
    if locked_finish:
        assert not handoff["early"] and row["terminal"] == "finish" and row["finish_ms"] == handoff["frame"]
        assert row["prefix_through_handoff_matches_guide"] is None
    elif handoff["early"]:
        assert row["prefix_through_handoff_matches_guide"] is None
        assert handoff["frame"] > row["checkpoint_limits"][handoff["checkpoint"]]
    else:
        assert handoff["frame"] == b + h
        assert row["prefix_through_handoff_matches_guide"] == (prefix_match and row["lock_matches_guide"])
    ticks = row["reference_ticks"] + handoff["frame"]
    draws = row["draws"]
    assert 0 < draws < 100000
    for i, d in enumerate(path):
        assert d["a"] == b + h + 1000 * i < limit and -1 <= d["index"] <= 128
        assert d["index"] >= 0 or i == len(path) - 1
        remaining = limit - d["a"]
        assert 0 < d["steps"] <= 129 * min(4000, remaining) + min(1000, remaining)
        assert draws < d["draws"] < 100000
        ticks += d["steps"]
        draws = d["draws"]
    stop = b + h
    bound = row["reference_ticks"] + stop + ((limit - stop + 999) // 1000) * 517_000
    assert row["ticks"] == ticks <= bound
    direct_checks = 3 * row["finish_ms"] + T if row["finish_ms"] is not None else 0
    assert ticks + direct_checks <= bound + 3 * limit + T <= gen.CAP
    check_cutoff(row, data["cutoff_recording"])
    if row["terminal"] == "deadline":
        assert row["end_frame"] == handoff["frame"]
    elif row["terminal"] == "no_candidate":
        assert path[-1]["index"] == -1 and path[-1]["a"] == row["end_frame"]
    elif row["terminal"] == "limit":
        assert row["end_frame"] == limit and path[-1]["index"] >= 0
        assert path[-1]["a"] < limit <= path[-1]["a"] + 1000
    else:
        assert row["terminal"] == "finish" and row["end_frame"] == row["finish_ms"]
        if not locked_finish:
            assert path[-1]["index"] >= 0 and path[-1]["a"] < row["finish_ms"] <= path[-1]["a"] + 1000
        assert row["checkpoint_limits"] == [t + 2000 for t in verification["reference_crossings"]]
    return gen.verified(row, verification, limit)


def check_cutoff(row, recording):
    assert "cutoff_recording" not in row
    if row["terminal"] != "limit" or row["guide"] != "source":
        assert recording is None and "cutoff" not in row
        return
    cut = row["cutoff"]
    assert isinstance(recording, str) and recording
    assert cut["frame"] == row["limit_ms"] == row["end_frame"] and cut["finished"] is False
    assert row["handoff"]["checkpoint"] <= cut["checkpoint"] <= len(row["checkpoint_limits"])
    assert all(len(bytes.fromhex(cut[k])) == 32 for k in ("fields_sha256", "handoff_fields_sha256"))
    assert all(len(bytes.fromhex(cut[k])) == 32 for k in ("input_sha256", "state_sha256", "recording_sha256"))
    assert hashlib.sha256(recording.encode()).hexdigest() == cut["recording_sha256"]


def audit(entries):
    states, draws, windows, expected = {}, {}, {}, defaultdict(set)
    policies = {}
    for entry in entries:
        key, row = tuple(entry["job"]), entry["row"]
        expected[key[:2]].add(key[2:])
        assert states.setdefault(key[:-1], row["handoff"]) == row["handoff"]
        for tick, n in [(row["b"] + row["h"], row["draws"]), *((p["a"] + 1000, p["draws"]) for p in row["path"])]:
            assert draws.setdefault((*key[:2], tick), n) == n
        # When two tape windows are identical, relabelling cannot change the search.
        ident = (key[0], key[1], key[2], key[4], key[5], row["lock_sha256"])
        observed = {k: v for k, v in row.items() if k not in ("mode", "donor", "cpu_us", "wall_ms")}
        assert windows.setdefault(ident, observed) == observed
        ident = (*key[:-1], row["guide_ms"], row["guide_sha256"])
        # Only Source has a separate pre-extension record. The within-guide comparison keeps it.
        same = {k: v for k, v in observed.items() if k not in ("guide", "cutoff")}
        assert policies.setdefault(ident, same) == same
    assert len(entries) == len(expected) * 24 and all(len(v) == 24 for v in expected.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["seal", "run", "audit"])
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    os.chdir(x.ROOT)
    study, inputs, arms, streams, pairs, predicted = prepare()

    def acquire(job):
        payload = dict(zip(KEYS, job, strict=True))
        selected = inputs(job[:2])
        payload.update(
            pair={arm: e["row"] for arm, e in selected.items()},
            stream=streams[job[:2]]["recovery"],
            cap=gen.CAP,
            b=pairs[job[:2]]["b"],
        )
        row = x.node(WORKER, payload, timeout=3600)
        private = row.pop("cutoff_recording", None)
        if private is not None:
            row["cutoff"]["recording_sha256"] = hashlib.sha256(private.encode()).hexdigest()
        return dict(row=row, verification=gen.verify_recording(row), cutoff_recording=private)

    def check(job, data):
        return validate(job, data, arms, streams, pairs, predicted)

    if args.action == "seal":
        study.seal()
    elif args.action == "run":
        study.run(acquire, check, audit, workers=args.workers)
    else:
        out = gen.check_private(study, check, audit)
        print(
            "Verified every stage.",
            len(out["jobs"]),
            "recovery attempts.",
            sum(bool(e["verification"] and e["verification"]["strict_violations"]) for e in out["jobs"]),
            "with strict crossing violations.",
        )


if __name__ == "__main__":
    main()
