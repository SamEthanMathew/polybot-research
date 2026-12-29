"""Coordinate the pre-specified shorter searches only after full first-pass validation."""

import argparse
from itertools import zip_longest
from pathlib import Path

if __package__:
    from . import acg_penalty_runs as study
else:
    import acg_penalty_runs as study

JS = study.JS.with_name("acg_transfer.mjs")
GATE = study.OUT / "gate.json"
EXTRA = (JS, Path(__file__).resolve(), GATE)
ARMS = ("standard", "relaxed")


def initial_ms(track):
    return study.read(study.AUDIT / "replay.json")["tracks"][track]["tas"][-1]["frames"]


def budget(track):
    return 2_000_000 * round(300 * initial_ms(track) / 49815)


def jobs():
    pairs = sorted([(track, rep) for track in study.TRANSFER for rep in range(5)], key=lambda j: -budget(j[0]))
    return [
        (track, rep, scheme)
        for track, rep in pairs
        for scheme in (ARMS[::-1] if (study.TRANSFER.index(track) + rep) % 2 else ARMS)
    ]


def check_paths(rows):
    """Additional invariants beyond the development controller. No new simulations."""
    rel = next(r for r in rows if r["scheme"] == "relaxed")
    choices = [d["choices"] for d in rel["decisions"]]
    if len(rows) == 1:
        return
    for ds in zip_longest(*(r["decisions"] for r in rows)):
        assert len({d["draws"] for d in ds if d is not None}) == 1
    once = next(r for r in rows if r["scheme"] == "once")
    if sum(c[0] != c[1] for c in choices) <= 1:
        assert once["path_sha256"] == rel["path_sha256"]
        assert once.get("input_sha256") == rel.get("input_sha256")
        assert study.signature(once) == study.signature(rel)


def development():
    archive = study.controls()
    ordered = study.dev_jobs()
    fingerprint = study.manifest("dev", study.DEV, ordered)
    rows = []
    for job in ordered:
        raw = study.read(study.path_for("dev", *job))
        assert raw["manifest_sha256"] == fingerprint
        study.validate_dev(raw["rows"], job, archive)
        check_paths(raw["rows"])
        rows.extend(raw["rows"])
    checks = sum(r["verified"] is True for r in rows)
    gate = study.read(GATE)
    assert gate == study.dev_gate(rows, archive, fingerprint, checks)
    return gate, rows


def worst(remaining):
    assert remaining > 0
    return min(1000, remaining) + 129 * min(4000, remaining)


def validate(row, job):
    track, rep, arm = job
    assert track in study.TRANSFER and rep in range(5) and arm in ARMS
    assert (row["track"], row["rep"], row["scheme"]) == job
    assert row["verified"] is True and row["recording"]
    assert row["budget"] == budget(track)
    assert row["base_ms"] == initial_ms(track)
    assert row["wall_ms"] >= row["verification_ms"] > 0 and row["cpu_us"] > 0
    first = 1_000_000 + 10_000_000 * study.TRANSFER.index(track) + 1_000_000 * rep
    best, spent, prev_ref, elapsed, retained_hash = row["base_ms"], 0, None, 0, None
    assert 0 < len(row["passes"]) < 1_000_000
    for k, p in enumerate(row["passes"]):
        assert p["stream"] == first + k
        assert p["ref_ms"] == best
        assert p["trace"] == (best if prev_ref != best else 0)
        assert 0 < p["segments"] <= (best + 300 + 999) // 1000
        assert spent + p["trace"] + worst(best + 300) <= row["budget"]
        assert 0 < p["steps"] <= sum(worst(best + 300 - 1000 * i) for i in range(p["segments"]))
        assert spent + p["trace"] + p["steps"] == p["spent"] <= row["budget"]
        assert elapsed <= p["elapsed_ms"] <= row["wall_ms"]
        if p["interrupted"]:
            assert k == len(row["passes"]) - 1 and p["finish_ms"] is None
            assert p["spent"] + worst(best + 300 - p["segments"] * 1000) > row["budget"]
        elif p["finish_ms"] is not None:
            assert p["verified"] is True and len(p["input_sha256"]) == 64
            assert (p["segments"] - 1) * 1000 < p["finish_ms"] <= min(1000 * p["segments"], best + 300)
        if p["finish_ms"] is None:
            assert p["verified"] is None and p["input_sha256"] is None
        elapsed, spent, prev_ref = p["elapsed_ms"], p["spent"], best
        if p["finish_ms"] is not None and p["finish_ms"] < best:
            best = p["finish_ms"]
            retained_hash = p["input_sha256"]
        assert p["retained_ms"] == best
    if retained_hash is not None:
        assert row["input_sha256"] == retained_hash
    assert spent == row["ticks"] and best == row["finish_ms"]
    assert row["unused"] == row["budget"] - spent
    assert 0 <= row["unused"] < worst(best + 300) + (best if prev_ref != best else 0)


def load_transfer(job, fingerprint):
    raw = study.read(study.path_for("transfer", *job))
    assert raw["manifest_sha256"] == fingerprint
    validate(raw["row"], job)
    return raw["row"]


def run_transfer(count):
    gate, _ = development()
    if not gate["proceed"]:
        print("Development criterion missed. No additional searches.")
        return
    ordered = jobs()
    assert len(set(ordered)) == len(ordered) == 110
    assert sum(budget(track) for track, _, _ in ordered) == 30_880_000_000
    fingerprint = study.manifest("transfer", study.TRANSFER, ordered, EXTRA)

    def run(*job):
        start = study.now()
        row = study.node(JS, *job)
        validate(row, job)
        raw = {"start": start, "end": study.now(), "manifest_sha256": fingerprint, "row": row}
        study.write(study.path_for("transfer", *job), raw)
        return row["ticks"]

    todo = []
    for job in ordered:
        if study.path_for("transfer", *job).exists():
            load_transfer(job, fingerprint)
        else:
            todo.append(job)
    print(study.now(), "sealed", fingerprint)
    study.launch(todo, count, run)
    assert study.manifest("transfer", study.TRANSFER, ordered, EXTRA) == fingerprint
    rows = [load_transfer(job, fingerprint) for job in ordered]
    checks = study.verify_finished(rows, count)
    assert checks == len(ordered)
    summary = {
        "protocol_sha256": study.digest(study.PLAN),
        "manifest_sha256": fingerprint,
        "verified_retained": checks,
        "steps": sum(r["ticks"] for r in rows),
        "nominal": sum(r["budget"] for r in rows),
    }
    study.write(study.OUT / "transfer_check.json", summary)
    print(study.now(), summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=16)
    args = parser.parse_args()
    assert args.jobs > 0
    run_transfer(args.jobs)
