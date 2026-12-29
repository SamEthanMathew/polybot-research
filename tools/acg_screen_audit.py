"""Independently check the exploratory handoff screens, using public files only.

Use pairwise rank counts and the complement of each rejected set. No calls to
the acquisition, flag or report modules. The layout and guide audits separately
check the underlying recovery records. This check cannot establish chronology
outside the local files, replay the game, or verify a nearest-position lookup.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results/research"
NEW = RESULTS / "acg-followup/layouts"
OLD = RESULTS / "acg-followup/transitions"
RELEASE = "55e96c7432a82038f25a91cdc8bd1e2b5c036d66b8ce6802cb6979e758f3946e"
INTENT = "c069cf3ccb89d1ceeb620840665631355e6d17605b263141c4be86e28a2aa148"
PLAN = "a2cb47fe1a2e4cac0b796691bb8a3fa06c749e9353ad50d25e474fb358b90c7e"
RULE = "690de4c37132f5cdc294ebb69bf177d9d97893923a8682f528f50ac64855b67f"
ARMS = ("standard", "once")
GUIDES = ("source", *ARMS)
CONDITIONS = tuple(product(("own", "exchange"), (3000, 8000)))
RULES = ("lag", "score", "rank", "increment")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(items):
    result = dict(items)
    require(len(result) == len(items), "duplicate JSON key")
    return result


def read(path):
    raw = path.read_bytes()
    return json.loads(raw, object_pairs_hook=unique), hashlib.sha256(raw).hexdigest()


def same(left, right, label):
    """Distinguish exact booleans and counts even when Python considers them equal."""
    require(
        json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(right, sort_keys=True, allow_nan=False), label
    )


def decisions(measurements):
    """Compare each score to every other score in its layout, assignment and duration."""
    batches = defaultdict(dict)
    for key, point in measurements.items():
        if point is not None:
            lag, score = point
            require(type(lag) is int and -4000 <= lag <= 4000 and lag <= score < math.inf, "invalid score")
            priority = (*key[1:-3], int(key[-3] == "once"))
            batches[key[0], *key[-2:]][key] = (lag, score, priority)
    flags = {k: dict(reached=False, lag=False, score=False, rank=False, boundary_tie=False) for k in measurements}
    for group in batches.values():
        quota = sum(lag > 300 for lag, _, _ in group.values())
        for key, (lag, score, priority) in group.items():
            better = sum(s > score for _, s, _ in group.values())
            peers = [p for _, s, p in group.values() if s == score]
            ahead = better + sum(p < priority for p in peers)
            flags[key] = dict(
                reached=True,
                lag=lag > 300,
                score=score > 300,
                rank=ahead < quota,
                boundary_tie=better < quota < better + len(peers),
            )
            require((lag <= 300 and ahead >= quota) or score > 300, "rejection outside Score")
        require(sum(flags[k]["rank"] for k in group) == quota, "wrong rank count")
    return flags


def observed(r):
    """Reconstruct common case fields and the cost left at the decision."""
    new = "guide" in r
    ref = r["reference_ticks"] if new else r["base_ms"]
    playback = r["handoff"]["frame"] if new else r["prefix_ticks"]
    work = r["ticks"] - ref - playback
    path = r["path"]
    require(work == sum(p["steps"] for p in path) >= 0, "incorrect decision steps")
    require(not path or playback == r["b"] + r["h"], "wrong handoff frame")
    finish = r["finish_ms"]
    require((r["verified"] is True) == (finish is not None) == (r["terminal"] == "finish"), "unverified finish")
    reason = r["terminal"]
    if not path:
        require(reason in ("deadline", "finish"), "unknown playback outcome")
        reason = "playback_finish" if finish is not None else "playback_exit"
    elif path[-1]["index"] < 0:
        require(reason == "no_candidate", "empty last call")
        reason = "first_empty" if len(path) == 1 else "later_empty"
    return dict(
        track=r["track"],
        replicate_or_seed=r["replicate"] if new else r["seed"],
        worker=r.get("worker"),
        receiver=r["receiver"],
        mode=r["mode"],
        h=r["h"],
        reached=int(bool(path)),
        reason=reason,
        finish=int(finish is not None),
        finish_ms=finish,
        starting_ms=r["base_ms"],
        improvement_ms=max(0, r["base_ms"] - finish) if finish is not None else 0,
        actions=sum(p["index"] != -1 for p in path),
        calls=len(path),
        full_steps=r["ticks"],
        search_steps=work,
        reference_steps=ref,
        playback_steps=playback,
        extra_traces=ref - r["base_ms"],
    )


def original():
    release, digest = read(RESULTS / "acg-exchange/release.json")
    require(digest == RELEASE, "changed original releases")
    measurements, rows = {}, {}
    for r in release["rows"]:
        if r["control"] or r["h"] not in (3000, 8000):
            continue
        key = tuple(r[k] for k in ("track", "seed", "worker", "receiver", "mode", "h"))
        require(key not in rows, "duplicate original case")
        rows[key] = observed(r)
        s = r["release"]
        if s:
            cost = s["lag"] + 100 * s["distance"] + 20 * max(0, s["speed_deficit"]) + 5 * s["heading"]
            require(cost == s["value"], "original score")
        measurements[key] = None if s is None else (s["lag"], s["value"])
    pairs = {k[:3] for k in rows}
    expected = {(*p, a, *c) for p in pairs for a in ARMS for c in CONDITIONS}
    require(len(pairs) == 122 and rows.keys() == expected, "incomplete original panel")
    return rows, measurements, {p[0] for p in pairs}, {"release.json": digest}


def ledger(phase):
    doc, digest = read(NEW / phase / "results.json")
    require(doc["completed"] is True and doc["study"] == "layouts/" + phase, f"incomplete {phase}")
    jobs = {tuple(j["job"]): j for j in doc["jobs"] if j["status"] == "completed"}
    require(len(jobs) == len(doc["jobs"]), f"duplicate or incomplete {phase}")
    return doc, jobs, digest


def additional():
    intent, stamp = read(NEW / "screen-intent.json")
    choice, choice_hash = read(NEW / "choice-intent.json")
    require(stamp == INTENT and intent["plan_sha256"] == PLAN, "screen commitment")
    require(intent["choice_intent_sha256"] == choice_hash, "prior guide choice commitment")
    require(choice["generation_manifest"] == intent["generation_manifest"], "generation changed")
    q, qual, q_hash = ledger("qualification")
    require(q["parameters"]["generation_manifest"] == intent["generation_manifest"], "qualification source")
    p, predictions, p_hash = ledger("prediction")
    require(p["parameters"]["qualification_sha256"] == q_hash, "prediction parent")
    require(p["parameters"]["intent_sha256"] == choice_hash, "prediction intent")
    eligible = [k for k, entry in qual.items() if entry["qualification"]["eligible"]]
    tracks = {k[0] for k in qual}
    require(len(tracks) == 9 and set(qual) == set(product(tracks, range(8))), "layout coverage")
    expected = {(*pair, receiver, *condition) for pair in eligible for receiver in ARMS for condition in CONDITIONS}
    require(len(expected) > 0 and expected == predictions.keys(), "prediction coverage")
    measurements = {}
    for key, entry in predictions.items():
        r = entry["row"]
        require(tuple(r[k] for k in ("track", "replicate", "receiver", "mode", "h")) == key, "prediction labels")
        hand = r["handoff"]
        choice = r["choice"]
        require((choice is None) == (hand["early"] or hand["finished_during_playback"]), "playback exit")
        if choice is None:
            measurements[key] = None
            continue
        for guide in GUIDES:
            s = choice["scores"][guide]
            lag = hand["frame"] - s["matched_tick"]
            score = lag + 100 * s["distance_m"] + 20 * max(0, s["signed_deficit_mps"]) + 5 * s["heading_deg"]
            require(lag == s["lag"] and score == s["value"] and score + s["duration"] == s["estimate"], "score")
            if guide == "source":
                require(s["duration"] == r["base_ms"], "incorrect guide for screening")
                measurements[key] = lag, s["value"]
    flags, flag_hash = read(NEW / "screen-flags.json")
    recalculated = decisions(measurements)
    expected_flags = dict(
        intent_sha256=INTENT,
        plan_sha256=PLAN,
        prediction_sha256=p_hash,
        rule_sha256=RULE,
        cutoff_ms=300,
        rows=[dict(job=key, **value) for key, value in recalculated.items()],
    )
    same(expected_flags, flags, "pre-search flags, order or input hash changed")
    # Only now look at outcomes.
    recovery, outcomes, r_hash = ledger("recovery")
    params = recovery["parameters"]
    require(params["screen_sha256"] == flag_hash and params["prediction_sha256"] == p_hash, "recovery seal")
    require(set(outcomes) == {(*k, g) for k in predictions for g in GUIDES}, "guide coverage")
    rows = {}
    for key, item in predictions.items():
        pred = item["row"]
        branches = {g: outcomes[*key, g]["row"] for g in GUIDES}
        for g, arm in branches.items():
            require(arm["guide"] == g and arm["guide_sha256"] == pred["guide_sha256"][g], "guide identity")
            require(arm["handoff"] == pred["handoff"] and arm["choice"] == pred["choice"], "changed handoff")
            require(arm["reference_ticks"] == pred["reference_ticks"], "reference charge")
        r = branches["source"]
        row = observed(r)
        chosen, checkpoint, matches = "source", None, None
        if pred["choice"] is not None:
            scores = pred["choice"]["scores"]
            chosen = min(GUIDES, key=lambda g: scores[g]["estimate"])
            require(chosen == pred["choice"]["by_score"]["guide"], "changed guide choice")
            s = scores["source"]
            progress = sum(t - 2000 <= s["matched_tick"] for t in r["checkpoint_limits"])
            checkpoint = int(progress == pred["handoff"]["checkpoint"])
            require(s["checkpoint"] == progress and s["same_checkpoint"] is bool(checkpoint), "checkpoint mismatch")
            geom = qual[key[:2]]["qualification"]["geometry"]
            prefixes = {a: geom["cut"][a]["prefix_sha256"] for a in ARMS}
            prefixes["source"] = geom["source_prefix_sha256"]
            matches = 0
            for g in GUIDES:
                same_cut = pred["prefix_sha256"] == prefixes[g]
                exact = same_cut and geom["windows"][str(key[-1])][g] == pred["lock_sha256"]
                require(branches[g]["prefix_through_handoff_matches_guide"] is exact, "prefix overlap")
                matches += int(exact)
            matches = int(matches > 0)
        row.update(
            same_checkpoint=checkpoint,
            exact_prefix=matches,
            standard_finish=int(branches["standard"]["verified"] is True),
            once_finish=int(branches["once"]["verified"] is True),
            choice_finish=int(branches[chosen]["verified"] is True),
        )
        rows[key] = row
    return rows, measurements, tracks, dict(prediction=p_hash, recovery=r_hash, screen_flags=flag_hash)


def counts(rows):
    stages = Counter()
    work = Counter()
    for r in rows:
        stages[r["reason"]] += 1
        work[r["reason"]] += r["search_steps"]
    result = dict(n=len(rows), stops=stages, cost_by_stop=work)
    for total, field in (
        ("finishes", "finish"),
        ("gain_ms", "improvement_ms"),
        ("calls", "calls"),
        ("total", "full_steps"),
        ("decision_steps", "search_steps"),
        ("two_references", "extra_traces"),
        ("window_edge", "at_window_edge"),
        ("lag_equal", "lag_equal"),
        ("score_equal", "score_equal"),
        ("rank_boundary_tie", "rank_tie"),
    ):
        result[total] = sum(r[field] for r in rows)
    result.update(
        slower_than_start=sum(r["finish_ms"] > r["starting_ms"] for r in rows if r["finish"]),
        gains=sum(r["improvement_ms"] > 0 for r in rows),
        with_action=sum(r["actions"] > 0 for r in rows),
    )
    if rows and "choice_finish" in rows[0]:
        failures = [r for r in rows if not r["finish"]]
        matches = [r for r in rows if r["same_checkpoint"] == 1]
        result.update(
            standard_finish=sum(r["standard_finish"] for r in rows),
            once_finish=sum(r["once_finish"] for r in rows),
            choice_finish=sum(r["choice_finish"] for r in rows),
            any_generated_with_source_failure=sum(bool(r["standard_finish"] + r["once_finish"]) for r in failures),
            selected_with_source_failure=sum(r["choice_finish"] for r in failures),
            checkpoint_mismatch=sum(r["same_checkpoint"] == 0 for r in rows),
            matches_verified_prefix=sum(r["exact_prefix"] == 1 for r in rows),
            same_cp_count=len(matches),
            same_cp_finished=sum(r["finish"] for r in matches),
        )
    return result


def percent(x, y):
    return 100 * x / y if y else None


def group(rows, label, reported):
    assigned = counts(rows)
    reached = sum(r["reached"] for r in rows)
    same(assigned, reported["assigned"], (label, "assigned"))
    require(reached == reported["reached"], (label, "reached"))
    for rule in RULES:
        skip = [r for r in rows if r["deny_" + rule]]
        keep = [r for r in rows if not r["deny_" + rule]]
        preserved = counts(keep)
        after = preserved["total"] + sum(r["reference_steps"] + r["playback_steps"] for r in skip)
        saved = assigned["total"] - after
        expected = dict(
            skipped=counts(skip),
            finishes=preserved["finishes"],
            gains=preserved["gains"],
            retained_gain_ms=preserved["gain_ms"],
            steps=after,
            saved_pct=percent(saved, assigned["total"]),
            saved_lean_pct=percent(saved, assigned["total"] - assigned["two_references"]),
            denied_pct=percent(len(skip), reached),
            loss_pct=percent(assigned["finishes"] - preserved["finishes"], assigned["finishes"]),
        )
        same(expected, reported[rule], (label, rule))
    joint = defaultdict(list)
    for r in rows:
        code = 2 * r["deny_lag"] + r["deny_rank"]
        joint[("neither", "rank_only", "lag_only", "both")[code]].append(r)
    for kind in ("both", "lag_only", "rank_only", "neither"):
        same(counts(joint[kind]), reported["lag_rank_joint"][kind], (label, kind))


def verify_panel(new=False):
    rows, measurements, tracks, hashes = additional() if new else original()
    folder = NEW if new else OLD
    report, _ = read(folder / "screen.json")
    require(hashes.items() <= report["sources"].items(), "summary input hashes")
    for k, flags in decisions(measurements).items():
        r = rows[k]
        require(r["reached"] == flags["reached"], (k, "unexpected pre-handoff stop"))
        lag, score = measurements[k] or (None, None)
        r.update(
            lag_ms=lag,
            score_ms=score,
            at_window_edge=int(lag in (-4000, 4000)),
            lag_equal=int(lag == 300),
            score_equal=int(score == 300),
            rank_tie=int(flags["boundary_tie"]),
            deny_score=int(flags["score"]),
            deny_lag=int(flags["lag"]),
            deny_rank=int(flags["rank"]),
            deny_increment=int(flags["score"] and not flags["lag"]),
        )
    with (folder / "screen.csv").open(encoding="utf-8", newline="") as stream:
        exported = csv.DictReader(stream)
        require(len(exported.fieldnames) == len(set(exported.fieldnames)), "duplicate CSV fields")
        for key, saved in zip(sorted(rows), exported, strict=True):
            expected = {k: "" if v is None else str(v) for k, v in rows[key].items()}
            same(expected, saved, (key, "CSV values"))
    records = list(rows.values())
    group(records, "all", report["all_cases"])
    require(set(report["conditions"]) == {f"{m}_{h}" for m, h in CONDITIONS}, "condition coverage")
    for m, h in CONDITIONS:
        label = f"{m}_{h}"
        selected = [r for r in records if r["mode"] == m and r["h"] == h]
        stats = report["conditions"][label]
        group(selected, label, stats["total"])
        for name, field, expected in (("tracks", "track", tracks), ("directions", "receiver", set(ARMS))):
            require(set(stats[name]) == expected, (label, "missing strata"))
            for item in expected:
                group([r for r in selected if r[field] == item], (label, item), stats[name][item])
    focus = report["conditions"]["exchange_8000"]["total"]
    return dict(
        assignments=len(records),
        borrowed_8s_reached=focus["reached"],
        borrowed_8s_finishes=focus["assigned"]["finishes"],
        rejected={
            rule: {k: focus[rule]["skipped"][k] for k in ("n", "finishes", "gain_ms", "decision_steps")}
            for rule in RULES
        },
    )


def verify():
    return {"original": verify_panel(False), "additional": verify_panel(True)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", action="store_true", help="check just the original retrospective results")
    try:
        print(json.dumps(verify_panel() if parser.parse_args().original else verify(), indent=2))
    except (ValueError, FileNotFoundError, KeyError, TypeError, IndexError) as exc:
        raise SystemExit(f"Screen audit failed or incomplete — {exc}") from exc
