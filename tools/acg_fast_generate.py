"""Fresh paired searches from the fastest starting recording on all fourteen study tracks."""

import argparse
import hashlib
import json
import os
from functools import lru_cache
from itertools import product
from pathlib import Path

import acg_factorial_audit as pulse
import acg_fixed_runs as x
import acg_layout_generate as legacy

ARMS = ("standard", "once")
TRACKS = tuple(sorted(legacy.TRACKS + pulse.TRACKS))
PAIRS = tuple(product(TRACKS, range(8)))
JOBS = [(*pair, a) for pair, a in product(PAIRS, ARMS)]
PLAN = x.DOC / "fast/protocol.md"
PLAN_SHA = "1f98e4bec46a47f1ffa6dddc573362ae266d696c389d99d8bc72de0e1d7c3df0"
RETRIES = x.OUT / "layouts/retries/results.json"
PRIOR_SHA = "13a48259bff0a941feb04605c7f0a49055a3b396f8d01681dd2d013cae202f1c"
LABEL_SHA = "65de6ff029a20fc45872cb9898d42d834bab0702958908a38d93da49988b7635"
RUNNER = x.ROOT / "tools/acg_fast_reference.mjs"
STUDY = "fast/generation"
WORKERS = 8
CAP = 27_000_000
STREAM_SPAN = 100_000
META = x.ROOT / "results/research/acg-audit/replay.json"


def references():
    meta = x.read(META)["tracks"]
    result = {}
    for track in TRACKS:
        times = [t["frames"] for t in meta[track]["tas"]]
        assert sorted(set(times)) == times and 0 < times[0] < times[-1]
        result[track] = [times[0], times[-1]]
    return result


def spaced(prior, pairs, span=STREAM_SPAN):
    """Generate the labels in phase-major order with a guard in both directions."""
    ring = 1 << 32
    inverse = pow(0x6D2B79F5, -1, ring)
    starts = [n * inverse % ring for n in prior]
    result = [dict(track=t, replicate=i) for t, i in pairs]
    for key, base in (("generation", 882_000_000), ("recovery", 883_000_000)):
        for i, entry in enumerate(result):
            first = base + i * 1000
            for label in range(first, first + 1000):
                pos = label * inverse % ring
                if all(span <= (pos - x) % ring <= ring - span for x in starts):
                    entry[key] = label
                    starts.append(pos)
                    break
            else:
                raise ValueError("No start within the planned block")
    return result


def labels():
    assert x.sha(RETRIES) == PRIOR_SHA
    retries = x.read(RETRIES)
    previous = retries["parameters"]["prior_labels"]
    new = {e["row"]["stream"] for e in retries["jobs"]}
    prior = sorted(set(previous) | new)
    assert retries["completed"] and (len(previous), len(new), len(prior)) == (2170, 162, 2332)
    streams = spaced(prior, PAIRS)
    payload = json.dumps(streams, sort_keys=True, separators=(",", ":")) + "\n"
    assert hashlib.sha256(payload.encode()).hexdigest() == LABEL_SHA
    return streams, prior


def search_bound(limit, start):
    assert start % 1000 == 0 and 0 <= start < limit
    return sum(129 * min(4000, limit - t) + min(1000, limit - t) for t in range(start, limit, 1000))


def reserve(t, phase):
    limit = t + 300
    if phase == "generation":
        return t + search_bound(limit, 0) + t + 3 * limit
    if phase == "qualification":
        return 2 * limit + 4 * (t + 2000) + 4 * (t + 3 * (t + 2000))
    if phase == "probes":
        return t + 3 * limit
    if phase == "play":
        return t + 2 * limit + 9000 + search_bound(limit, 9000) + t + 3 * limit
    raise ValueError("unknown stage")


def limits(refs):
    stages = ("generation", "qualification", "probes", "play")
    n = 2, 1, 2, 8
    bounds = {p: [reserve(refs[t][0], p) for t, _ in PAIRS] for p in stages}
    peak = tuple(max(cost) for cost in bounds.values())
    total = tuple(sum(cost) * m for cost, m in zip(bounds.values(), n, strict=True))
    assert peak == (25_261_194, 1_123_294, 199_208, 20_716_948) and max(peak) < CAP
    assert total == (3_008_133_888, 69_958_144, 24_313_216, 7_920_272_384)
    return dict(zip(stages, total, strict=True))


def prepare():
    if not __debug__:
        raise RuntimeError("Enable Python integrity assertions")
    assert x.sha(PLAN) == PLAN_SHA and len(TRACKS) == 14 and len(JOBS) == 224
    streams, prior = labels()
    refs = references()
    bound = limits(refs)["generation"]
    files = [
        *x.baseline_files(TRACKS),
        RETRIES,
        PLAN,
        RUNNER,
        Path(__file__),
        legacy.PLAN,
        Path(legacy.__file__),
        Path(pulse.__file__),
        x.ROOT / "tools/acg_independent_pair.mjs",
        x.ROOT / "tools/acg_blocks.mjs",
        x.ROOT / "tools/acg_crossref_pair_observer.mjs",
        x.ROOT / "tools/acg_guide_choice.mjs",
        x.ROOT / "tests/test_acg_fast_generate.py",
        x.ROOT / "tests/test_acg_fast_reference.mjs",
    ]
    params = dict(
        max_workers=WORKERS,
        cap=CAP,
        plan_sha256=PLAN_SHA,
        streams=streams,
        prior_labels=prior,
        references=refs,
        retries_sha256=PRIOR_SHA,
        total_reserve=bound,
    )
    plan = x.make_manifest(STUDY, JOBS, files, **params)
    return x.FixedStudy(STUDY, plan), {p: st for p, st in zip(PAIRS, streams, strict=True)}, refs


def check_success(row):
    verification = None
    if row["finish_ms"] is not None:
        verification = x.node(RUNNER, dict(event="verify", row=row), timeout=300)
    return dict(row=row, verification=verification)


def extra(row):
    """Cost of explicit checks only, with the opaque verifier calls counted separately."""
    return row["base_ms"] + 3 * row["finish_ms"] if row["finish_ms"] is not None else 0


@lru_cache(maxsize=224)
def draws(stream, limit):
    counts = pulse.pulse_counts(stream, (limit + 999) // 1000)
    assert counts[0] == 0 and 0 < counts[-1] < STREAM_SPAN
    return counts


def validate(job, data, streams, refs):
    t, r, arm = job
    assert set(data) == {"row", "verification"}
    row = data["row"]
    assert (row["track"], row["replicate"], row["arm"]) == job
    assert row["stream"] == streams[t, r]["generation"] and row["cap"] == CAP
    assert row["terminal"] in ("finish", "no_candidate", "limit") and row["base_ms"] == refs[t][0]
    base = row["base_ms"]
    limit = base + 300
    steps = row["ticks"]
    assert base < steps and steps + extra(row) <= reserve(base, "generation")
    path = row["decisions"]
    expected = draws(row["stream"], limit)
    assert 0 < len(path) < len(expected)
    first = None
    for i, d in enumerate(path):
        assert d["s"] == 1000 * i < limit and d["draws"] == expected[i + 1]
        assert d["selected"] == d["winners"][int(arm == "once" and first is None)]
        if first is None and d["choices"][0] != d["choices"][1]:
            first = d["s"]
        assert -1 <= d["selected"] <= 128 and (d["selected"] != -1 or i == len(path) - 1)
    assert row["draws"] == path[-1]["draws"] and row["first_split"] == first
    assert (row["terminal"] == "no_candidate") == (path[-1]["selected"] == -1)
    if row["terminal"] != "no_candidate":
        assert path[-1]["s"] < (row["finish_ms"] or limit) <= path[-1]["s"] + 1000
    return legacy.verified(row, data["verification"], limit)


def audit(entries):
    assert [tuple(e["job"]) for e in entries] == JOBS
    origins = {}
    for a, b in zip(entries[::2], entries[1::2], strict=True):
        left, right = a["row"], b["row"]
        for key in ("source_sha256", "prefix_sha256", "first_split", "base_ms", "stream"):
            assert left[key] == right[key]
        assert origins.setdefault(left["track"], left["source_sha256"]) == left["source_sha256"]
        split = left["first_split"]
        if split is None:
            assert left["decisions"] == right["decisions"] and left["input_sha256"] == right["input_sha256"]
        for d, e in zip(left["decisions"], right["decisions"], strict=False):
            assert d["draws"] == e["draws"]
            if split is None or d["s"] <= split:
                assert {k: v for k, v in d.items() if k != "selected"} == {
                    k: v for k, v in e.items() if k != "selected"
                }


def completed():
    study, streams, refs = prepare()
    data = legacy.check_private(study, lambda j, d: validate(j, d, streams, refs), audit)
    return study, data, streams, refs


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("check", "seal", "run", "audit"))
    p.add_argument("--workers", type=int, default=4)
    args = p.parse_args()
    os.chdir(x.ROOT)
    study, streams, refs = prepare()

    def acquire(job):
        track, rep, arm = job
        row = x.node(
            RUNNER,
            dict(
                event="generate",
                track=track,
                replicate=rep,
                stream=streams[track, rep]["generation"],
                arm=arm,
                cap=CAP,
            ),
            timeout=5400,
        )
        return check_success(row)

    def check(job, d):
        return validate(job, d, streams, refs)

    if args.action == "check":
        print(len(study.jobs), "generation jobs.", limits(refs))
    elif args.action == "seal":
        study.seal()
    elif args.action == "run":
        study.run(acquire, check, audit, workers=args.workers)
    else:
        data = legacy.check_private(study, check, audit)
        print(len(data["jobs"]), "verified generation entries", x.sha(study.target))


if __name__ == "__main__":
    main()
