"""Audit one-shot guide selection from the four public layout ledgers and intent.

No acquisition modules, private inputs or game calls. The existing public layout
audit checks eligibility, streams, shared windows, search paths and verification
records. Here the score is recomputed from its logged components. The reduced
records cannot prove nearest-row optimality, the physical measurements, the
external chronology of a local seal, or execution in the original game.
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
    from . import acg_layout_audit as layout
else:
    import acg_layout_audit as layout

check = layout.check
GUIDES = ("source", "standard", "once")
POLICIES = (*GUIDES, "playback", "fastest", "score")
CONDITIONS = tuple(product(("own", "exchange"), (3000, 8000)))
LABELS = ("track", "replicate", "receiver", "mode", "h")
CHOICE_PLAN = "21c6ff48c37d6fb4551436b03a8e283347d66be6fa7b0a65f4f83cb7759e0b9f"
INTENT = "093d5bacb9c3c96befcc1589d37a4a5bf7a4e3f68cb829c6cfeef60b7cf4c883"
PREDICT_CAP = 160_000
MAX_LIMIT = 36_965 + 300


def read(path):
    raw = path.read_bytes()
    return json.loads(raw, object_pairs_hook=layout.public_object), hashlib.sha256(raw).hexdigest()


def ledgers(directory, original):
    """Check the intent pinned before qualification and both forward links."""
    intent, digest = read(directory / "choice-intent.json")
    check(digest == INTENT and intent["plan_sha256"] == CHOICE_PLAN, "choice", "intent or study plan changed")
    check(intent["qualification_started"] is intent["recovery_started"] is False, "choice", "intent timing")
    check(0 < intent["generation_completed"] < original["generation_jobs"], "choice", "generation progress")
    data, hashes = {}, {}
    for name in ("generation", "qualification", "prediction", "recovery"):
        data[name], hashes[name] = read(directory / name / "results.json")
        if name != "prediction":
            check(hashes[name] == original["sha256"][name], name, "ledger changed during audit")
    check(intent["generation_manifest"] == data["generation"]["manifest_sha256"], "choice", "generation seal")
    prediction = data["prediction"]
    check(prediction["study"] == "layouts/prediction" and prediction["completed"] is True, "prediction", "phase")
    check(layout.is_hash(prediction["manifest_sha256"]), "prediction", "manifest")
    required = dict(
        plan_sha256=CHOICE_PLAN,
        intent_sha256=INTENT,
        generation_sha256=hashes["generation"],
        qualification_sha256=hashes["qualification"],
        max_workers=6,
        guides=list(GUIDES),
        cap=PREDICT_CAP,
    )
    check(required.items() <= prediction["parameters"].items(), "prediction", "inputs, order or budget")
    rp = data["recovery"]["parameters"]
    check(rp["prediction_sha256"] == hashes["prediction"], "recovery", "unlinked predictions")
    check(rp["prediction_manifest"] == prediction["manifest_sha256"], "recovery", "unlinked prediction seal")
    return data, hashes


def score_components(key, hand, record, crossings, duration, exact_prefix):
    """Validate one aligned row, independently using the verified guide's crossings."""
    ints = {"duration", "matched_tick", "lag", "checkpoint"}
    fields = {"distance_m", "heading_deg", "signed_deficit_mps", "value", "estimate"}
    check(set(record) == ints | fields | {"same_checkpoint"}, key, "score fields")
    check(all(type(record[k]) is int for k in ints), key, "noninteger guide measurement")
    check(all(type(record[k]) in (int, float) and math.isfinite(record[k]) for k in fields), key, "nonfinite term")
    frame, matched = hand["frame"], record["matched_tick"]
    check(record["duration"] == duration and 1 <= matched <= duration, key, "guide or row")
    lag = frame - matched
    check(-4000 <= lag <= 4000 and record["lag"] == lag, key, "match window or signed lag")
    progress = bisect_right(crossings, matched)
    check(record["checkpoint"] == progress, key, "checkpoint at matched row")
    check(record["same_checkpoint"] is (progress == hand["checkpoint"]), key, "checkpoint agreement")
    dist, speed, angle = (float(record[f]) for f in ("distance_m", "signed_deficit_mps", "heading_deg"))
    check(dist >= 0 and 0 <= angle <= 180, key, "distance or heading range")
    # Match the sequence of binary64 additions in Standard. Add guide duration last.
    value = lag + 100 * dist
    value += 20 * max(0.0, speed)
    value += 5 * angle
    estimate = value + duration
    check(record["value"] == value and record["estimate"] == estimate >= frame, key, "Standard score")
    if exact_prefix:
        # The current tick itself is a zero-distance match. An earlier tie is legitimate.
        check(frame < duration and dist == 0 and lag >= 0, key, "known prefix alignment")
        check(lag or (speed == angle == 0 and record["same_checkpoint"]), key, "self-match disagreement")
    return estimate


def check_prediction(key, pred, branches, arms, repeats):
    hand = pred["handoff"]
    frame, base = hand["frame"], pred["base_ms"]
    check(tuple(pred[k] for k in LABELS) == key, key, "prediction labels")
    check(pred["cap"] == PREDICT_CAP and type(frame) is int, key, "prediction budget or handoff frame")
    common = (*LABELS, "b", "base_ms", "donor", "prefix_sha256", "lock_sha256", "handoff", "choice", "reference_ticks")
    metadata = {"guide_sha256", "ticks", "cap", "cpu_us", "wall_ms"}
    check(set(pred) == set(common) | metadata, key, "unexpected prediction fields")
    controls = {"frame", "checkpoint", "early", "finished_during_playback", "heading_deg"}
    check(set(hand) == controls | {"position_sha256", "input_sha256", "state_sha256"}, key, "handoff fields")
    check(
        type(hand["checkpoint"]) is int and type(hand["early"]) is type(hand["finished_during_playback"]) is bool,
        key,
        "handoff types",
    )
    guides = {}
    for name in GUIDES:
        row = branches[name]["row"]
        check(all(row[f] == pred[f] for f in common), (*key, name), "prediction differs from executed handoff")
        guides[name] = row["guide_ms"]
    tapes = {g: branches[g]["row"]["guide_sha256"] for g in GUIDES}
    check(pred["guide_sha256"] == tapes and guides["source"] == base, key, "guide order or identity")
    refs = sum(guides.values())
    check(pred["ticks"] == refs + frame <= PREDICT_CAP and pred["reference_ticks"] == refs, key, "prediction work")
    check(pred["b"] + pred["h"] < min(guides[a] for a in layout.ARMS), key, "insufficient solution window")
    choice = pred["choice"]
    if hand["early"] or hand["finished_during_playback"]:
        check(choice is None, key, "playback stop given a choice")
        common_exit = ("terminal", "finish_ms", "input_sha256", "end_frame", "ticks")
        check(len({tuple(e["row"][k] for k in common_exit) for e in branches.values()}) == 1, key, "playback exit")
        return
    check(set(choice) == {"scores", "by_score", "by_time"}, key, "choice structure")
    check(set(choice["scores"]) == set(GUIDES), key, "score coverage")
    estimates = {}
    for g in GUIDES:
        if g == "source":
            crossings = arms["standard"]["verification"]["reference_crossings"]
        else:
            crossings = arms[g]["verification"]["candidate_crossings"]
        record = choice["scores"][g]
        matched = branches[g]["row"]["prefix_through_handoff_matches_guide"]
        estimates[g] = score_components((*key, g), hand, record, crossings, guides[g], matched)
        # The score cannot depend on the two *other* tapes, even across replicates.
        ident = key[0], hand["input_sha256"], tapes[g]
        check(repeats.setdefault(ident, record) == record, key, "same controls and guide changed score")
    for field, values in (("by_score", estimates), ("by_time", guides)):
        selected = min(GUIDES, key=values.get)
        ties = sum(v == values[selected] for v in values.values())
        check(type(choice[field]["ties"]) is int, key, "tie count")
        check(choice[field] == {"guide": selected, "ties": ties}, key, f"{field} ranking or tie priority")


def replay_cost(entry):
    fresh = entry["verification"] or {}
    if fresh:
        runtime(fresh)
    return Counter(
        acquisition_replay=entry["acquisition_verification_replay_ticks"],
        fresh_replay=fresh.get("verification_replay_ticks", 0),
        verifier_calls=entry["acquisition_verifier_calls"] + fresh.get("verifier_calls", 0),
        fresh_cpu_us=fresh.get("cpu_us", 0),
        fresh_wall_ms=fresh.get("wall_ms", 0),
    )


def runtime(row):
    check(all(type(row[k]) is int and row[k] >= 0 for k in ("cpu_us", "wall_ms")), "cost", "worker time")
    return Counter(cpu_us=row["cpu_us"], wall_ms=row["wall_ms"])


def one_pass(entry, prior):
    """Account for a single selected pass including explicit replay checks."""
    row = entry["row"]
    work = replay_cost(entry)
    work.update(runtime(row))
    work["job_wall_ms"] = entry["wall_ms"]
    steps = row["ticks"]
    frame = row["handoff"]["frame"]
    commit = row["end_frame"] - frame
    rollout = sum(d["steps"] for d in row["path"]) - commit
    work.update(reference=row["reference_ticks"], playback=frame, rollout=rollout, commitment=commit)
    check(steps == work["reference"] + frame + commit + rollout, entry["job"], "one-pass step total")
    limit, base = row["limit_ms"], row["base_ms"]
    scheduled = row["b"] + row["h"]
    decisions = math.ceil((limit - scheduled) / 1000)
    # One candidate replay at acquisition, source and two candidate replays in the fresh check.
    reserve = work["reference"] + scheduled + decisions * 517_000 + base + 3 * limit
    work["steps"] = steps
    work["including_replays"] = steps + work["acquisition_replay"] + work["fresh_replay"]
    check(work["including_replays"] <= reserve < layout.CAP, entry["job"], "measured work or analytical reserve")
    finish, path = row["finish_ms"], row["path"]
    if not path:
        stage = "playback_finish" if finish else "playback_deadline"
    elif row["terminal"] == "no_candidate":
        stage = "first_empty" if len(path) == 1 else "later_empty"
    else:
        stage = row["terminal"]
    work[stage] += 1
    work["finishes"] += finish is not None
    work["acted"] += bool(path and path[0]["index"] >= 0)
    for label, reference in (("source", base), ("prior", prior)):
        gain = max(0, reference - finish) if finish is not None else 0
        work[f"wins_{label}"] += gain > 0
        work[f"gain_{label}_ms"] += gain
    return work


def transition(left, right):
    return ("neither", "baseline_only", "score_only", "both")[2 * int(left) + int(right)]


def summarize(cases):
    """Count one observation per assigned receiver, including both pre-handoff exits."""
    outcomes = {p: Counter() for p in POLICIES}
    versus = {p: Counter(both=0, score_only=0, baseline_only=0, neither=0) for p in POLICIES if p != "score"}
    info = Counter(n=len(cases), choices=0, any_finish=0, outcome_varies=0, exact_prefix=0, differs_fastest=0)
    for rule in ("score", "fastest"):
        info[f"{rule}_ties"] = info[f"{rule}_checkpoint_mismatch"] = 0
        for guide in GUIDES:
            info[f"{rule}_chose_{guide}"] = 0
    for pred, branches in cases:
        choice, donor = pred["choice"], pred["donor"]
        prior = min(e["row"]["guide_ms"] for e in branches.values())
        work = {g: one_pass(e, prior) for g, e in branches.items()}
        if choice is None:
            selected = dict.fromkeys(POLICIES, "source")
        else:
            info["choices"] += 1
            best, fastest = choice["by_score"], choice["by_time"]
            selected = {g: g for g in GUIDES}
            selected.update(score=best["guide"], fastest=fastest["guide"], playback=donor)
            info["differs_fastest"] += best["guide"] != fastest["guide"]
            info["exact_prefix"] += any(e["row"]["prefix_through_handoff_matches_guide"] for e in branches.values())
            for method, rule in (("score", best), ("fastest", fastest)):
                info[f"{method}_chose_{rule['guide']}"] += 1
                info[f"{method}_ties"] += rule["ties"] > 1
                info[f"{method}_checkpoint_mismatch"] += not choice["scores"][rule["guide"]]["same_checkpoint"]
        successes = [bool(w["finishes"]) for w in work.values()]
        info["any_finish"] += any(successes)
        info["outcome_varies"] += len(set(successes)) > 1
        info["solution_trace_ticks"] += pred["reference_ticks"] - pred["base_ms"]
        for policy, guide in selected.items():
            outcomes[policy].update(work[guide])
            if policy != "score":
                pair = transition(work[selected["score"]]["finishes"], work[guide]["finishes"])
                versus[policy][pair] += 1
    for name, cells in versus.items():
        check(cells.total() == len(cases), name, "paired denominator")
        check(cells["both"] + cells["score_only"] == outcomes["score"]["finishes"], name, "selected margin")
        check(cells["both"] + cells["baseline_only"] == outcomes[name]["finishes"], name, "comparison margin")
    return dict(counts=info, policies=outcomes, score_vs=versus)


def phase_costs(data, original):
    """Distinguish all acquired jobs from a hypothetical one-pass policy."""
    costs, checks = {}, Counter()
    for name, ledger in data.items():
        cost = Counter()
        for entry in ledger["jobs"]:
            row = entry["qualification" if name == "qualification" else "row"]
            cost.update(runtime(row))
            cost["steps"] += row["ticks"]
            cost["job_wall_ms"] += entry["wall_ms"]
            if name == "qualification":
                for full in row["full"]:
                    cost.update(replay_cost(full))
            elif name != "prediction":
                cost.update(replay_cost(entry))
        cost["including_replays"] = cost["steps"] + cost["acquisition_replay"] + cost["fresh_replay"]
        checks.update(cost)
        costs[name] = cost
    for field in ("acquisition_replay", "fresh_replay", "verifier_calls"):
        total = original["counts"].get(field if field == "verifier_calls" else f"{field}_ticks", 0)
        check(checks[field] == total, field, "all-phase verification work")
    return costs


def verify(directory=layout.DIRECTORY):
    """Recompute the planned selector and return the four paired outcome summaries."""
    directory = Path(directory)
    original = layout.verify(directory)
    data, hashes = ledgers(directory, original)
    gen = {tuple(e["job"]): e for e in data["generation"]["jobs"]}
    q = {tuple(e["job"]): e["qualification"] for e in data["qualification"]["jobs"]}
    order = sorted((p for p in q if q[p]["eligible"]), key=lambda p: (-q[p]["base_ms"], p))
    keys = [(*p, r, m, h) for p in order for r in layout.ARMS for m, h in CONDITIONS]
    predictions = layout.indexed(data["prediction"], keys)
    recovery = layout.indexed(data["recovery"], ((*k, guide) for k in keys for guide in GUIDES))
    check(len(keys) == original["eligible_pairs"] * 8, "prediction", "qualification denominator")
    check(4 * MAX_LIMIT < PREDICT_CAP, "prediction", "analytic replay bound")
    # Loose uniform bound: three full references, playback, up to 38 decisions and four replay traces.
    reserve = 8 * MAX_LIMIT + math.ceil(MAX_LIMIT / 1000) * 517_000
    check(reserve < layout.CAP, "recovery", "analytic search and replay bound")
    repeats, groups = {}, {c: [] for c in CONDITIONS}
    for key, prediction in predictions.items():
        branches = {g: recovery[*key, g] for g in GUIDES}
        arms = {a: gen[*key[:2], a] for a in layout.ARMS}
        pred = prediction["row"]
        check_prediction(key, pred, branches, arms, repeats)
        groups[key[-2:]].append((pred, branches))
    summaries = {}
    for (mode, h), cases in groups.items():
        report = summarize(cases)
        report["tracks"] = {}
        for track in layout.TRACKS:
            sub = summarize([(r, b) for r, b in cases if r["track"] == track])
            check(sub["counts"]["n"] == 2 * original["eligible_by_track"][track], track, "track denominator")
            report["tracks"][track] = dict(counts=sub["counts"], score_vs=sub["score_vs"])
        summaries[f"{mode}_{h}"] = report
    return dict(
        sha256=hashes,
        eligible_by_track=original["eligible_by_track"],
        predictions=len(predictions),
        analytical_bound=reserve,
        acquisition=phase_costs(data, original),
        conditions=summaries,
    )


if __name__ == "__main__":
    try:
        result = verify()
        print(json.dumps(result, sort_keys=True, indent=2))
    except (FileNotFoundError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise SystemExit(f"Guide choice audit incomplete or failed — {exc}") from exc
