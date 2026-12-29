"""Launch and verify the four-stream guarded recovery panel inside the restricted checkout."""

from __future__ import annotations

import argparse
import os
import re
from functools import cache
from pathlib import Path

import acg_factorial_audit as audit
import acg_fixed_runs as x
import acg_layout_generate as gen
import acg_release_runs as release
import acg_retry_budget as policy

STUDY = "restarts"
PLAN = x.DOC / STUDY / "protocol.md"
WORKER = x.ROOT / "tools/acg_restarts.mjs"
ARCHIVE = release.OUT / "release.json"
COMPARATOR = release.OUT / "deadline.json"
FOUR = ("track", "seed", "worker", "receiver")
STATE = (
    "playback_state_sha256",
    "playback_input_sha256",
    "playback_position_sha256",
    "playback_heading_deg",
    "playback_checkpoint",
)


def expected_worker():
    """Check the change against the preserved original rather than reimplementing the search."""
    assert x.sha(release.JS) == "400a015cee5fb5f6e4932384da8ebd5b29ca332e8effe8ca0d5c556b5ca1ee8e"
    text = release.JS.read_text()
    imports = text[: text.index("/** For skipped decisions")].replace('from "./', 'from "./polysim/')
    code = (
        imports
        + 'import {expired, skipDecisions, splicePrefix, sweepFrom} from "./polysim/acg_release.mjs";\n\n'
        + text[text.index("function measure") : text.index("export function expired")]
        + text[text.index("export async function run") :]
    )
    code = code.replace("mode,h,control})", "mode,h,control,round,stream})")
    code = code.replace("const stream = (control ? 0", "const original = (control ? 0")
    code = code.replace(
        "  const env = await environment(name);",
        """  assert(!control && mode==="exchange" && h===8000 && [0,1,2,3].includes(round));
  assert(Number.isSafeInteger(stream) && (round===0 ? stream===original :
    (stream>=910000000+(round-1)*1000000 && stream<910000000+round*1000000)));
  const env = await environment(name);""",
    )
    code = code.replace(
        "  const generator = rng(stream);",
        """  const playback = {
    playback_state_sha256:sha(new Uint8Array(car.state)),
    playback_input_sha256:sha(applied.subarray(0,car.frames)),
    playback_position_sha256:sha(new Uint8Array(statePosition(car.state).buffer)),
    playback_heading_deg:stateHeading(car.state), playback_checkpoint:stateCheckpoint(car.state)};
  const generator = rng(stream);""",
    )
    code = code.replace("  const row = {", "  assert(draws<100000);\n  const row = {round,...playback,")
    return code


def streams(pairs, old):
    previous, historical = gen.spaced_streams()
    prior = sorted(set(historical) | {e[k] for e in previous for k in ("generation", "recovery")})
    assert len(prior) == 1804
    size = 2**32
    stride = pow(0x6D2B79F5, -1, size)
    positions = [s * stride % size for s in prior]
    records = {}
    for key in sorted(pairs):
        a, b = [old[*key, arm]["stream"] for arm in release.RECEIVERS]
        assert a == b and a in prior
        records[key] = [a]
    for wave in range(1, 4):
        for i, key in enumerate(sorted(pairs)):
            low = 910000000 + 1000000 * (wave - 1) + 1000 * i
            for stream in range(low, low + 1000):
                pos = stream * stride % size
                if all(100000 <= (pos - y) % size <= size - 100000 for y in positions):
                    positions.append(pos)
                    records[key].append(stream)
                    break
            else:
                raise ValueError("no reserved sequence for " + repr(key))
    return records, prior


def prepare():
    if not __debug__:
        raise ValueError("integrity checks require Python without -O")
    assert WORKER.read_text() == expected_worker()
    assert x.sha(ARCHIVE) == "55e96c7432a82038f25a91cdc8bd1e2b5c036d66b8ce6802cb6979e758f3946e"
    assert x.sha(COMPARATOR) == "63de26651169842078356ff4277f86c0a26130caef3b4a79ac1d7aa2f56db905"
    pairs, arms = release.source()
    original, disabled = {}, {}
    for src, subset in [(ARCHIVE, original), (COMPARATOR, disabled)]:
        for r in x.read(src)["rows"]:
            if r["control"] or r["h"] != 8000 or r["mode"] != "exchange":
                continue
            k = tuple(r[f] for f in FOUR)
            assert k not in subset
            release.verify(r, (*k, 8000, "exchange"), pairs, arms)
            subset[k] = r
    assert len(original) == 244 and set(original) == set(disabled)
    for k in original:
        for name in ("prefix_sha256", "lock_sha256", "stream", "b", "base_ms", "finish_ms", "input_sha256"):
            assert original[k][name] == disabled[k][name]
    assert sum(r["ticks"] for r in original.values()) == 680296344
    assert sum(r["ticks"] for r in disabled.values()) == 3177750077
    assert sum(policy.reserve(r) for r in original.values()) == 3213760224

    def impossible(k, i):
        raise AssertionError(("unexpected affordable unguarded repeat", k, i))

    for t in release.study.DEV:
        base = {k: r for k, r in disabled.items() if k[0] == t}
        for checks in (True, False):
            policy.allocation(base, impossible, direct=checks)
    labels, prior = streams(pairs, original)
    files = [
        *x.baseline_files(release.study.DEV),
        *gen.HIST,
        gen.PLAN,
        *release.EXTRA,
        *[release.study.path_for("dev", *k) for k in pairs],
        PLAN,
        WORKER,
        ARCHIVE,
        COMPARATOR,
        gen.VERIFY,
        Path(__file__),
        Path(gen.__file__),
        Path(release.study.__file__),
        Path(audit.__file__),
        Path(policy.__file__),
        x.ROOT / "tests/test_acg_retry_budget.py",
    ]
    phases = {}
    for name, rounds in [("baseline", [0]), ("fresh", [1, 2, 3])]:
        phase = STUDY + "/" + name
        jobs = sorted([(*k, w) for k in original for w in rounds], key=lambda j: (-original[j[:4]]["ticks"], j))
        manifest = x.make_manifest(
            phase,
            jobs,
            files,
            max_workers=8,
            plan_sha256=x.sha(PLAN),
            rounds=rounds,
            original_sha256=x.sha(ARCHIVE),
            comparator_sha256=x.sha(COMPARATOR),
            prior_labels=prior,
            streams=[dict(track=t, seed=s, worker=w, labels=v) for (t, s, w), v in labels.items()],
            total_reserve=sum(policy.reserve(original[j[:4]]) for j in jobs),
        )
        phases[name] = x.FixedStudy(phase, manifest)
    return phases, arms, original, labels


@cache
def cumulative(stream, limit):
    return audit.pulse_counts(stream, (limit + 999) // 1000)


def validate(job, data, original, labels):
    key, round_no = job[:4], job[-1]
    row = data["row"]
    historical = original[key]
    assert tuple(row[k] for k in FOUR) == key and row["round"] == round_no
    assert row["stream"] == labels[key[:3]][round_no]
    for name in (
        "track",
        "seed",
        "worker",
        "receiver",
        "h",
        "mode",
        "control",
        "base_ms",
        "b",
        "release",
        "prefix_ticks",
        "prefix_sha256",
        "lock_sha256",
    ):
        assert row[name] == historical[name], name
    assert row["cpu_us"] > 0 and row["wall_ms"] > 0
    for field in STATE[:3]:
        assert re.fullmatch("[a-f0-9]{64}", row[field])
    assert row["playback_checkpoint"] >= 0 and abs(row["playback_heading_deg"]) <= 360
    if round_no == 0:
        skip = {"cpu_us", "wall_ms", "recording"}
        assert {k: v for k, v in row.items() if k not in (skip | set(STATE) | {"round"})} == {
            k: v for k, v in historical.items() if k not in skip
        }
    limit = row["base_ms"] + 300
    start = row["b"] + row["h"]
    path = row["path"]
    counts = cumulative(row["stream"], limit)
    assert counts[-1] < 100000 and row["draws"] == counts[start // 1000]
    assert (row["terminal"] == "deadline") == (not path) == (row["release"] is None)
    total = row["base_ms"] + row["prefix_ticks"]
    for i, q in enumerate(path):
        a = start + 1000 * i
        assert q["a"] == a < limit and q["draws"] == counts[a // 1000 + 1]
        assert 0 < q["steps"] <= 129 * min(4000, limit - a) + min(1000, limit - a)
        assert -1 <= q["index"] <= 128 and (
            (q["index"] < 0) == (i == len(path) - 1 and row["terminal"] == "no_candidate")
        )
        total += q["steps"]
    assert row["ticks"] == total <= policy.reserve(row, False)
    assert policy.charge(row) <= policy.reserve(row)
    if not path:
        assert row["end_frame"] == row["prefix_ticks"]
    elif row["terminal"] == "limit":
        assert path[-1]["a"] < row["end_frame"] == limit <= path[-1]["a"] + 1000
    elif row["terminal"] == "no_candidate":
        assert row["end_frame"] == path[-1]["a"]
    else:
        assert (
            row["terminal"] == "finish" and path[-1]["a"] < row["finish_ms"] == row["end_frame"] <= path[-1]["a"] + 1000
        )
    return gen.verified(row, data["verification"], limit)


def audit_phase(entries, original, labels, baseline=None):
    roster = set()
    checks = {key: tuple(r[k] for k in STATE) for key, r in (baseline or {}).items()}
    for e in entries:
        job = tuple(e["job"])
        key = job[:4]
        r = e["row"]
        assert job not in roster and r["stream"] == labels[key[:3]][job[4]]
        roster.add(job)
        observed = tuple(r[k] for k in STATE)
        assert checks.setdefault(key, observed) == observed
    rounds = (1, 2, 3) if baseline else (0,)
    assert roster == {(*k, w) for k in original for w in rounds}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["check", "seal", "baseline", "fresh", "audit"])
    p.add_argument("--workers", type=int, default=3)
    args = p.parse_args()
    os.chdir(x.ROOT)
    phases, arms, original, labels = prepare()
    base, fresh = phases["baseline"], phases["fresh"]
    if args.action == "check":
        for q in (base, fresh):
            print(
                q.manifest["study"], len(q.jobs), "assignments", q.manifest["parameters"]["total_reserve"], "reserved"
            )
        for pair, seq in labels.items():
            for s in seq:
                assert cumulative(s, original[*pair, "standard"]["base_ms"] + 300)[-1] < 100000
        print("Checked all proposal draw envelopes and first-pass comparison ceilings.")
        return
    if args.action == "seal":
        assert all(not study.raw.exists() for study in phases.values())
        for q in (base, fresh):
            q.seal()
        return
    for q in (base, fresh):
        q.check(full=True)

    def acquire(job):
        payload = release.payload((*job[:4], 8000, "exchange"), arms)
        payload.update(stream=labels[job[:3]][job[4]], round=job[4])
        result = x.node(WORKER, payload, timeout=3600)
        return dict(row=result, verification=gen.verify_recording(result))

    def check(job, data):
        return validate(job, data, original, labels)

    def initial(entries):
        audit_phase(entries, original, labels)

    if args.action == "baseline":
        base.run(acquire, check, initial, workers=args.workers)
        return
    prior = gen.check_private(base, check, initial)
    records = {tuple(e["job"][:4]): e["row"] for e in prior["jobs"]}

    def subsequent(entries):
        audit_phase(entries, original, labels, records)

    if args.action == "fresh":
        fresh.run(acquire, check, subsequent, workers=args.workers)
    else:
        result = gen.check_private(fresh, check, subsequent)
        print(len(records), "old streams repeated,", len(result["jobs"]), "new stream assignments.")
        for group in (prior, result):
            print(
                group["study"],
                sum(e["row"]["verified"] is True for e in group["jobs"]),
                "finishes,",
                sum(bool(e["verification"] and e["verification"]["strict_violations"]) for e in group["jobs"]),
                "late crossings.",
            )


if __name__ == "__main__":
    main()
