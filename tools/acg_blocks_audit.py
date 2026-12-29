"""Audit the nine-layout mixed-block comparison using reduced files only.

No simulator imports or private inputs are needed. Reconstruct eligibility,
alignment, timing, success checks, paired contrasts and all reported charges.
Input hashes link observations. They do not reveal the original input bytes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from bisect import bisect_right
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
from statistics import mean, median

if __package__:
    from . import acg_layout_audit as audit
else:
    import acg_layout_audit as audit

check = audit.check
LAYOUTS = audit.DIRECTORY
PLANS = Path(__file__).resolve().parents[1] / "docs/research/acg-followup/layouts"
PLAN = "c7ebbf31a607d59aef588048c83ac27028c66aaa47d4a3f8e94061ab9c0fe382"
SEAL = "c6a7110879ef639f162ac004408f4dbce86c283265ce9ca4731f5018836700ff"
BLOCKS = "4b7e038b280a99e2b3bcb5705d9ad0bd7a2f657515fd7459aa0c88648162e84b"
PROBES = "fa0ae3f44f7034b7990a8c9b9d56767224409d2fe90e9791b834ffc1711fdd93"
PROBES_SEAL = "f390c190c1f25427a6f6cbd6a1d6ec8c039007ffbac82fc140adc95002374d89"
INCUMBENT = "f4b282d4d0ebfbd94e7f40076458711349334c3ebfc8b40d84365a2760792afd"
MIXED = ("OB", "BO")
ALL = ("OO", "OB", "BO", "BB")
STAGES = ("deadline", "first_empty", "later_empty", "limit", "playback_finish", "finish")
ARMS = audit.ARMS
GUIDES = audit.GUIDES


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=audit.public_object)


def alternate(arm):
    return ARMS[1 - ARMS.index(arm)]


def complete(row):
    return int(row["finish_ms"] is not None)


def stage(row):
    if row["handoff"]["finished_during_playback"]:
        return "playback_finish"
    if row["terminal"] == "no_candidate":
        return "first_empty" if len(row["path"]) == 1 else "later_empty"
    return row["terminal"]


def load(directory, phase):
    path = directory / phase / "results.json"
    data = read(path)
    check(data["study"] == "layouts/" + phase and data["completed"] is True, phase, "wrong or incomplete phase")
    return data, digest(path)


def upstream(directory):
    generation, gd = audit.read_ledger(directory, "generation")
    qualification, qd = audit.read_ledger(directory, "qualification")
    prediction, pd = load(directory, "prediction")
    qp, pp = qualification["parameters"], prediction["parameters"]
    check(qp["generation_sha256"] == gd == pp["generation_sha256"], "prior", "generation link")
    check(qp["generation_manifest"] == generation["manifest_sha256"], "prior", "generation seal")
    check(pp["qualification_sha256"] == qd, "prior", "qualification link")
    check(pd == PROBES and prediction["manifest_sha256"] == PROBES_SEAL, "prior", "wrong handoff observations")
    streams = audit.streams(generation["parameters"])
    gen = audit.indexed(generation, ((*p, a) for p in audit.PAIRS for a in ARMS))
    qual = audit.indexed(qualification, audit.PAIRS)
    selected, known, work = {}, {}, Counter()
    for pair in audit.PAIRS:
        arms = {r: gen[*pair, r] for r in ARMS}
        b = audit.check_generation(pair, arms, streams[pair]["generation"], known, work)
        q = qual[pair]["qualification"]
        full = audit.check_qualification(pair, arms, q, b, known, work)
        if full:
            selected[pair] = q, arms, full, streams[pair]["recovery"]
    n = Counter(k[0] for k in selected)
    check([n[t] for t in audit.TRACKS] == [8, 7, 6, 3, 8, 7, 1, 8, 6], "prior", "cohort differs")
    cuts = Counter(q["b"] for q, *_ in selected.values())
    check(cuts == {1000: 26, 2000: 24, 3000: 3, 4000: 1}, "prior", "cuts differ")
    pairs = sorted(selected, key=lambda p: (-selected[p][0]["base_ms"], p))
    probe_keys = ((*p, r, m, h) for p, r, m, h in product(pairs, ARMS, audit.MODES, audit.HORIZONS))
    probes = audit.indexed(prediction, probe_keys)
    return dict(generation=gd, qualification=qd, prediction=pd), pairs, selected, known, probes


def verify_inputs(directory, *, mixed_only):
    check(digest(PLANS / "blocks-plan.md") == PLAN, "plan", "protocol changed")
    check(digest(PLANS / "incumbent-plan.md") == INCUMBENT, "plan", "incumbent rule changed")
    check(digest(PLANS / "protocol.md") == audit.PLAN, "plan", "cohort protocol changed")
    hashes, pairs, selected, known, probes = upstream(directory)
    # Require an entire mixed panel before reading outcomes of either pure arm.
    blocks, blocks_digest = load(directory, "blocks")
    jobs = audit.indexed(blocks, ((*p, r, o) for p, r, o in product(pairs, ARMS, MIXED)))
    check(len(jobs) == 216 and blocks["manifest_sha256"] == SEAL, "blocks", "dispatch or manifest")
    expected = dict(
        max_workers=4,
        plan_sha256=PLAN,
        layout_plan_sha256=audit.PLAN,
        incumbent_plan_sha256=INCUMBENT,
        generation_sha256=hashes["generation"],
        qualification_sha256=hashes["qualification"],
        prediction_sha256=PROBES,
        prediction_manifest=PROBES_SEAL,
        cap=audit.CAP,
        guides=list(GUIDES),
        guide="source",
        h=8000,
        block_ms=4000,
        orders=list(MIXED),
        reserve_with_checks=1_635_994_312,
    )
    check(blocks["parameters"] == expected, "blocks", "changed parameters or upstream link")
    check(blocks_digest == BLOCKS, "blocks", "completed mixed ledger changed")
    if mixed_only:
        return dict(**hashes, blocks=blocks_digest), pairs, selected, known, probes, jobs, None
    old, rd = audit.read_ledger(directory, "recovery")
    prior = old["parameters"]
    check(all(prior[k + "_sha256"] == v for k, v in hashes.items()), "recovery", "upstream links differ")
    check(prior["prediction_manifest"] == PROBES_SEAL and prior["cap"] == audit.CAP, "recovery", "seal or cap")
    keys = ((*p, *c) for p in pairs for c in product(ARMS, audit.MODES, audit.HORIZONS, GUIDES))
    controls = audit.indexed(old, keys)
    hashes.update(blocks=blocks_digest, recovery=rd)
    return hashes, pairs, selected, known, probes, jobs, controls


def check_geometry(key, row, q, full, shared):
    receiver, order = key[2:]
    b, frame = q["b"], row["handoff"]["frame"]
    geom = q["geometry"]
    cuts = geom["cut"]
    check(row["prefix_sha256"] == cuts[receiver]["prefix_sha256"], key, "wrong receiving prefix")
    partner = alternate(receiver)
    donors = [receiver, partner] if order == "OB" else [partner, receiver]
    check(row["donor"] == partner and row["block_donors"] == donors, key, "donor order")
    windows = geom["windows"]["8000"]
    halves = row["source_blocks_sha256"]
    check(set(halves) == set(GUIDES), key, "missing block digests")
    check(row["windows_sha256"] == {g: windows[g] for g in GUIDES}, key, "original window digests")
    for g in GUIDES:
        check(len(halves[g]) == 2 and all(map(audit.is_hash, halves[g])), key, "malformed block digest")
        check(shared.setdefault(windows[g], halves[g]) == halves[g], key, "full window split inconsistently")
    selected = [halves[donors[0]][0], halves[donors[1]][1]]
    signature = row["lock_sha256"]
    check(row["block_sha256"] == selected and audit.is_hash(signature), key, "selected blocks")
    check(shared.setdefault(signature, selected) == selected, key, "mix digest collision")
    for g in GUIDES:
        check((halves[g] == selected) == (windows[g] == signature), key, "mix equality")
    check(row["lock_matches_guide"] is (signature == windows["source"]), key, "source window match")
    prefix = cuts[receiver]["matches_source"] and row["lock_matches_guide"]
    check(row["prefix_through_handoff_matches_guide"] is (prefix if row["path"] else None), key, "source match")
    diff = row["between_tape_changes"]
    check(len(diff) == 2 and sum(diff) == windows["differing_ticks"], key, "changed total")
    earlier = geom["windows"]["3000"]["differing_ticks"]
    check(earlier <= diff[0] <= earlier + 1000, key, "four-second count vs three-second count")
    for i, n in enumerate(diff):
        check(type(n) is int and 0 <= n <= 4000, key, "block change count")
        check((n == 0) == (halves["standard"][i] == halves["once"][i]), key, "block equality")
    first_changed = full[receiver, partner]["first_difference_ms"]
    if first_changed is not None and first_changed < 8000:
        check((diff[0] > 0) == (first_changed < 4000), key, "whole replay disagrees with first block")
    elapsed = frame - b
    played = [min(4000, elapsed), max(0, elapsed - 4000)]
    check(0 <= elapsed <= 8000 and row["played_block_ticks"] == played, key, "exposure")
    borrowed = int(order == "OB")
    check(
        row["planned_borrowed_ticks"] == 4000 and row["planned_changed_ticks"] == diff[borrowed], key, "planned ticks"
    )
    n = played[borrowed]
    actual = row["actual_changed_ticks"]
    check(row["actual_borrowed_ticks"] == n and type(actual) is int, key, "borrowed ticks")
    # For a truncated block, public counts bound how many assigned differences remain unplayed.
    check(0 <= actual <= n and 0 <= diff[borrowed] - actual <= 4000 - n, key, "actual vs remaining changes")
    if order == "BO" and first_changed is not None:
        check((actual > 0) == (first_changed < n), key, "earliest borrowed change")
    pure = row["pure_history_sha256"]
    check(set(pure) == set(ARMS) and all(map(audit.is_hash, pure.values())), key, "pure history digests")
    applied = row["handoff"]["input_sha256"]
    check((actual == 0) == (applied == pure[receiver]), key, "own prefix equivalence")
    if elapsed <= 4000:
        check(applied == pure[donors[0]], key, "stop within first block")
    if elapsed == 8000:
        for donor in ARMS:
            check((applied == pure[donor]) == (signature == windows[donor]), key, "full exposure equivalence")


def check_presearch(key, row, arms, base):
    hand = row["handoff"]
    if not row["path"]:
        check(row["choice"] is None, key, "score after playback exit")
        return
    choice = row["choice"]
    check(set(choice["scores"]) == set(GUIDES), key, "guidance measurements")
    for guide in GUIDES:
        s = choice["scores"][guide]
        ms = base if guide == "source" else arms[guide]["row"]["finish_ms"]
        if guide == "source":
            crossings = arms["standard"]["verification"]["reference_crossings"]
        else:
            crossings = arms[guide]["verification"]["candidate_crossings"]
        t = s["matched_tick"]
        check(s["duration"] == ms and 1 <= t <= ms, key, "reference time")
        check(hand["frame"] - t == s["lag"] and abs(s["lag"]) <= 4000, key, "alignment offset")
        check(bisect_right(crossings, t) == s["checkpoint"], key, "checkpoint at alignment")
        check(s["same_checkpoint"] is (s["checkpoint"] == hand["checkpoint"]), key, "checkpoint flag")
        check(s["distance_m"] >= 0 and 0 <= s["heading_deg"] <= 180, key, "geometry range")
        check(all(math.isfinite(x) for x in s.values()), key, "non-finite score")
        loss = s["lag"] + 100 * s["distance_m"] + 20 * max(0, s["signed_deficit_mps"]) + 5 * s["heading_deg"]
        check(s["value"] == loss and s["estimate"] == ms + loss, key, "handoff score")
    for criterion, field in (("by_score", "estimate"), ("by_time", "duration")):
        values = [choice["scores"][g][field] for g in GUIDES]
        winner = GUIDES[values.index(min(values))]
        check(choice[criterion] == {"guide": winner, "ties": values.count(min(values))}, key, "diagnostic ranking")


def check_attempt(key, entry, selected, counts, known, shared, work):
    q, arms, full, stream = selected
    row, hand = entry["row"], entry["row"]["handoff"]
    b, base = q["b"], q["base_ms"]
    stop, limit = b + 8000, base + 300
    labels = tuple(row[label] for label in ("track", "replicate", "receiver", "order"))
    check(key == labels and row["mode"] == "mixed" and row["h"] == 8000, key, "wrong labels")
    check(row["base_ms"] == base == row["guide_ms"] and row["b"] == b, key, "source time or cut")
    check(row["limit_ms"] == limit and row["guide_window_covers_final"] is True, key, "guide horizon")
    check(row["guide"] == "source" and row["guide_sha256"] == known["source", key[0]][1], key, "guide identity")
    check(row["stream"] == stream and 0 < row["cpu_us"] and row["wall_ms"] >= 0, key, "stream or timing")
    traces = base + sum(arms[a]["row"]["finish_ms"] for a in ARMS)
    check(row["reference_ticks"] == traces, key, "three traces")
    deadlines = [t + 2000 for t in known[key[0]]]
    check(deadlines == row["checkpoint_limits"], key, "deadline schedule")
    checkpoint, frame = hand["checkpoint"], hand["frame"]
    lower = q["geometry"]["cut"][key[2]]["checkpoint"]
    check(lower <= checkpoint <= len(deadlines), key, "progress")
    check(-180 <= hand["heading_deg"] <= 180, key, "heading")
    check(all(audit.is_hash(hand[f + "_sha256"]) for f in ("input", "position", "state")), key, "handoff digest")
    locked = hand["finished_during_playback"]
    early = not locked and checkpoint < len(deadlines) and frame > deadlines[checkpoint]
    check(locked is (not row["path"] and row["terminal"] == "finish"), key, "playback finish")
    check(hand["early"] is early and early is (row["terminal"] == "deadline"), key, "playback cutoff")
    check(bool(row["path"]) == (not locked and not early), key, "search at wrong time")
    if early:
        check(frame == deadlines[checkpoint] + 1, key, "missed first forbidden tick")
    elif locked:
        check(hand["input_sha256"] == row["input_sha256"], key, "playback finish digest")
    else:
        check(frame == stop, key, "wrong handoff tick")
    check_geometry(key, row, q, full, shared)
    check_presearch(key, row, arms, base)
    audit.check_success(entry, limit, known, work, "blocks")
    audit.check_search(row, key, counts, work)
    check(stage(row) in STAGES, key, "terminal class")
    if complete(row):
        finished = entry["verification"]["candidate_crossings"]
        prior = arms[key[2]]["verification"]["candidate_crossings"]
        check([t for t in finished if t <= b] == [t for t in prior if t <= b], key, "crossings before cut changed")
        check(checkpoint == bisect_right(finished, frame), key, "actual checkpoint at handoff")
    bound = 7 * limit + stop + math.ceil((limit - stop) / 1000) * 517_000
    checks = base + 3 * row["finish_ms"] if complete(row) else 0
    check(row["ticks"] + checks <= bound <= audit.CAP, key, "budget")
    return bound


def compare_history(key, row, pure, checks):
    """Check identical assigned or applied histories and synchronized draws."""
    for field in (
        "b",
        "base_ms",
        "guide",
        "guide_ms",
        "guide_sha256",
        "h",
        "stream",
        "reference_ticks",
        "checkpoint_limits",
        "cap",
        "draws",
        "prefix_sha256",
        "limit_ms",
    ):
        check(row[field] == pure[field], key, "changed shared " + field)
    for a, b in zip(row["path"], pure["path"], strict=False):
        check((a["a"], a["draws"]) == (b["a"], b["draws"]), key, "unaligned draws")
        checks["common_decision_comparisons"] += 1
    assigned = row["lock_sha256"] == pure["lock_sha256"]
    executed = row["handoff"]["input_sha256"] == pure["handoff"]["input_sha256"]
    donor = pure["donor"]
    predicted = row["pure_history_sha256"][donor]
    if row["handoff"]["frame"] == pure["handoff"]["frame"]:
        check(pure["handoff"]["input_sha256"] == predicted, key, "pure applied prefix")
    check(executed == (row["handoff"]["input_sha256"] == predicted), key, "same-history status")
    check(not assigned or executed, key, "same assigned tape with different stop")
    if executed:
        check(assigned or not row["path"], key, "different full inputs at release")
        for field in (
            "handoff",
            "choice",
            "path",
            "ticks",
            "end_frame",
            "finish_ms",
            "input_sha256",
            "terminal",
            "verified",
        ):
            check(row[field] == pure[field], key, "equal history changed " + field)
    checks["mixed_vs_pure_comparisons"] += 1
    checks["identical_planned_window"] += int(assigned)
    checks["identical_executed_history"] += int(executed)
    checks["identical_stop_only"] += int(executed and not assigned)


def check_panel(directory, *, mixed_only=False):
    hashes, pairs, selected, known, probes, mixed, recovery = verify_inputs(directory, mixed_only=mixed_only)
    work, pure_work, checks = Counter(), Counter(), Counter()
    rows, digests, bounds = {}, {}, []
    for pair in pairs:
        q, arms, full, stream = selected[pair]
        counts = audit.pulse_counts(stream, math.ceil((q["base_ms"] + 300) / 1000))
        check(counts[-1] < 100000, pair, "draw interval")
        group, synchronized = {}, {}
        for receiver in ARMS:
            prefix = *pair, receiver
            pure_modes = () if mixed_only else (("OO", "own"), ("BB", "exchange"))
            for c, mode in pure_modes:
                key = *prefix, mode, 8000, "source"
                entry = recovery[key]
                audit.check_recovery(key, entry, arms, q, full, stream, counts, known, pure_work)
                row = rows[*prefix, c] = entry["row"]
                observed = probes[key[:-1]]["row"]
                for field in ("prefix_sha256", "lock_sha256", "handoff", "choice"):
                    check(row[field] == observed[field], key, "control differs from premeasure " + field)
                checks["pure_arms_verified"] += 1
            for order in MIXED:
                key = *prefix, order
                entry = mixed[key]
                bounds.append(check_attempt(key, entry, selected[pair], counts, known, digests, work))
                row = rows[key] = entry["row"]
                for field in ("source_blocks_sha256", "between_tape_changes", "draws"):
                    check(group.setdefault(field, row[field]) == row[field], key, "different pair-level " + field)
                for d in row["path"]:
                    check(synchronized.setdefault(d["a"], d["draws"]) == d["draws"], key, "pair draw mismatch")
                for c, _ in pure_modes:
                    compare_history(key, row, rows[*prefix, c], checks)
            ob, bo = (rows[*prefix, o] for o in MIXED)
            check(ob["prefix_sha256"] == bo["prefix_sha256"], prefix, "prefix pairing")
            same = ob["lock_sha256"] == bo["lock_sha256"]
            check(same == (sum(ob["between_tape_changes"]) == 0), prefix, "identical mixed windows")
            if ob["handoff"]["input_sha256"] == bo["handoff"]["input_sha256"]:
                for k in ("handoff", "choice", "path", "ticks", "end_frame", "terminal", "finish_ms", "input_sha256"):
                    check(ob[k] == bo[k], prefix, "identical mixed input divergence")
            checks["identical_mixed_windows"] += int(same)
        for receiver in ARMS:
            ob, bo = rows[*pair, receiver, "OB"], rows[*pair, alternate(receiver), "BO"]
            check(ob["prefix_sha256"] != bo["prefix_sha256"], pair, "same receiver in crossed matching")
            for field in ("lock_sha256", "block_sha256", "block_donors"):
                check(ob[field] == bo[field], pair, "scheduled mixed tape differs")
            checks["same_mixture_pairings"] += 1
            checks["same_mixture_played_all_8s"] += int(min(r["handoff"]["frame"] for r in (ob, bo)) == q["b"] + 8000)
    check(max(bounds) == 13_714_855 and sum(bounds) == 1_635_994_312, "blocks", "planned reserves")
    n = 0 if mixed_only else 216
    check(checks["pure_arms_verified"] == n and checks["mixed_vs_pure_comparisons"] == 2 * n, "blocks", "cohorts")
    check(checks["same_mixture_pairings"] == 108 and len(rows) == 216 + n, "blocks", "receiver pairings")
    details = dict(
        sha256=hashes,
        manifest_sha256=SEAL,
        plan_sha256=PLAN,
        maximum_job_reserve=max(bounds),
        summed_job_reserve=sum(bounds),
        control_checks=dict(checks),
    )
    return rows, selected, work, details


def paired(rows, receivers, *, same_mix=False):
    """Contrast with the same prefix or the opposite prefix and same scheduled tape."""
    cells = Counter()
    for t, rep, r in receivers:
        a = rows[t, rep, r, "OB"]
        b = rows[t, rep, alternate(r) if same_mix else r, "BO"]
        field = "lock_sha256" if same_mix else "prefix_sha256"
        check(a[field] == b[field], (t, rep, r), "mismatched " + field)
        cells[complete(a), complete(b)] += 1
    n = sum(cells.values())
    ob, bo = cells[1, 1] + cells[1, 0], cells[1, 1] + cells[0, 1]
    return dict(
        n=n,
        OB=ob,
        BO=bo,
        both=cells[1, 1],
        OB_only=cells[1, 0],
        BO_only=cells[0, 1],
        neither=cells[0, 0],
        difference_pp=100 * (ob - bo) / n if n else None,
    )


def distribution(values):
    values = list(values)
    return dict(
        total=sum(values),
        minimum=min(values),
        median=median(values),
        maximum=max(values),
        zero=values.count(0),
        full=values.count(4000),
    )


def measure(rows, selected, receivers, order):
    attempts = [rows[*k, order] for k in receivers]
    stages = Counter(map(stage, attempts))
    finishes = sum(map(complete, attempts))
    trace = sum(r["reference_ticks"] for r in attempts)
    played = sum(r["handoff"]["frame"] for r in attempts)
    committed = sum(r["end_frame"] - r["handoff"]["frame"] for r in attempts)
    steps = sum(r["ticks"] for r in attempts)
    verified = sum(r["base_ms"] + 3 * r["finish_ms"] for r in attempts if complete(r))
    work = dict(
        traces=trace,
        played=played,
        candidates=steps - trace - played - committed,
        commitments=committed,
        search=steps,
        direct_checks=verified,
        charged=steps + verified,
    )
    gains = defaultdict(list)
    same_prefix = 0
    for key, row in zip(receivers, attempts, strict=True):
        r = key[-1]
        q, arms, _, _ = selected[key[:2]]
        t, own, partner = q["base_ms"], arms[r]["row"]["finish_ms"], arms[alternate(r)]["row"]["finish_ms"]
        compatible = q["geometry"]["cut"][r]["matches_source"]
        incumbent = min(t, own) if compatible else own
        same_prefix += int(compatible)
        for name, ref in (
            ("source", t),
            ("own", own),
            ("incumbent", incumbent),
            ("best_restart", min(t, own, partner)),
        ):
            gains[name].append(max(0, ref - (row["finish_ms"] or ref)))
    saved = {
        name: dict(improved=sum(v > 0 for v in group), sum_ms=sum(group), peak_ms=max(group))
        for name, group in gains.items()
    }
    result = dict(
        n=len(attempts),
        finishes=finishes,
        stages={s: stages[s] for s in STAGES},
        work=work,
        gains=saved,
        source_prefix_compatible=same_prefix,
        decisions=sum(len(r["path"]) for r in attempts),
    )
    if order in MIXED:
        result["exposure"] = {
            f: distribution(r[f + "_ticks"] for r in attempts)
            for f in ("actual_borrowed", "actual_changed", "planned_borrowed", "planned_changed")
        }
        result["short_of_4s_borrowed"] = sum(r["actual_borrowed_ticks"] < 4000 for r in attempts)
        result["before_handoff"] = sum(r["handoff"]["frame"] < r["b"] + 8000 for r in attempts)
        result["complete_source_windows"] = sum(r["lock_matches_guide"] for r in attempts)
    return result


def summarize(rows, selected, work, details, *, mixed_only=False):
    orders = MIXED if mixed_only else ALL
    pairs = sorted(selected)
    receivers = [(*p, r) for p, r in product(pairs, ARMS)]
    standard_groups, by_direction = defaultdict(list), {}
    hist, patterns = Counter(), Counter()
    for p in pairs:
        k = *p, "standard"
        a = rows[*k, "OB"]
        standard_groups[p[0], a["b"], a["prefix_sha256"]].extend([(*p, r) for r in ARMS])
        score = sum(complete(rows[*p, r, "OB"]) - complete(rows[*p, r, "BO"]) for r in ARMS)
        hist[score] += 1
    for r in ARMS:
        group = [k for k in receivers if k[2] == r]
        unique = {(k[0], rows[*k, "OB"]["b"], rows[*k, "OB"]["prefix_sha256"]) for k in group}
        by_direction[r] = dict(
            distinct_prefixes=len(unique),
            same_prefix=paired(rows, group),
            same_mix_by_OB_receiver=paired(rows, group, same_mix=True),
        )
    check(len(standard_groups) == 19 and by_direction["once"]["distinct_prefixes"] == 54, "prefixes", "counts")
    group_stats = [(k[0], paired(rows, v)) for k, v in sorted(standard_groups.items())]
    weighted = mean(v["difference_pp"] for _, v in group_stats)
    categories = {"more_early": [], "equal": [], "more_late": []}
    both_changed, both_played, short_cuts = [], [], []
    same_prefix_eight, same_mix_eight = [], []
    for k in receivers:
        ob, bo = (rows[*k, o] for o in MIXED)
        early, late = ob["between_tape_changes"]
        categories["more_early" if early > late else "more_late" if early < late else "equal"].append(k)
        if early and late:
            both_changed.append(k)
        if ob["actual_borrowed_ticks"] == bo["actual_borrowed_ticks"] == 4000:
            both_played.append(k)
        cross_bo = rows[*k[:2], alternate(k[2]), "BO"]
        if min(r["handoff"]["frame"] for r in (ob, bo)) == ob["b"] + 8000:
            same_prefix_eight.append(k)
        if min(r["handoff"]["frame"] for r in (ob, cross_bo)) == ob["b"] + 8000:
            same_mix_eight.append(k)
        if ob["b"] <= 2000:
            short_cuts.append(k)
        patterns["".join(str(complete(rows[*k, o])) for o in orders)] += 1
    by_track, omitted = {}, {}
    for name in audit.TRACKS:
        group = [k for k in receivers if k[0] == name]
        by_track[name] = dict(
            same_prefix=paired(rows, group),
            same_mix=paired(rows, group, same_mix=True),
            finish_counts={o: sum(complete(rows[*k, o]) for k in group) for o in orders},
            distinct_standard_prefixes=sum(t == name for t, _ in group_stats),
        )
        omitted[name] = paired(rows, [k for k in receivers if k[0] != name])["difference_pp"]
    overall = paired(rows, receivers)
    crossed = paired(rows, receivers, same_mix=True)
    check(
        all(overall[k] == crossed[k] for k in ("n", "OB", "BO", "difference_pp")), "pairing", "changed marginal counts"
    )
    check(sum(s * n for s, n in hist.items()) == overall["OB"] - overall["BO"], "pairing", "pair sum")
    check(sum(patterns.values()) == 108 and len(short_cuts) == 100, "panel", "conditional cohort")
    sensitivity = dict(
        b_at_most_2s=paired(rows, short_cuts),
        both_blocks_changed=paired(rows, both_changed),
        both_borrowed_4s_realized=paired(rows, both_played),
        post_hoc_both_play_all_8s=dict(
            same_prefix=paired(rows, same_prefix_eight),
            same_scheduled_mixture=paired(rows, same_mix_eight, same_mix=True),
        ),
        changed_counts={k: paired(rows, v) for k, v in categories.items()},
        equal_layout_pp=mean(v["same_prefix"]["difference_pp"] for v in by_track.values()),
        leave_one_layout_out_pp=omitted,
        leave_one_layout_out_range_pp=[min(omitted.values()), max(omitted.values())],
        distinct_standard_prefixes=len(standard_groups),
        equal_standard_prefix_pp=weighted,
        standard_prefix_group_sizes=sorted(len(v) // 2 for v in standard_groups.values()),
    )
    order_stats = {o: measure(rows, selected, receivers, o) for o in orders}
    metrics = {f: sum(order_stats[o]["work"][f] for o in MIXED) for f in order_stats["OB"]["work"]}
    for k, independent in (
        ("traces", "reference_ticks"),
        ("played", "playback_ticks"),
        ("commitments", "commitment_ticks"),
        ("candidates", "rollout_ticks"),
        ("search", "recovery_ticks"),
    ):
        check(metrics[k] == work[independent], "work", "reconstruction disagrees on " + k)
    check(metrics["direct_checks"] == work["acquisition_replay_ticks"] + work["fresh_replay_ticks"], "work", "direct")
    check(work["blocks_finishes"] == overall["OB"] + overall["BO"], "work", "verification count")
    check(work["verifier_calls"] == 2 * work["blocks_finishes"], "work", "verifier calls")
    check(metrics["charged"] <= details["summed_job_reserve"], "work", "total charge")
    costs = dict(
        **metrics,
        fresh_replays=work["fresh_replay_ticks"],
        immediate_replays=work["acquisition_replay_ticks"],
        verifier_calls=work["verifier_calls"],
        strict_violations_in_finished_jobs=work["blocks_late_finishes"],
    )
    return dict(
        **details,
        mixed_jobs=216,
        eligible_pairs=len(selected),
        eligible_receivers=len(receivers),
        same_prefix=overall,
        same_scheduled_mixture=crossed,
        by_track=by_track,
        by_direction=by_direction,
        sensitivity=sensitivity,
        by_order=order_stats,
        mixed_work=costs,
        pair_differences={str(n): hist[n] for n in range(-2, 3)},
        pair_signs=dict(OB_higher=hist[1] + hist[2], ties=hist[0], BO_higher=hist[-1] + hist[-2]),
        pattern_order=list(orders),
        patterns={"".join(p): patterns["".join(p)] for p in product("01", repeat=len(orders))},
    )


def verify_mixed(directory=LAYOUTS):
    """Independently check only the complete mixed ledger, with no pure outcomes."""
    return summarize(*check_panel(Path(directory), mixed_only=True), mixed_only=True)


def verify(directory=LAYOUTS, *, write=False):
    """Require every planned mixed and pure cell and reproduce the archived summary."""
    directory = Path(directory)
    result = summarize(*check_panel(directory))
    path = directory / "blocks/summary.json"
    text = json.dumps(result, allow_nan=False, sort_keys=True, indent=2) + "\n"
    if write:
        with path.open("x", encoding="utf-8") as f:
            f.write(text)
    check(path.read_bytes() == text.encode("utf-8"), "summary", "changed public accounting or analysis")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--mixed-only", action="store_true", help="audit the two mixed arms in isolation")
    modes.add_argument("--write", action="store_true", help="create the reduced summary once, without overwriting")
    args = parser.parse_args()
    print(json.dumps(verify_mixed() if args.mixed_only else verify(write=args.write), indent=2, sort_keys=True))
