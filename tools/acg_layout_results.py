"""Descriptive calculations for the nine additional layouts, separate from the original cohort.

The public ledger audit is deliberately implemented in a separate module. These
functions take only reduced records. No game files or plotting libraries are needed.
"""

from collections import Counter
from itertools import product
from statistics import mean, median

import acg_layout_audit as audit
from acg_pair_outcomes import describe, paired
from acg_report_io import OUT, gains, read, require

TRACKS, ARMS, GUIDES = audit.TRACKS, audit.ARMS, audit.GUIDES
MODES, HORIZONS = audit.MODES, audit.HORIZONS
FOLDER = OUT / "layouts"


def load(name):
    path = FOLDER / name / "results.json"
    ledger = read(path)
    require(ledger["study"] == "layouts/" + name and ledger["completed"], "wrong layout ledger")
    rows = {tuple(e["job"]): e for e in ledger["jobs"]}
    require(
        len(rows) == len(ledger["jobs"]) and all(e["status"] == "completed" for e in rows.values()), "phase incomplete"
    )
    return rows


def complete(r):
    return int(r["terminal"] == "finish")


def histogram(values):
    return {str(k): n for k, n in sorted(Counter(values).items())}


def location(values):
    return {"n": len(values), "min": min(values), "median": median(values), "max": max(values)} if values else {"n": 0}


def measured(p, q):
    geom = q["geometry"]
    a, b = (geom["cut"][r] for r in ARMS)
    row = dict(
        track=p[0],
        replicate=p[1],
        T=q["base_ms"],
        b=q["b"],
        distance_m=geom["distance_m"],
        heading_deg=geom["heading_deg"],
        prefix_changes=geom["prefix_differing_ticks"],
        same_checkpoint=int(a["checkpoint"] == b["checkpoint"]),
        same_exposed_state=int(a["state_sha256"] == b["state_sha256"]),
        same_position=int(a["position_sha256"] == b["position_sha256"]),
    )
    row["near"] = int(row["distance_m"] <= 2 and row["heading_deg"] <= 30)
    for who in ARMS:
        row[f"{who}_matches_source"] = int(geom["cut"][who]["matches_source"])
    for h in HORIZONS:
        w = geom["windows"][str(h)]
        row[f"changes_{h}"] = w["differing_ticks"]
        for who in ARMS:
            row[f"{who}_window_source_{h}"] = int(w[who] == w["source"])
    return row


def geography(qualified):
    rows = [measured(p, q) for p, q in qualified.items()]
    outcome = dict(n=len(rows), cut_ms=histogram([r["b"] for r in rows]), cut_after_2s=sum(r["b"] > 2000 for r in rows))
    for field in ("distance_m", "heading_deg", "prefix_changes"):
        outcome[field] = location([r[field] for r in rows])
    for field in ("near", "same_checkpoint", "same_position", "same_exposed_state"):
        outcome[field] = sum(r[field] for r in rows)
    for who in ARMS:
        inputs = {(p[0], q["b"], q["geometry"]["cut"][who]["prefix_sha256"]) for p, q in qualified.items()}
        outcome[who] = dict(
            prefixes=len(inputs),
            input_sequences=len({digest for _, _, digest in inputs}),
            matches_source=sum(r[f"{who}_matches_source"] for r in rows),
        )
    for h in HORIZONS:
        outcome[str(h)] = dict(
            identical=sum(r[f"changes_{h}"] == 0 for r in rows),
            changed_ticks=location([r[f"changes_{h}"] for r in rows]),
            source_matches={a: sum(r[f"{a}_window_source_{h}"] for r in rows) for a in ARMS},
        )
    return outcome


def generation_group(keys, gen, qual):
    finished = {a: sum(complete(gen[*p, a]["row"]) for p in keys) for a in ARMS}
    counted = paired(tuple(complete(gen[*p, a]["row"]) for a in ARMS) for p in keys)
    selected = {p: qual[p] for p in keys if qual[p]["eligible"]}
    reasons = Counter(k for p in keys for k in qual[p]["exclusion_reasons"])
    combined = Counter("+".join(sorted(qual[p]["exclusion_reasons"])) for p in keys if not qual[p]["eligible"])
    return dict(
        attempted=len(keys),
        finishes=finished,
        paired=counted,
        eligible=len(selected),
        exclusions=dict(reasons),
        reason_combinations=dict(combined),
        opening=geography(selected),
        improvements={a: sum(gains(gen[*p, a]["row"]) > 0 for p in keys) for a in ARMS},
        stages={a: dict(Counter(gen[*p, a]["row"]["terminal"] for p in keys)) for a in ARMS},
        distinct_laps={
            a: len({(p[0], gen[*p, a]["row"]["finish_ms"], gen[*p, a]["row"]["input_sha256"]) for p in selected})
            for a in ARMS
        },
        identical_full_guides={
            a: sum(gen[*p, a]["row"]["source_sha256"] == gen[*p, a]["row"]["input_sha256"] for p in selected)
            for a in ARMS
        },
    )


def whole_group(selected):
    data = [(e, p, q) for p, q in selected.items() for e in q["full"]]

    def one(rows):
        source = [e["row"] for e, p, q in rows]
        near = [e["row"] for e, p, q in rows if q["geometry"]["distance_m"] <= 2 and q["geometry"]["heading_deg"] <= 30]
        prior = {
            (p[0], p[1], e["row"]["receiver"]): e["row"]["finish_ms"]
            for e, p, q in data
            if e["row"]["receiver"] == e["row"]["donor"]
        }
        return dict(
            n=len(source),
            finishes=sum(map(complete, source)),
            faster_than_source=sum(gains(r) > 0 for r in source),
            strict_violations=sum(
                bool(e["verification"] and e["verification"]["strict_violations"]) for e, p, q in rows
            ),
            by_300=sum(complete(r) and r["finish_ms"] <= r["base_ms"] + 300 for r in source),
            faster_than_receiver=sum(
                complete(r) and r["finish_ms"] < prior[r["track"], r["replicate"], r["receiver"]] for r in source
            ),
            changed=sum(r["first_difference_ms"] is not None for r in source),
            first_change_ms=location(
                [r["first_difference_ms"] for r in source if r["first_difference_ms"] is not None]
            ),
            near=len(near),
            near_finished=sum(map(complete, near)),
            ticks=sum(r["end_frame"] for r in source),
        )

    own = [x for x in data if x[0]["row"]["receiver"] == x[0]["row"]["donor"]]
    other = [x for x in data if x[0]["row"]["receiver"] != x[0]["row"]["donor"]]
    require(len(own) == len(other) == 2 * len(selected), "incorrect full replay count")
    same_suffix = sum(len({e["row"]["lock_sha256"] for e in q["full"]}) == 1 for q in selected.values())
    return dict(
        own=one(own),
        borrowed=one(other),
        equal_suffix_pairs=same_suffix,
        borrowed_by_prefix={a: one([x for x in other if x[0]["row"]["receiver"] == a]) for a in ARMS},
    )


def verification(entries):
    tests = [e["verification"] for e in entries if e["verification"] is not None]
    return dict(
        immediate_calls=sum(e["acquisition_verifier_calls"] for e in entries),
        immediate_replay=sum(e["acquisition_verification_replay_ticks"] for e in entries),
        fresh_calls=sum(t["verifier_calls"] for t in tests),
        fresh_replay=sum(t["verification_replay_ticks"] for t in tests),
        strict_violations=sum(bool(t["strict_violations"]) for t in tests),
    )


def accounting(gen, rawq, recovery):
    out = {}
    for key, source in [("generation", gen), ("qualification", rawq), ("recovery", recovery)]:
        entries = list(source.values())
        if key == "qualification":
            rows = [e["qualification"] for e in entries]
            visits = [r for q in rows for r in q["full"]]
        else:
            rows = [e["row"] for e in entries]
            visits = entries
        out[key] = dict(
            entries=len(entries),
            ticks=sum(r["ticks"] for r in rows),
            max_ticks=max(r["ticks"] for r in rows),
            cpu_us=sum(r["cpu_us"] for r in rows),
            internal_ms=sum(r["wall_ms"] for r in rows),
            job_ms=sum(e["wall_ms"] for e in entries),
            verification=verification(visits),
        )
        if key == "qualification":
            out[key]["geometry_steps"] = sum(q["cut_ticks"] for q in rows)
            out[key]["replay_steps"] = sum(e["row"]["end_frame"] for e in visits)
        elif key == "recovery":
            out[key]["references"] = sum(r["reference_ticks"] for r in rows)
            out[key]["playback"] = sum(r["handoff"]["frame"] for r in rows)
            out[key]["proposals_and_actions"] = sum(d["steps"] for r in rows for d in r["path"])
    return out


def stage(row):
    if row["handoff"]["finished_during_playback"]:
        return "playback_finish"
    if row["terminal"] == "no_candidate":
        return "first_empty" if len(row["path"]) == 1 else "later_empty"
    return row["terminal"]


def condition(rows):
    return dict(
        n=len(rows),
        finishes=sum(map(complete, rows)),
        stages=histogram(stage(r) for r in rows),
        new_actions=sum(any(d["index"] >= 0 for d in r["path"]) for r in rows),
        improved=sum(gains(r) > 0 for r in rows),
        gain_ms=sum(gains(r) for r in rows),
        ticks=sum(r["ticks"] for r in rows),
        windows_matching_guide=sum(r["lock_matches_guide"] for r in rows),
        prefix_matching_guide=sum(r["prefix_through_handoff_matches_guide"] is True for r in rows),
        no_handoff=sum(r["prefix_through_handoff_matches_guide"] is None for r in rows),
        short_guide=sum(not r["guide_window_covers_final"] for r in rows),
    )


def contrast(pairs_of_rows):
    if not pairs_of_rows:
        return {"n": 0, "difference_pp": None, "paired": None}
    n = len(pairs_of_rows)
    counts = paired((complete(a), complete(b)) for a, b in pairs_of_rows)
    aonly, bonly = counts["first_only"], counts["second_only"]
    return dict(
        n=n,
        first=aonly + counts["both"],
        second=bonly + counts["both"],
        paired=counts,
        difference_pp=100 * (aonly - bonly) / n,
        improved_first=sum(gains(a) > 0 for a, b in pairs_of_rows),
        improved_second=sum(gains(b) > 0 for a, b in pairs_of_rows),
    )


def gap(attempts, keys, guide, h):
    own = [attempts[*k, "own", h, guide] for k in keys]
    other = [attempts[*k, "exchange", h, guide] for k in keys]
    result = contrast(list(zip(own, other, strict=True)))
    result.update(own=condition(own), borrowed=condition(other))
    if not keys:
        return result
    roots = sorted({k[:2] for k in keys})
    if len(keys) == len(roots) * 2:
        quads = [tuple(complete(attempts[*p, r, m, h, guide]) for m in MODES for r in ARMS) for p in roots]
        matrix = describe(quads)
        require(matrix["same_receiver"] == result["paired"], "reciprocal matrix discrepancy")
        result["pair_rows"] = matrix
    return result


def handoff(attempts, key, mode, h):
    records = {g: attempts[*key, mode, h, g] for g in GUIDES}
    match = records["source"]["donor"]
    other = ARMS[1 - ARMS.index(match)]
    return records | dict(matching=records[match], other=records[other])


def guide_comparisons(attempts, keys, mode, h):
    cases = [handoff(attempts, k, mode, h) for k in keys]
    matches = {}
    for first, second in (
        ("matching", "other"),
        ("standard", "once"),
        ("standard", "source"),
        ("once", "source"),
        ("matching", "source"),
        ("other", "source"),
    ):
        matches[f"{first}_vs_{second}"] = contrast([(row[first], row[second]) for row in cases])
    patterns = ["".join(str(complete(j[g])) for g in GUIDES) for j in cases]
    variation = sum(v not in ("000", "111") for v in patterns)
    source = [j["source"] for j in cases]
    return dict(
        n=len(cases),
        changed=variation,
        comparisons=matches,
        all_guide_patterns=histogram(patterns),
        no_handoff=sum(not r["path"] for r in source),
        identical_guide_labels=sum(len({j[g]["guide_sha256"] for g in GUIDES}) < 3 for j in cases),
    )


def study(attempts, keys):
    gaps = {}
    for guide in GUIDES:
        a, b = [gap(attempts, keys, guide, h) for h in HORIZONS]
        delta = b["difference_pp"] - a["difference_pp"] if keys else None
        gaps[guide] = {"3000": a, "8000": b, "change_pp": delta}
    guides = {m: {str(h): guide_comparisons(attempts, keys, m, h) for h in HORIZONS} for m in MODES}
    changes = sum(g["changed"] for row in guides.values() for g in row.values())
    return dict(receivers=len(keys), gaps=gaps, guides=guides, any_guide_difference=changes)


def composition(keys, attempts, eligible):
    by_track = {t: study(attempts, [k for k in keys if k[0] == t]) for t in TRACKS}
    by_direction = {r: study(attempts, [k for k in keys if k[2] == r]) for r in ARMS}
    weighted = {}
    for g in GUIDES:
        effects = {t: v["gaps"][g]["change_pp"] for t, v in by_track.items() if v["receivers"]}
        omitted = {}
        for t in effects:
            left = [k for k in keys if k[0] != t]
            if not left:
                continue
            a, b = [gap(attempts, left, g, h)["difference_pp"] for h in HORIZONS]
            omitted[t] = b - a
        weighted[g] = dict(
            contributing_tracks=len(effects), equal_track_change_pp=mean(effects.values()), leave_out_change_pp=omitted
        )
    strata = {
        "cut_by_2s": [k for k in keys if eligible[k[:2]]["b"] <= 2000],
        "both_windows_different": [
            k
            for k in keys
            if all(eligible[k[:2]]["geometry"]["windows"][str(h)]["differing_ticks"] > 0 for h in HORIZONS)
        ],
    }
    sensitivity = {k: study(attempts, v) for k, v in strata.items()}
    different = {}
    for h in HORIZONS:
        subset = [k for k in keys if eligible[k[:2]]["geometry"]["windows"][str(h)]["differing_ticks"] > 0]
        different[str(h)] = dict(
            receivers=len(subset),
            gaps={g: gap(attempts, subset, g, h) for g in GUIDES},
            guides={m: guide_comparisons(attempts, subset, m, h) for m in MODES},
        )
    return dict(
        by_track=by_track,
        by_receiver=by_direction,
        track_sensitivity=weighted,
        restricted=sensitivity,
        different_only=different,
    )


def handoff_csv(attempts, keys):
    out = []
    for k, m, h in product(keys, MODES, HORIZONS):
        rows = handoff(attempts, k, m, h)
        r = rows["source"]
        hand = r["handoff"]
        data = dict(
            track=k[0],
            replicate=k[1],
            receiver=k[2],
            mode=m,
            h=h,
            b=r["b"],
            T=r["base_ms"],
            playback_owner=r["donor"],
            playback_end=hand["frame"],
            checkpoint=hand["checkpoint"],
            early=int(hand["early"]),
            locked_finish=int(hand["finished_during_playback"]),
            guide_changes=int(len({complete(rows[g]) for g in GUIDES}) > 1),
        )
        for g in GUIDES:
            row = rows[g]
            require(row["handoff"] == hand, "release changed across guides")
            data[g + "_terminal"] = stage(row)
            data[g + "_finish_ms"] = row["finish_ms"]
            data[g + "_steps"] = row["ticks"]
            data[g + "_window_match"] = int(row["lock_matches_guide"])
            data[g + "_complete_match"] = row["prefix_through_handoff_matches_guide"]
        out.append(data)
    return out


def closest_pair(selected):
    """The nearest pair is a descriptive example chosen after measuring all cuts."""
    key = min(selected, key=lambda p: (selected[p]["geometry"]["distance_m"], p))
    q = selected[key]
    closest = measured(key, q)
    rows = [e["row"] for e in q["full"]]
    closest["limit_ms"] = q["base_ms"] + 2000
    for r in rows:
        mode = "own" if r["donor"] == r["receiver"] else "exchange"
        tag = f"{r['receiver']}_{mode}"
        closest[tag + "_finish_ms"] = r["finish_ms"]
        if mode == "exchange":
            closest[tag + "_first_difference_ms"] = r["first_difference_ms"]
    return closest


def records():
    checked = audit.verify()
    gen, rawq, recovery = (load(name) for name in ("generation", "qualification", "recovery"))
    qual = {k: e["qualification"] for k, e in rawq.items()}
    selected = {k: q for k, q in qual.items() if q["eligible"]}
    require(0 < len(selected) == checked["eligible_pairs"], "no eligible observations or wrong cohort")
    keys = sorted(qual)
    flow = generation_group(keys, gen, qual)
    flow_by = {t: generation_group([p for p in keys if p[0] == t], gen, qual) for t in TRACKS}
    whole = whole_group(selected)
    whole_by = {t: whole_group({p: q for p, q in selected.items() if p[0] == t}) for t in TRACKS}
    directed = [(*p, a) for p in sorted(selected) for a in ARMS]
    attempts = {k: r["row"] for k, r in recovery.items()}
    main = study(attempts, directed)
    # An exact equality in the three supplied guide tapes creates a built-in control.
    # Keep it in the primary comparison and describe the smaller non-redundant subset too.
    unique = set()
    for p, v in selected.items():
        source_id = (v["base_ms"], gen[*p, "standard"]["row"]["source_sha256"])
        identifiers = {(gen[*p, a]["row"]["finish_ms"], gen[*p, a]["row"]["input_sha256"]) for a in ARMS}
        require(len(identifiers) == 2, "identical solutions with different prefixes")
        if source_id not in identifiers:
            unique.add(p)
    three = [k for k in directed if k[:2] in unique]
    repeated = [k for k in directed if k[:2] not in unique]
    composition_stats = composition(directed, attempts, selected)
    work = accounting(gen, rawq, recovery)
    require(main["receivers"] * 12 == checked["recovery_jobs"] == len(attempts), "lost attempts")
    require(
        work["generation"]["verification"]["strict_violations"] == checked["counts"]["generation_late_finishes"],
        "generation crossing mismatch",
    )
    require(
        work["qualification"]["verification"]["strict_violations"] == checked["counts"]["whole_late_finishes"],
        "whole crossing mismatch",
    )
    require(
        work["recovery"]["verification"]["strict_violations"] == checked["counts"]["recovery_late_finishes"],
        "recovery crossing mismatch",
    )
    work_r = work["recovery"]
    require(
        work_r["ticks"] == sum(work_r[k] for k in ["references", "playback", "proposals_and_actions"]),
        "incorrect recovery charge",
    )
    summary = dict(
        audit=checked,
        flow=flow,
        flow_by_track=flow_by,
        whole=whole,
        whole_by_track=whole_by,
        closest_pair=closest_pair(selected),
        all_guides_distinct=study(attempts, three),
        repeated_guide=study(attempts, repeated),
        overall=main,
        work=work,
        **composition_stats,
    )
    exclusions = []
    for p in keys:
        q = qual[p]
        exclusions.append(
            dict(
                track=p[0],
                replicate=p[1],
                T=q["base_ms"],
                cut=q["b"],
                standard_ms=gen[*p, "standard"]["row"]["finish_ms"],
                once_ms=gen[*p, "once"]["row"]["finish_ms"],
                eligible=int(q["eligible"]),
                reasons="+".join(q["exclusion_reasons"]),
            )
        )
    return summary, exclusions, [measured(p, q) for p, q in selected.items()], handoff_csv(attempts, directed)
