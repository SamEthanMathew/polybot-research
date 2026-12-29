"""Independent numerical audit of the three fresh 8 s borrowed streams. No game files."""
from __future__ import annotations

from bisect import bisect_left, insort
from collections import Counter
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re

if __package__:
    from .acg_factorial_audit import pulse_counts
else:
    from acg_factorial_audit import pulse_counts

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "results/research/acg-followup"
LAYOUTS = BASE / "layouts"
FILE = LAYOUTS / "retries/results.json"
DOC = ROOT / "docs/research/acg-followup/layouts"
CAP = 20_000_000
TRACKS = ("desert-2", "desert-4", "desert-5", "summer-1", "summer-2", "summer-3", "summer-6", "winter-2", "winter-4")
ARMS = ("standard", "once")
FIXED = {
    "plan_sha256": (DOC / "retries-plan.md", "bc9cd4a050d5476f5edbdc0d01c6ccc1aa85fb36f8123bc763e25c34a91165a1"),
    "criteria_sha256": (DOC / "retry-criteria.md", "303caaeb8b92ef370b2339cd174cce1e264093e011074e1753b562f005ace66b"),
    "generation_sha256": (LAYOUTS / "generation/results.json", "03b3bd1039aa8607d1770c0d90fbf3c7099c2c5f7872dd0e3a2b300fcb9fd548"),
    "qualification_sha256": (LAYOUTS / "qualification/results.json", "51fd1e8b46a8db4073129d7ea505a19841ef1afb6cef4cf58cc29745a771d475"),
    "prediction_sha256": (LAYOUTS / "prediction/results.json", "fa0ae3f44f7034b7990a8c9b9d56767224409d2fe90e9791b834ffc1711fdd93"),
    "earlier_retries_sha256": (BASE / "restarts/fresh/results.json", "0c5092e20910748a55019b58a09c9898b98e1ef1160ebe48831a34d4429cd1d6"),
}


def check(test, label):
    if not test:
        raise ValueError(f"Retry audit failed at {label}")


def is_digest(s):
    return isinstance(s, str) and re.fullmatch("[0-9a-f]{64}", s) is not None


def public(items):
    obj = dict(items)
    check(len(items) == len(obj), "duplicate JSON key")
    check(not obj.keys() & {"recording", "cutoff_recording", "recordings", "keys", "controls", "tape", "trackData"},
          "private fields in numerical data")
    return obj


def fixed_inputs():
    data = {}
    for key, (path, expected) in FIXED.items():
        raw = path.read_bytes()
        check(hashlib.sha256(raw).hexdigest() == expected, key)
        if path.suffix == ".json":
            value = json.loads(raw, object_pairs_hook=public)
            check(value["completed"] is True and all(r["status"] == "completed" for r in value["jobs"]), key)
            data[key] = value
    return data


def prior_labels(generation, old):
    params = generation["parameters"]
    base = params["prior_labels"]
    check(len(base) == 1660 and base == sorted(set(base)), "historical labels")
    panel = {(e["track"], e["replicate"]): e for e in params["streams"]}
    check(len(panel) == 72 and set(panel) == {(t, i) for t in TRACKS for i in range(8)}, "panel streams")
    initial = set(base) | {e[p] for e in panel.values() for p in ("generation", "recovery")}
    check(len(initial) == 1804 and sorted(initial) == old["parameters"]["prior_labels"], "panel+historical starts")
    prior = {(r["track"], r["seed"], r["worker"]): r["labels"] for r in old["parameters"]["streams"]}
    check(len(prior) == 122 and len(old["jobs"]) == 732, "earlier retry schedule")
    used = set()
    for e in old["jobs"]:
        t, seed, worker, arm, wave = e["job"]
        check(arm in ARMS and wave in (1, 2, 3), "old label")
        seq = prior[t, seed, worker]
        check(seq[0] in initial and seq[wave] == e["row"]["stream"], "earlier stream code")
        used.add(seq[wave])
    check(len(used) == 366 and not used & initial, "prior retry starts")
    return sorted(initial | used), panel


def stream_schedule(prior, panel, eligible):
    """Check both immediate neighbours on the modular counter circle."""
    ring = 2**32
    inverse = pow(0x6D2B79F5, -1, ring)
    positions = sorted(value * inverse % ring for value in prior)
    labels = {key: [panel[key]["recovery"]] for key in sorted(eligible)}
    minimum = ring
    for wave in range(3):
        for i, key in enumerate(sorted(eligible)):
            base = 874_000_000 + 1_000_000 * wave + 1000 * i
            for label in range(base, base + 1000):
                pos = label * inverse % ring
                k = bisect_left(positions, pos)
                space = min((pos - positions[k - 1]) % ring, (positions[k % len(positions)] - pos) % ring)
                if space >= 100_000:
                    insort(positions, pos)
                    minimum = min(minimum, space)
                    labels[key].append(label)
                    break
            else:
                raise ValueError("No admissible label")
    return labels, minimum


def ceiling(item):
    t, b = item["base_ms"], item["b"]
    start, limit = b + 8000, t + 300
    # Applied commitments can be charged at most once through the limit.
    bound = item["reference_ticks"] + limit + t + 3 * limit
    for remaining in range(limit - start, 0, -1000):
        bound += 129 * min(remaining, 4000)
    return bound


@lru_cache(maxsize=200)
def counts(label, limit):
    return tuple(pulse_counts(label, (limit + 999) // 1000))


def context():
    inputs = fixed_inputs()
    generation = inputs["generation_sha256"]
    qualification = inputs["qualification_sha256"]
    prediction = inputs["prediction_sha256"]
    starts, panel = prior_labels(generation, inputs["earlier_retries_sha256"])
    generated = {tuple(e["job"]): e for e in generation["jobs"]}
    check(len(generated) == len(generation["jobs"]) == 144, "generation jobs")
    check(len(qualification["jobs"]) == 72 and len(prediction["jobs"]) == 432, "input schedule sizes")
    eligible = {}
    for e in qualification["jobs"]:
        pair = tuple(e["job"])
        q = e["qualification"]
        arms = [generated[(*pair, arm)] for arm in ARMS]
        split = arms[0]["row"]["first_split"]
        valid = split is not None and all(
            r["row"]["finish_ms"] is not None and r["row"]["finish_ms"] > split + 9000
            and not r["verification"]["strict_violations"] for r in arms
        )
        check(q["eligible"] is valid and q["eligible"] == (not q["exclusion_reasons"]), "eligibility")
        if valid:
            check(all(r["row"]["first_split"] == split and r["row"]["verified"] is True and
                      r["verification"]["fresh_process_verified"] is True for r in arms), "paired split")
            check(q["b"] == split + 1000 and q["geometry"] is not None, "cut")
            eligible[pair] = q
    check(Counter(k[0] for k in eligible) == dict(zip(TRACKS, (8, 7, 6, 3, 8, 7, 1, 8, 6))), "pair counts")
    predictions = {tuple(e["job"][:3]): e["row"] for e in prediction["jobs"] if e["job"][3:] == ["exchange", 8000]}
    check(set(predictions) == {(*k, a) for k in eligible for a in ARMS}, "receiver coverage")
    check(sum(v["handoff"]["early"] for v in predictions.values()) == 11, "playback exits")
    check(not any(v["handoff"]["finished_during_playback"] for v in predictions.values()), "playback finishes")
    labels, distance = stream_schedule(starts, panel, eligible)
    check(len(labels) == 54 and distance == 101_185, "stream spacing")
    ordered = sorted(predictions, key=lambda j: (-predictions[j]["base_ms"], j[0], j[1], ARMS.index(j[2])))
    jobs = [(*j, wave) for j in ordered for wave in (1, 2, 3)]
    maximum = max(counts(labels[j[:2]][j[3]], predictions[j[:3]]["base_ms"] + 300)[-1] for j in jobs)
    check(maximum < 100_000, "draw envelope")
    check(sum(ceiling(p) for p in predictions.values()) == 703_939_644, "per-round reserve")
    return dict(jobs=jobs, labels=labels, starts=starts, predictions=predictions, eligible=eligible,
                generated=generated, minimum_distance=distance, max_draws=maximum,
                prediction_manifest=prediction["manifest_sha256"])


def check_parameters(params, ctx):
    expected = {k: value for k, (_, value) in FIXED.items()}
    expected.update(max_workers=3, prediction_manifest=ctx["prediction_manifest"], cap=CAP,
                    mode="exchange", h=8000, guide="source", rounds=[1, 2, 3],
                    prior_labels=ctx["starts"], total_reserve=2_111_818_932,
                    streams=[dict(track=t, replicate=i, labels=values) for (t, i), values in ctx["labels"].items()])
    check(params == expected, "frozen parameters or stream schedule")


def verify_success(e, reference):
    r, v = e["row"], e["verification"]
    f, t = r["finish_ms"], r["base_ms"]
    success = f is not None
    check(success == (v is not None) == (r["terminal"] == "finish"), "verification presence")
    check(r["verified"] is (True if success else None), "verification flag")
    check(e["acquisition_verifier_calls"] == int(success), "acquisition verifier count")
    check(e["acquisition_verification_replay_ticks"] == (f or 0), "acquisition replay")
    if not success:
        check(r["input_sha256"] is None, "unexpected successful input")
        return 0
    check(set(v) == {"fresh_process_verified", "candidate_crossings", "reference_crossings", "strict_violations",
                     "verification_replay_ticks", "verifier_calls", "cpu_us", "wall_ms"}, "verification fields")
    check(is_digest(r["input_sha256"]) and type(f) is int and 0 < f <= t + 300, "finish frame")
    check(v["fresh_process_verified"] is True and v["verifier_calls"] == 1, "fresh verifier")
    check(v["verification_replay_ticks"] == t + 2 * f and v["cpu_us"] > 0 and v["wall_ms"] >= 0, "replay cost")
    actual = v["candidate_crossings"]
    check(v["reference_crossings"] == reference and len(actual) == len(reference), "checkpoint count")
    check(actual == sorted(actual) and all(type(x) is int and 0 < x <= f for x in actual), "checkpoint order")
    late = [dict(checkpoint=i, frame=x, limit=reference[i] + 2000)
            for i, x in enumerate(actual) if x > reference[i] + 2000]
    check(v["strict_violations"] == late, "strict crossing audit")
    return t + 3 * f


def check_job(job, e, ctx):
    r = e["row"]
    t, rep, receiver, wave = job
    pair = job[:2]
    q, pred = ctx["eligible"][pair], ctx["predictions"][job[:3]]
    search_fields = {"round_no", "stream", "guide", "guide_ms", "guide_window_covers_final", "limit_ms",
                     "checkpoint_limits", "lock_matches_guide", "prefix_through_handoff_matches_guide", "draws",
                     "path", "terminal", "end_frame", "finish_ms", "input_sha256", "verified"}
    check(set(r) - {"cutoff"} == set(pred) | search_fields, "unexpected search fields")
    check(all(type(r[k]) is int for k in ("replicate", "round_no", "stream", "draws", "end_frame",
                                          "cpu_us", "wall_ms", "ticks")), "search counters")
    check(tuple(r[k] for k in ("track", "replicate", "receiver", "round_no")) == job, "job label")
    check((r["h"], r["mode"], r["guide"]) == (8000, "exchange", "source"), "assignment")
    check(r["stream"] == ctx["labels"][pair][wave] and r["cap"] == CAP, "stream or cap")
    check(r["cpu_us"] > 0 and r["wall_ms"] >= 0, "worker costs")
    for name in ("handoff", "choice", "prefix_sha256", "lock_sha256", "reference_ticks", "donor", "base_ms", "b"):
        check(r[name] == pred[name], "handoff prediction for " + name)
    arms = [ctx["generated"][(*pair, a)] for a in ARMS]
    reference = arms[0]["verification"]["reference_crossings"]
    base, cut = q["base_ms"], q["b"]
    start, limit = cut + 8000, base + 300
    check((r["b"], r["base_ms"], r["limit_ms"], r["guide_ms"]) == (cut, base, limit, base), "clock")
    check(r["guide_sha256"] == arms[0]["row"]["source_sha256"] == pred["guide_sha256"]["source"], "guide")
    check(r["guide_window_covers_final"] is True and r["reference_ticks"] ==
          base + sum(v["row"]["finish_ms"] for v in arms), "guide traces")
    limits = [x + 2000 for x in reference]
    check(r["checkpoint_limits"] == limits, "source checkpoint deadlines")
    donor = ARMS[1 - ARMS.index(receiver)]
    prefix, window = q["geometry"]["cut"][receiver], q["geometry"]["windows"]["8000"]
    check(r["donor"] == donor and r["prefix_sha256"] == prefix["prefix_sha256"], "prefix")
    check(r["lock_sha256"] == window[donor] and r["lock_matches_guide"] is (window[donor] == window["source"]), "lock")
    hand, path, term = r["handoff"], r["path"], r["terminal"]
    frame, cp = hand["frame"], hand["checkpoint"]
    check(cut <= frame <= start and 0 <= cp <= len(limits), "handoff frame or checkpoint")
    expired = cp < len(limits) and frame > limits[cp]
    check(hand["early"] is expired and not hand["finished_during_playback"], "playback status")
    check((not path) == expired == (term == "deadline"), "playback exit")
    match = None if expired else prefix["matches_source"] and r["lock_matches_guide"]
    check(r["prefix_through_handoff_matches_guide"] is match, "input overlap")
    end = r["end_frame"]
    if expired:
        check(frame == end == limits[cp] + 1, "early cutoff frame")
    else:
        check(frame == start, "scheduled handoff")
        if term == "no_candidate":
            check(path[-1]["index"] == -1 and end == path[-1]["a"], "empty pool")
        else:
            check(term in ("finish", "limit") and end == (r["finish_ms"] or limit), "terminal frame")
            check(path[-1]["a"] < end <= path[-1]["a"] + 1000, "last commitment")
    schedule = counts(r["stream"], limit)
    check(r["draws"] == schedule[start // 1000], "skipped randomness")
    ticks = r["reference_ticks"] + frame
    for i, d in enumerate(path):
        a = start + i * 1000
        check(set(d) == {"a", "index", "draws", "steps"} and all(type(x) is int for x in d.values()), "pool fields")
        check(d["a"] == a < limit and -1 <= d["index"] <= 128, "pool time or index")
        check((d["index"] == -1) == (term == "no_candidate" and i == len(path) - 1), "selected action")
        check(d["draws"] == schedule[a // 1000 + 1], "proposal draws")
        commit = min(1000, end - a)
        check(0 <= commit <= limit - a and 129 <= d["steps"] - commit <= 129 * min(4000, limit - a),
              "rollout and commitment steps")
        ticks += d["steps"]
    check(("cutoff" in r) == (term == "limit"), "limit metadata")
    if term == "limit":
        saved = r["cutoff"]
        check(set(saved) == {"frame", "checkpoint", "finished", "input_sha256", "state_sha256", "fields_sha256",
                             "handoff_fields_sha256", "recording_sha256"}, "cutoff fields")
        check(saved["frame"] == end == limit and saved["finished"] is False and
              cp <= saved["checkpoint"] <= len(limits), "limit state")
        for k in ("input_sha256", "state_sha256", "fields_sha256", "handoff_fields_sha256", "recording_sha256"):
            check(is_digest(saved[k]), "cutoff " + k)
    direct = verify_success(e, reference)
    check(ticks == r["ticks"] and ticks + direct <= ceiling(pred) <= CAP, "charged steps or reserve")
    return direct


def check_entries(entries, ctx):
    check([tuple(e["job"]) for e in entries] == ctx["jobs"] and len(entries) == 324, "schedule order or coverage")
    totals, stages, outputs, cutoffs = Counter(), Counter(), {}, {}
    for e in entries:
        job, row = tuple(e["job"]), e["row"]
        check(set(e) == {"job", "status", "wall_ms", "row", "verification", "acquisition_verification_replay_ticks",
                         "acquisition_verifier_calls"}, "job fields")
        check(e["status"] == "completed" and e["wall_ms"] >= 0, "incomplete task")
        direct = check_job(job, e, ctx)
        if row["terminal"] == "finish":
            signature = row["finish_ms"], e["verification"]["candidate_crossings"]
            check(outputs.setdefault((job[0], row["input_sha256"]), signature) == signature, "identical finish")
            totals["late_verified"] += bool(e["verification"]["strict_violations"])
        if row["terminal"] == "limit":
            ident = job[:3]
            digest = row["cutoff"]["handoff_fields_sha256"]
            check(cutoffs.setdefault(ident, digest) == digest, "changed saved handoff")
        stages[row["terminal"]] += 1
        totals["attempts"] += 1
        totals["search_ticks"] += row["ticks"]
        totals["replay_ticks"] += direct
        totals["verifier_calls"] += 2 * int(row["terminal"] == "finish")
        totals["summed_job_ms"] += e["wall_ms"]
    check(stages["deadline"] == 33, "early playback exits")
    return dict(totals=totals, terminals=stages, distinct_finishes=len(outputs),
                minimum_stream_distance=ctx["minimum_distance"], maximum_draw_envelope=ctx["max_draws"])


def verify():
    ctx = context()
    data = json.loads(FILE.read_bytes(), object_pairs_hook=public)
    check(set(data) == {"study", "completed", "manifest_sha256", "parameters", "jobs"}, "ledger fields")
    check(data["completed"] is True and data["study"] == "layouts/retries", "phase")
    check(is_digest(data["manifest_sha256"]), "local seal")
    check_parameters(data["parameters"], ctx)
    return check_entries(data["jobs"], ctx)


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True))
