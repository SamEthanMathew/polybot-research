"""Fixed additional-layout retries. Acquisition reads no crossed recovery outcomes."""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path

import acg_factorial_audit as pulse
import acg_fixed_runs as fixed
import acg_layout_generate as gen
import acg_layout_predict as predict
import acg_more_retries_audit as audit

PHASE = "layouts/retries"
PLAN = gen.PLAN.with_name("retries-plan.md")
CRITERIA = PLAN.with_name("retry-criteria.md")
WORKER = fixed.ROOT / "tools/acg_layout_recover.mjs"
EARLIER = fixed.OUT / "restarts/fresh/results.json"
ROUNDS = (1, 2, 3)


def reserve(prediction):
    t = prediction["base_ms"]
    start, limit = prediction["b"] + 8000, t + 300
    pools = sum(129 * min(4000, limit - d) + min(1000, limit - d) for d in range(start, limit, 1000))
    return prediction["reference_ticks"] + start + pools + t + 3 * limit


def spacing(pairs, previous):
    """Start each pair-round at the first permitted counter in its fixed block."""
    earlier = fixed.read(EARLIER)
    historical = gen.historical_labels()
    base = sorted(set(historical) | {r[k] for r in previous.values() for k in ("generation", "recovery")})
    assert len(base) == 1804 and earlier["parameters"]["prior_labels"] == base
    assert earlier["completed"] and len(earlier["jobs"]) == 732
    retries = {e["row"]["stream"] for e in earlier["jobs"]}
    starts = sorted(set(base) | retries)
    assert len(starts) == 2170 and len(retries) == 366
    ring = 1 << 32
    inverse = pow(0x6D2B79F5, -1, ring)
    occupied = [s * inverse % ring for s in starts]
    labels = {k: [previous[k]["recovery"]] for k in sorted(pairs)}
    for wave in ROUNDS:
        for i, key in enumerate(labels):
            first = 874_000_000 + 1_000_000 * (wave - 1) + 1000 * i
            for seed in range(first, first + 1000):
                position = seed * inverse % ring
                if all(100_000 <= (position - old) % ring <= ring - 100_000 for old in occupied):
                    labels[key].append(seed)
                    occupied.append(position)
                    break
            else:
                raise ValueError(f"No free stream for {key} on round {wave}")
    return labels, starts


def prepare():
    if not __debug__:
        raise RuntimeError("Enable assertions to run the local acquisition.")
    assert fixed.sha(WORKER) == "9c34ac59ae5a1e9adbcf0e938585a94ce35bd7e29e4ab1f5ae3bcb1890fe0179"
    prediction, inputs, arms, previous, pairs = predict.prepare()
    prior = gen.check_private(prediction, lambda j, d: predict.validate(j, d, arms, pairs), predict.audit)
    selected = {
        tuple(e["job"][:3]): e["row"] for e in prior["jobs"] if e["job"][3:] == ["exchange", 8000]
    }
    assert len(pairs) == 54 and len(selected) == 108
    assert sum(r["handoff"]["early"] for r in selected.values()) == 11
    assert not any(r["handoff"]["finished_during_playback"] for r in selected.values())
    labels, starts = spacing(pairs, previous)
    jobs = [
        (*key, arm, wave)
        for key in sorted(pairs, key=lambda k: (-pairs[k]["base_ms"], k))
        for arm in gen.ARMS
        for wave in ROUNDS
    ]
    assert len(jobs) == 324 and all(reserve(r) <= gen.CAP for r in selected.values())
    total = sum(reserve(selected[j[:3]]) for j in jobs)
    assert total == 2_111_818_932
    files = [
        *prediction.manifest["files"], prediction.plan, prediction.ledger, prediction.target,
        *[prediction.row_path(i) for i in range(len(prediction.jobs))],
        PLAN, CRITERIA, WORKER, EARLIER, Path(__file__), Path(audit.__file__), Path(pulse.__file__),
        fixed.ROOT / "tools/acg_finish_record.mjs", fixed.ROOT / "tests/test_acg_more_retries.py",
    ]
    manifest = fixed.make_manifest(
        PHASE, jobs, files, max_workers=3, plan_sha256=fixed.sha(PLAN), criteria_sha256=fixed.sha(CRITERIA),
        generation_sha256=prediction.manifest["parameters"]["generation_sha256"],
        qualification_sha256=prediction.manifest["parameters"]["qualification_sha256"],
        prediction_sha256=fixed.sha(prediction.target), prediction_manifest=fixed.sha(prediction.plan),
        earlier_retries_sha256=fixed.sha(EARLIER), cap=gen.CAP, mode="exchange", h=8000, guide="source",
        rounds=list(ROUNDS), prior_labels=starts, total_reserve=total,
        streams=[dict(track=t, replicate=r, labels=seq) for (t, r), seq in labels.items()],
    )
    # Reconstruct the schedule a second way from reduced generation and handoff records.
    context = audit.context()
    audit.check_parameters(manifest["parameters"], context)
    assert context["jobs"] == jobs and context["labels"] == labels
    return fixed.FixedStudy(PHASE, manifest), inputs, selected, labels, context


def acquire(job, inputs, selected, labels):
    track, replicate, receiver, wave = job
    pair = {arm: item["row"] for arm, item in inputs(job[:2]).items()}
    payload = dict(track=track, replicate=replicate, receiver=receiver, mode="exchange", h=8000,
                   guide="source", pair=pair, b=selected[job[:3]]["b"],
                   stream=labels[job[:2]][wave], cap=gen.CAP)
    row = fixed.node(WORKER, payload, timeout=5400)
    row["round_no"] = wave
    private = row.pop("cutoff_recording", None)
    if private is not None:
        row["cutoff"]["recording_sha256"] = hashlib.sha256(private.encode()).hexdigest()
    return dict(row=row, verification=gen.verify_recording(row), cutoff_recording=private)


def validate(job, data, selected, labels):
    row = data["row"]
    original = selected[job[:3]]
    assert (row["track"], row["replicate"], row["receiver"], row["round_no"]) == job
    for k in ("b", "base_ms", "handoff", "choice", "donor", "h", "mode",
              "prefix_sha256", "lock_sha256", "reference_ticks"):
        assert row[k] == original[k]
    assert row["guide"] == "source" and row["guide_sha256"] == original["guide_sha256"]["source"]
    assert row["stream"] == labels[job[:2]][job[3]]
    assert row["limit_ms"] == row["base_ms"] + 300 and row["cap"] == gen.CAP
    assert row["ticks"] == row["reference_ticks"] + row["handoff"]["frame"] + sum(d["steps"] for d in row["path"])
    direct = 0 if row["finish_ms"] is None else row["base_ms"] + 3 * row["finish_ms"]
    assert row["ticks"] + direct <= reserve(original) <= gen.CAP
    private = data["cutoff_recording"]
    assert "cutoff_recording" not in row
    if row["terminal"] == "limit":
        assert isinstance(private, str) and private
        assert hashlib.sha256(private.encode()).hexdigest() == row["cutoff"]["recording_sha256"]
    else:
        assert private is None and "cutoff" not in row
    return gen.verified(row, data["verification"], row["limit_ms"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "seal", "run", "audit"))
    parser.add_argument("--workers", type=int, choices=(1, 2, 3), default=3)
    args = parser.parse_args()
    os.chdir(fixed.ROOT)
    study, inputs, selected, labels, context = prepare()

    def check(job, data):
        reduced = validate(job, data, selected, labels)
        audit.check_job(job, reduced, context)
        return reduced

    def complete(entries):
        return audit.check_entries(entries, context)

    if args.action == "check":
        print(len(study.jobs), "jobs.", len(study.manifest["files"]), "files.",
              context["minimum_distance"], "draws minimum spacing.", context["max_draws"], "maximum draw envelope.")
    elif args.action == "seal":
        study.seal()
    elif args.action == "run":
        study.run(lambda j: acquire(j, inputs, selected, labels), check, complete, workers=args.workers)
        if study.target.exists():
            print(audit.verify())
    else:
        gen.check_private(study, check, complete)
        print(audit.verify())


if __name__ == "__main__":
    main()
