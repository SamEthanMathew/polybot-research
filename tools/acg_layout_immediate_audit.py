"""Independent public audit of the h=0 Standard control, without recovery, private files or simulation.

The reduced ledgers identify the scheduled observations, estimates and verdicts.
They cannot reproduce the physics, certify a chronology or verify the nearest
position geometrically without the underlying traces.
"""

from __future__ import annotations

import hashlib
import json
import math
from bisect import bisect_right
from collections import Counter
from itertools import product
from pathlib import Path

if __package__:
    from . import acg_guide_audit as guide
    from . import acg_layout_audit as layout
else:
    import acg_guide_audit as guide
    import acg_layout_audit as layout

check = layout.check
PLAN = "f4b282d4d0ebfbd94e7f40076458711349334c3ebfc8b40d84365a2760792afd"
INTENT = "6b24ccce3f2654c949048b741b64611d0896fd55b70653238cfd4cd973e79379"
EMPTY = hashlib.sha256(b"").hexdigest()
LABELS = ("track", "replicate", "receiver", "mode", "h", "guide")
TREATMENT = ("immediate", 0, "source")


def load(directory):
    data, hashes = {}, {}
    for label in ("generation", "qualification"):
        data[label], hashes[label] = layout.read_ledger(directory, label)
    for label in ("prediction", "immediate"):
        d, hashes[label] = guide.read(directory / label / "results.json")
        check(d["study"] == "layouts/" + label and d["completed"] is True, label, "incomplete phase")
        check(layout.is_hash(d["manifest_sha256"]), label, "missing manifest")
        data[label] = d
    for label in ("incumbent-intent", "incumbent-policy"):
        data[label], hashes[label] = guide.read(directory / (label + ".json"))
    intent = data["incumbent-intent"]
    check(hashes["incumbent-intent"] == INTENT and intent["plan_sha256"] == PLAN, "intent", "plan changed")
    check(intent["generation_manifest_sha256"] == data["generation"]["manifest_sha256"], "intent", "generation seal")
    check(0 < intent["generation_jobs_completed"] < 144, "intent", "generation progress")
    for name in ("qualification", "prediction", "recovery"):
        check(intent[name + "_started"] is False, "intent", "late decision")
    qp = data["qualification"]["parameters"]
    check(qp["generation_sha256"] == hashes["generation"], "qualification", "unlinked generation")
    check(qp["generation_manifest"] == data["generation"]["manifest_sha256"], "qualification", "generation manifest")
    shared = {k + "_sha256": hashes[k] for k in ("generation", "qualification")}
    pp = dict(
        **shared,
        max_workers=6,
        guides=list(layout.GUIDES),
        cap=guide.PREDICT_CAP,
        plan_sha256=guide.CHOICE_PLAN,
        intent_sha256=guide.INTENT,
    )
    check(pp.items() <= data["prediction"]["parameters"].items(), "prediction", "schedule or upstream links")
    expected = dict(
        **shared,
        max_workers=3,
        guides=list(layout.GUIDES),
        cap=layout.CAP,
        h=0,
        guide="source",
        prediction_sha256=hashes["prediction"],
        prediction_manifest=data["prediction"]["manifest_sha256"],
        layout_plan_sha256=layout.PLAN,
        plan_sha256=PLAN,
        intent_sha256=INTENT,
        policy_sha256=hashes["incumbent-policy"],
    )
    check(data["immediate"]["parameters"] == expected, "immediate", "design, budget or digest link")
    bound = data["incumbent-policy"]["inputs"]
    base = "results/research/acg-followup/layouts/"
    for label in ("generation", "qualification", "prediction"):
        check(bound[base + label + "/results.json"] == hashes[label], label, "policy digest link")
    check(bound[base + "incumbent-intent.json"] == INTENT, "policy", "intent link")
    check(bound["docs/research/acg-followup/layouts/incumbent-plan.md"] == PLAN, "policy", "plan link")
    return data, hashes


def eligibility(data):
    """Recompute both success requirements and all exclusions before seeing the immediate jobs."""
    streams = layout.streams(data["generation"]["parameters"])
    generated = layout.indexed(data["generation"], ((*p, a) for p in layout.PAIRS for a in layout.ARMS))
    qrows = layout.indexed(data["qualification"], layout.PAIRS)
    known, prior, selected = {}, Counter(), {}
    for pair in layout.PAIRS:
        arms = {a: generated[*pair, a] for a in layout.ARMS}
        b = layout.check_generation(pair, arms, streams[pair]["generation"], known, prior)
        q = qrows[pair]["qualification"]
        if layout.check_qualification(pair, arms, q, b, known, prior):
            selected[pair] = q, arms, streams[pair]["recovery"]
    check(selected, "qualification", "no selected pairs")
    order = sorted(selected, key=lambda p: (-selected[p][0]["base_ms"], p))
    pred_keys = ((*p, r, m, h) for p in order for r, m, h in product(layout.ARMS, layout.MODES, layout.HORIZONS))
    preds = layout.indexed(data["prediction"], pred_keys)
    actions = data["incumbent-policy"]["rows"]
    keys = [(*pair, r, h) for pair in selected for r, h in product(layout.ARMS, layout.HORIZONS)]
    check([tuple(row["key"]) for row in actions] == keys, "policy", "missing, repeated or reordered receiver")
    for row in actions:
        t, rep, r, h = row["key"]
        q, arms, _ = selected[t, rep]
        cut = q["geometry"]["cut"][r]
        check(row["source_matches"] is cut["matches_source"], row["key"], "prefix compatibility")
        time = arms[r]["row"]["finish_ms"]
        prior_time = min(time, q["base_ms"]) if cut["matches_source"] else time
        check((row["receiver_ms"], row["incumbent_ms"]) == (time, prior_time), row["key"], "incumbent time")
        check(row["remaining_ms"] == prior_time - q["b"], row["key"], "time remaining")
        for mode in layout.MODES:
            probe = preds[t, rep, r, mode, h]["row"]
            check(probe["prefix_sha256"] == cut["prefix_sha256"], row["key"], "prediction prefix")
            hand = probe["handoff"]
            check(row[mode + "_probe_steps"] == hand["frame"], row["key"], "probe charge")
            if hand["early"]:
                value = None
            elif hand["finished_during_playback"]:
                value = hand["frame"]
            else:
                value = probe["choice"]["scores"]["source"]["estimate"]
            check(row[mode + "_estimate"] == value, row["key"], "probe estimate")
        estimates = dict(now=prior_time, own=row["own_estimate"], exchange=row["exchange_estimate"])
        for rule, options in (("both", ("now", "own", "exchange")), ("solo", ("now", "own"))):
            best = min((a for a in options if estimates[a] is not None), key=estimates.__getitem__)
            check(row[rule] == best, row["key"], "policy mismatch")
    return selected, known


def case(key, entry, q, arms, stream, counts, known, totals):
    """Check the cut itself and bound every decision, replay and verification charge."""
    r = entry["row"]
    track, _, receiver = key[:3]
    check(tuple(r[k] for k in LABELS) == key and key[3:] == TREATMENT, key, "case label")
    check("cutoff" not in r and "cutoff_recording" not in entry, key, "unexpected stored timeout")
    cut = q["geometry"]["cut"][receiver]
    b, T = q["b"], q["base_ms"]
    check(
        (r["stream"], r["donor"], r["b"], r["base_ms"]) == (stream, receiver, b, T), key, "source, receiver or stream"
    )
    check((r["guide_ms"], r["guide_sha256"]) == known["source", track], key, "source guide")
    check(r["limit_ms"] == T + 300 and r["guide_window_covers_final"] is True, key, "terminal cap")
    check(r["checkpoint_limits"] == [x + 2000 for x in known[track]], key, "source deadlines")
    check(r["lock_sha256"] == EMPTY and r["lock_matches_guide"] is True, key, "nonempty playback")
    check(r["prefix_through_handoff_matches_guide"] is cut["matches_source"], key, "prefix match")
    hand = r["handoff"]
    check(hand["frame"] == b and hand["early"] is hand["finished_during_playback"] is False, key, "handoff")
    check(r["prefix_sha256"] == hand["input_sha256"] == cut["prefix_sha256"], key, "wrong prefix")
    check(hand["position_sha256"] == cut["position_sha256"] and layout.is_hash(hand["state_sha256"]), key, "cut state")
    check(-180 <= hand["heading_deg"] <= 180, key, "heading")
    check(hand["checkpoint"] == cut["checkpoint"], key, "cut progress")
    durations = {"source": T}
    crossings = {"source": known[track]}
    for arm, original in arms.items():
        durations[arm] = original["row"]["finish_ms"]
        crossings[arm] = original["verification"]["candidate_crossings"]
    check(r["reference_ticks"] == sum(durations.values()), key, "all three references")
    choice = r["choice"]
    check(set(choice["scores"]) == set(layout.GUIDES), key, "missing candidate guide")
    for name in layout.GUIDES:
        exact = name == receiver or (name == "source" and cut["matches_source"])
        guide.score_components(key, hand, choice["scores"][name], crossings[name], durations[name], exact)
    for label, field in (("by_score", "estimate"), ("by_time", "duration")):
        scores = [choice["scores"][g][field] for g in layout.GUIDES]
        winner = layout.GUIDES[scores.index(min(scores))]
        check(choice[label] == dict(guide=winner, ties=scores.count(min(scores))), key, "incorrect diagnostic choice")
    check(r["path"] and r["terminal"] in {"no_candidate", "limit", "finish"}, key, "absent decision")
    layout.check_search(r, key, counts, totals)
    layout.check_success(entry, T + 300, known, totals, "immediate")
    if entry["verification"]:
        actual = entry["verification"]["candidate_crossings"]
        index = bisect_right(actual, b)
        check(index == hand["checkpoint"] and actual[:index] == crossings[receiver][:index], key, "prefix crossings")
    prior = min(T, durations[receiver]) if cut["matches_source"] else durations[receiver]
    work = guide.one_pass(entry, prior)
    charge = r["ticks"] + (T + 3 * r["finish_ms"] if r["finish_ms"] else 0)
    check(work["including_replays"] == charge <= layout.CAP, key, "standardized pass accounting")
    work["attempts"] += 1
    return work


def verify(directory=layout.DIRECTORY):
    """Return the independently checked immediate counts and costs without reading crossed outcomes."""
    data, hashes = load(Path(directory))
    selected, known = eligibility(data)
    jobs = [(*p, r, *TREATMENT) for p in selected for r in layout.ARMS]
    entries = layout.indexed(data["immediate"], jobs)
    totals, work = Counter(), Counter()
    by_track = {t: Counter(attempts=0, finishes=0) for t in layout.TRACKS}
    for pair, (q, arms, stream) in selected.items():
        counts = layout.pulse_counts(stream, math.ceil((q["base_ms"] + 300) / 1000))
        check(counts[-1] < 100000, pair, "stream spacing")
        headings = []
        for receiver in layout.ARMS:
            key = *pair, receiver, *TREATMENT
            observed = case(key, entries[key], q, arms, stream, counts, known, totals)
            work.update(observed)
            by_track[pair[0]].update(observed)
            headings.append(entries[key]["row"]["handoff"]["heading_deg"])
        angle = abs((headings[0] - headings[1] + 540) % 360 - 180)
        check(angle == q["geometry"]["heading_deg"], pair, "pair heading changed")
    check(work["attempts"] == len(selected) * 2 and work["finishes"] == totals["immediate_finishes"], "count", "total")
    check(
        work["including_replays"]
        == totals["recovery_ticks"] + totals["acquisition_replay_ticks"] + totals["fresh_replay_ticks"],
        "work",
        "total",
    )
    check(work["verifier_calls"] == totals["verifier_calls"] == 2 * work["finishes"], "verifier", "total")
    return dict(
        sha256=hashes,
        eligible_pairs=len(selected),
        immediate_jobs=len(jobs),
        strict_violations=totals["immediate_late_finishes"],
        work=dict(work),
        by_track={t: dict(value) for t, value in by_track.items()},
    )


if __name__ == "__main__":
    result = verify()
    print(json.dumps(result, sort_keys=True, indent=2))
