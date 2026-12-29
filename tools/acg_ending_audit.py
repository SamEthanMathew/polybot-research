"""Reconstruct shared-ending choices from recorded timing and geometry alone.

The two probes always use Source at the OB handoff. Subsequent guide-specific
outcomes, the locked choice file and search costs are checked separately. The
old ledger charges a single starting trace, the new ledger three traces. Keep
extra probe drives and standardized successful checks outside search steps.
This module uses only the Python standard library and public reduced records.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "results/research"
LAYOUTS = "acg-followup/layouts/"
PLAN = ROOT / "docs/research/acg-followup/layouts/ending-plan.md"
PLAN_HASH = "f090902b45597f49ae603fdf5b88c53920d0e23e8c5a7a36cebd147e06000538"
HASH = {
    "acg-extension/development": "13e862f7c9b5b8a5f2f1b0fbd8b00f40f5c18748fcb90c22f6f8ee356f9361ce",
    "acg-exchange/release": "55e96c7432a82038f25a91cdc8bd1e2b5c036d66b8ce6802cb6979e758f3946e",
    "acg-followup/placement/controls/results": "465afded32b7f7acf65ee360feff672283fcf0ec92c4cd52f289eed1bd225883",
    "acg-followup/placement/switches/results": "767cb88a0bf00721152ad61a6f36d04679390e700ebfc9e8f1bdd5fa643202ba",
    LAYOUTS + "generation/results": "03b3bd1039aa8607d1770c0d90fbf3c7099c2c5f7872dd0e3a2b300fcb9fd548",
    LAYOUTS + "qualification/results": "51fd1e8b46a8db4073129d7ea505a19841ef1afb6cef4cf58cc29745a771d475",
    LAYOUTS + "prediction/results": "fa0ae3f44f7034b7990a8c9b9d56767224409d2fe90e9791b834ffc1711fdd93",
    LAYOUTS + "blocks/results": "4b7e038b280a99e2b3bcb5705d9ad0bd7a2f657515fd7459aa0c88648162e84b",
    LAYOUTS + "recovery/results": "03d95a3cb0bdbbae178616dc76bbbdd57146d973f4a026c29c28195b6ad6d3cd",
    LAYOUTS + "ending-choices": "2e7ac241e8bd6de23562242b74ffd9807df545489821fa376aead49e977e97a3",
}
NAMES = ("standard", "once")
LABELS = ("A", "B")
ORDERS = ("OO", "OB", "BO", "BB")
POLICIES = ("own", "fast_last", "probe_last", "a_last", "b_last")
TRACKS = {
    "old": ("desert-1", "summer-5", "summer-7", "winter-3", "winter-5"),
    "new": ("desert-2", "desert-4", "desert-5", "summer-1", "summer-2", "summer-3", "summer-6", "winter-2", "winter-4"),
}
COUNTS = {"old": (30, 38, 24, 23, 7), "new": (8, 7, 6, 3, 8, 7, 1, 8, 6)}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def public(items):
    obj = dict(items)
    require(len(obj) == len(items), "duplicate JSON field")
    require(
        not set(obj).intersection(("keys", "controls", "recording", "tape", "trackData", "cutoff_recording")),
        "unexpected private field",
    )
    return obj


def read(name):
    raw = (DATA / (name + ".json")).read_bytes()
    # The additional guide ledger is only requested by its own complete-panel audit.
    if name != LAYOUTS + "mixed-guides/results":
        require(hashlib.sha256(raw).hexdigest() == HASH[name], "reduced input changed: " + name)
    return json.loads(raw, object_pairs_hook=public)


def ledger(study, size):
    data = read("acg-followup/" + study + "/results")
    require(data["study"] == study and data["completed"] is True, "incomplete or mislabeled phase " + study)
    entries = {tuple(e["job"]): e for e in data["jobs"]}
    require(len(entries) == len(data["jobs"]) == size, "missing or repeated job")
    require(all(e["status"] == "completed" for e in entries.values()), "unfinished assignment")
    if study == "layouts/mixed-guides":
        params = data["parameters"]
        require(
            params["plan_sha256"] == "b3cd2a9284df5fd9374f301a13210662983db4ffc0ca55cf22368919d4c6ba4a",
            "wrong guide plan",
        )
        for name in ("generation", "qualification", "prediction", "blocks"):
            expected = HASH[LAYOUTS + name + "/results"]
            require(params[name + "_sha256"] == expected, "wrong input ledger for additional guide")
        require(params["orders"] == ["OB", "BO"] and params["guides"] == list(NAMES), "wrong extra conditions")
    return entries


def pair_id(row, panel):
    fields = ("track", "seed", "worker") if panel == "old" else ("track", "replicate")
    return tuple(row[k] for k in fields)


def cohort(panel):
    """Use the original generation attempts for both panels, including saved times."""
    old = panel == "old"
    if old:
        generated = [r for r in read("acg-extension/development")["rows"] if r["scheme"] in NAMES]
        qualified = {}
    else:
        generated = [e["row"] for e in ledger("layouts/generation", 144).values()]
        qualified = {k: e["qualification"] for k, e in ledger("layouts/qualification", 72).items()}
    candidates = defaultdict(dict)
    for row in generated:
        p = pair_id(row, panel)
        arm = row["scheme" if old else "arm"]
        require(arm in NAMES and arm not in candidates[p], "duplicate or unknown generated arm")
        candidates[p][arm] = row
    require(len(candidates) == (200 if old else 72), "incomplete original generation cohort")
    selected = {}
    for p, pair in candidates.items():
        a, b = (pair[x] for x in NAMES)
        require(a["base_ms"] == b["base_ms"] and a["first_split"] == b["first_split"], "unpaired generation")
        split = a["first_split"]
        eligible = split is not None and all(v["verified"] and v["finish_ms"] > split + 9000 for v in pair.values())
        if not old:
            q = qualified[p]
            require(bool(eligible) == q["eligible"], "mismatch with qualifying pair ledger")
        if not eligible:
            continue
        base, cut = a["base_ms"], split + 1000
        require(all(v["finish_ms"] <= base + 300 for v in pair.values()), "saved time outside finish limit")
        require(a["input_sha256"] != b["input_sha256"], "expected two solutions")
        record = dict(cut=cut, starting=base, saved=(a["finish_ms"], b["finish_ms"]))
        if not old:
            require(
                q["b"] == cut and q["base_ms"] == base and a["source_sha256"] == b["source_sha256"], "time mismatch"
            )
            record["digests"] = (a["source_sha256"], a["input_sha256"], b["input_sha256"])
            record["prefixes"] = tuple(q["geometry"]["cut"][name]["prefix_sha256"] for name in NAMES)
        selected[p] = record
    require(Counter(k[0] for k in selected) == dict(zip(TRACKS[panel], COUNTS[panel], strict=True)), "selected cohort")
    return selected


def handoff_score(row, panel):
    require(row["order"] == "OB" and row["actual_borrowed_ticks"] == 4000, "missing actual OB exposure")
    if panel == "old":
        frame, geo = row["prefix_ticks"], row["release"]
        names = ("lag", "distance", "speed_deficit", "heading")
    else:
        require(row["guide"] == "source" and row["choice"] is not None, "wrong guide for decision")
        frame, geo = row["handoff"]["frame"], row["choice"]["scores"]["source"]
        names = ("lag", "distance_m", "signed_deficit_mps", "heading_deg")
    require(frame == row["b"] + 8000 and geo is not None, "probe did not reach handoff")
    lag, dist, shortfall, heading = (geo[k] for k in names)
    require(all(math.isfinite(v) for v in (lag, dist, shortfall, heading)), "nonfinite probe")
    require(abs(lag) <= 4000 and dist >= 0 and 0 <= heading <= 180, "invalid probe geometry")
    j = lag + 100 * dist + 20 * max(shortfall, 0) + 5 * heading
    require(j == geo["value"] and math.isfinite(j), "wrong unrounded Standard cost")
    return j


def decisions(saved, scores):
    """Minimize the borrower's starting-lap cost and identify the other donor."""
    require(len(saved) == len(scores) == 2 and all(type(t) is int and t > 0 for t in saved), "expected two saved times")
    require(all(type(j) in (int, float) and math.isfinite(j) for j in scores), "expected two geometric scores")
    fastest = min(range(2), key=saved.__getitem__)
    # In donor coordinates the score for A's ending belongs to B's probe.
    donor = min(range(2), key=lambda d: (scores[1 - d], saved[d], d))
    return LABELS[fastest], LABELS[donor]


def select(panel, selected, mixed):
    require(set(mixed) == {(*k, r, o) for k, r, o in product(selected, NAMES, ("OB", "BO"))}, "source mixed coverage")
    choices = {}
    for p, meta in sorted(selected.items()):
        scores = []
        for name in NAMES:
            r = mixed[*p, name, "OB"]["row"]
            require((*pair_id(r, panel), r["receiver"]) == (*p, name), "probe labels")
            require((r["base_ms"], r["b"]) == (meta["starting"], meta["cut"]), "probe timing")
            scores.append(handoff_score(r, panel))
        fast, probe = decisions(meta["saved"], scores)
        choices[p] = dict(
            pair=list(p),
            cut=meta["cut"],
            starting=meta["starting"],
            saved_A=meta["saved"][0],
            saved_B=meta["saved"][1],
            borrow_A=scores[0],
            borrow_B=scores[1],
            fast=fast,
            probe=probe,
        )
    # The sealed choice file is a comparison target only.
    record = read(LAYOUTS + "ending-choices")
    require(record["plan_sha256"] == PLAN_HASH == hashlib.sha256(PLAN.read_bytes()).hexdigest(), "changed ending plan")
    require(record["original" if panel == "old" else "additional"] == list(choices.values()), "saved decisions differ")
    return choices


def intact_old(selected):
    history = read("acg-exchange/release")["rows"]
    rows = {}
    for row in history:
        if row["h"] != 8000:
            continue
        require(row["control"] is False, "unexpected repeated release job")
        order = {"own": "OO", "exchange": "BB"}[row["mode"]]
        k = (*pair_id(row, "old"), row["receiver"], order)
        require(k not in rows, "duplicate intact release")
        rows[k] = dict(row=row)
    require(set(rows) == {(*p, r, o) for p, r, o in product(selected, NAMES, ("OO", "BB"))}, "intact coverage")
    controls = ledger("placement/controls", 20)
    expected = {
        (*min(p for p in selected if p[0] == t), r, o) for t, r, o in product(TRACKS["old"], NAMES, ("OO", "BB"))
    }
    require(set(controls) == expected, "wrong repeated placement controls")
    for k, entry in controls.items():
        ref, observed = rows[k]["row"], entry["row"]
        require((*pair_id(observed, "old"), observed["receiver"], observed["order"]) == k, "control label")
        for field in (set(ref) & set(observed)) - {"cpu_us", "wall_ms"}:
            require(ref[field] == observed[field], "repeated intact control differs on " + field)
        verify_success(entry)
    return rows


def intact_new(selected, guide):
    past = ledger("layouts/recovery", 1296)
    rows = {}
    for p, r, o in product(selected, NAMES, ("OO", "BB")):
        mode = "own" if o == "OO" else "exchange"
        entry = past[*p, r, mode, 8000, guide]
        require(entry["row"]["mode"] == mode, "wrong intact mode")
        rows[*p, r, o] = entry
    return rows


def check_new_mixed(earlier, selected, guide):
    """Only used for a completed additional guide. Probe scores remain frozen."""
    entries = ledger("layouts/mixed-guides", 432)
    require(set(entries) == {(*k, g) for k, g in product(earlier, NAMES)}, "guide comparison coverage")
    result = {}
    for k, anchor in earlier.items():
        trial = entries[*k, guide]
        a, b = anchor["row"], trial["row"]
        for field in (
            "prefix_sha256",
            "lock_sha256",
            "block_sha256",
            "stream",
            "draws",
            "handoff",
            "choice",
            "actual_borrowed_ticks",
            "actual_changed_ticks",
            "reference_ticks",
            "checkpoint_limits",
            "limit_ms",
        ):
            require(a[field] == b[field], "changed fixed history " + field)
        if not a["path"] or a["guide_sha256"] == selected[k[:-2]]["digests"][NAMES.index(guide) + 1]:
            for field in ("path", "terminal", "end_frame", "ticks", "finish_ms", "input_sha256", "verified"):
                require(a[field] == b[field], "identical guide or fixed exit changed")
        result[k] = trial
    return result


def verify_success(entry):
    row = entry["row"]
    finish = row["finish_ms"]
    won = finish is not None
    require(won == (row["terminal"] == "finish") == (row["input_sha256"] is not None), "finish metadata")
    require(row["verified"] is (True if won else None), "verification flag")
    if won:
        require(0 < finish == row["end_frame"] <= row["base_ms"] + 300, "finishing time")
    if "verification" not in entry:
        return
    fresh = entry["verification"]
    require((fresh is not None) == won and entry["acquisition_verifier_calls"] == int(won), "verification missing")
    require(entry["acquisition_verification_replay_ticks"] == (finish or 0), "immediate verification cost")
    if won:
        require(fresh["fresh_process_verified"] and fresh["verifier_calls"] == 1, "fresh verification")
        require(fresh["verification_replay_ticks"] == row["base_ms"] + 2 * finish, "fresh cost")
        checks = zip(fresh["reference_crossings"], fresh["candidate_crossings"], strict=True)
        late = [dict(checkpoint=i, frame=t, limit=base + 2000) for i, (base, t) in enumerate(checks) if t > base + 2000]
        require(late == fresh["strict_violations"], "crossing check")


def costs(row, meta, panel):
    """Decompose measured search and independently standardized direct replay checks."""
    base = meta["starting"]
    cut = meta["cut"]
    extra = 0 if panel == "old" else sum(meta["saved"])
    limit, stop = base + 300, cut + 8000
    require(row["base_ms"] == base and row["b"] == cut and row["h"] == 8000, "wrong timeline")
    if panel == "new":
        require(row["reference_ticks"] == base + extra and row["limit_ms"] == limit, "guide traces or time limit")
        frame = row["handoff"]["frame"]
    else:
        frame = row["prefix_ticks"]
    path, end = row["path"], row["end_frame"]
    require(cut <= frame <= stop <= limit and frame <= end <= limit, "timing bounds")
    require(frame == stop if path else end == frame, "playback and handoff")
    require(row["terminal"] in {"deadline", "limit", "finish", "no_candidate"}, "terminal")
    if row["terminal"] == "deadline":
        require(not path, "search after playback stop")
    elif row["terminal"] == "limit":
        require(path and end == limit, "premature limit")
    elif row["terminal"] == "no_candidate":
        require(path and end == path[-1]["a"], "wrong rejection tick")
    if path and row["terminal"] != "no_candidate":
        require(path[-1]["a"] < end <= path[-1]["a"] + 1000, "last commitment")
    rollouts = 0
    last = row["draws"]
    for i, decision in enumerate(path):
        a = stop + i * 1000
        require(decision["a"] == a < limit and -1 <= decision["index"] < 129, "wrong decision")
        require((decision["index"] == -1) == (a == end) and a <= end, "winner status")
        require(last < decision["draws"], "draw order")
        last = decision["draws"]
        candidates = decision["steps"] - min(1000, end - a)
        require(129 <= candidates <= 129 * min(4000, limit - a), "impossible candidate work")
        rollouts += candidates
    # The starting trace is rebuilt even if fixed playback ends early.
    search = base + extra + frame + rollouts + (end - frame)
    require(search == row["ticks"], "measured work does not sum")
    f = row["finish_ms"]
    return dict(
        starting_trace=base,
        solution_traces=extra,
        played=frame,
        rollouts=rollouts,
        commits=end - frame,
        replay_T=base if f is not None else 0,
        replay_F=3 * (f or 0),
    )


def absolute(receiver, order):
    donor = {"O": receiver, "B": "B" if receiver == "A" else "A"}
    return "".join(donor[c] for c in order)


def grid(p, meta, entries, panel, guide):
    """Build the 2-by-4 payoff matrix in absolute donor coordinates."""
    windows, blocks, draws, prefixes = {}, {}, {}, {}
    matrix = {"A": {}, "B": {}}
    streams = set()
    for arm, order in product(NAMES, ORDERS):
        entry = entries[*p, arm, order]
        row = entry["row"]
        require((*pair_id(row, panel), row["receiver"]) == (*p, arm), "assigned label")
        if "order" in row:
            require(row["order"] == order, "wrong placement")
        streams.add(row["stream"])
        verify_success(entry)
        index = NAMES.index(arm)
        receiver = LABELS[index]
        code = absolute(receiver, order)
        if panel == "new":
            idx = ("source", *NAMES).index(guide)
            require(row["guide"] == guide and row["guide_sha256"] == meta["digests"][idx], "guide mismatch")
            require(row["guide_ms"] == (meta["starting"], *meta["saved"])[idx], "guide time")
            require(row["prefix_sha256"] == meta["prefixes"][index], "pre-cut inputs")
        prefix = row["prefix_sha256"]
        require(prefixes.setdefault(receiver, prefix) == prefix, "prefix changed")
        require(windows.setdefault(code, row["lock_sha256"]) == row["lock_sha256"], "mixed-window pairing")
        if order in ("OB", "BO"):
            for i, d in enumerate(row["block_sha256"]):
                require(blocks.setdefault((i, code[i]), d) == d, "block signature changed")
        for start, n in [(meta["cut"] + 8000, row["draws"]), *((d["a"] + 1000, d["draws"]) for d in row["path"])]:
            require(draws.setdefault(start, n) == n, "unaligned stream")
        matrix[receiver][code] = (row["finish_ms"], costs(row, meta, panel))
    require(len(streams) == 1 and len(set(prefixes.values())) == 2, "wrong stream or duplicated prefix")
    for u, v in product(windows, repeat=2):
        equal = all(blocks[i, u[i]] == blocks[i, v[i]] for i in (0, 1))
        require(equal == (windows[u] == windows[v]), "window equality disagrees with blocks")
        if equal:
            require(all(matrix[r][u] == matrix[r][v] for r in LABELS), "identical control diverged")
    return matrix, prefixes["A"]


def summarize_branch(trial, saved, probes=0):
    f, c = trial
    win = f is not None
    return dict(
        finishes=int(win),
        steps=sum(c[k] for k in ("starting_trace", "solution_traces", "played", "rollouts", "commits")),
        replay=c["replay_T"] + c["replay_F"],
        better=int(win and f < saved),
        tied=int(win and f == saved),
        slower=int(win and f > saved),
        failed=int(not win),
        gain_ms=max(0, saved - f) if win else 0,
        probes=probes,
    )


def add(records):
    group = list(records)
    return {k: sum(r[k] for r in group) for k in group[0]}


def ceiling(matrix, index):
    """Fix the same first or last donor, then maximize the other block independently."""
    return max(
        sum(any(f is not None for code, (f, _) in row.items() if code[index] == donor) for row in matrix.values())
        for donor in LABELS
    )


def per_pair(meta, choice, matrix, prefix):
    donors = dict(own=None, a_last="A", b_last="B", fast_last=choice["fast"], probe_last=choice["probe"])
    out = dict(
        fast=choice["fast"],
        probe=choice["probe"],
        score_tie=choice["borrow_A"] == choice["borrow_B"],
        cut=meta["cut"],
        prefix=prefix,
        first=ceiling(matrix, 0),
        last=ceiling(matrix, 1),
        distinct=len(set(meta.get("digests", []))) == 3,
        receivers={},
    )
    for policy, donor in donors.items():
        probe = meta["cut"] + 8000 if policy == "probe_last" else 0
        charges = {}
        for label, saved in zip(LABELS, meta["saved"], strict=True):
            code = label + (donor or label)
            trial = matrix[label][code]
            charges[label] = dict(code=code, cost=trial[1], stats=summarize_branch(trial, saved, probe))
        out[policy] = add(e["stats"] for e in charges.values())
        out["receivers"][policy] = charges
    fixed = [out[k]["finishes"] for k in ("a_last", "b_last")]
    out.update(low=min(fixed), high=max(fixed))
    require(out["low"] <= out["probe_last"]["finishes"] <= out["high"] <= out["last"], "restricted bounds")
    require(out["low"] <= out["fast_last"]["finishes"] <= out["high"], "fast outside bounds")
    require(out["probe_last"]["probes"] == 2 * (meta["cut"] + 8000), "probe charges")
    for name in ("probe_last", "fast_last"):
        require(abs(out[name]["finishes"] - out["own"]["finishes"]) <= 1, "more than one borrower")
    return out


def aggregate(pairs):
    rows = list(pairs.values())
    totals = {k: add(v[k] for v in rows) for k in POLICIES}
    totals.update({k: sum(v[k] for v in rows) for k in ("first", "last", "low", "high")})
    totals.update(
        n=2 * len(rows),
        changed=sum(x["fast"] != x["probe"] for x in rows),
        score_ties=sum(x["score_tie"] for x in rows),
    )
    for a, b in (("probe_last", "fast_last"), ("probe_last", "own"), ("fast_last", "own")):
        diffs = [v[a]["finishes"] - v[b]["finishes"] for v in rows]
        totals[a + "_vs_" + b] = dict(
            more=sum(t > 0 for t in diffs),
            less=sum(t < 0 for t in diffs),
            tied=diffs.count(0),
            gained=sum(max(0, t) for t in diffs),
            lost=sum(max(0, -t) for t in diffs),
            net=sum(diffs),
        )
    return totals


def weights(pairs):
    layouts, openings = defaultdict(list), defaultdict(list)
    contrasts = []
    for p, result in pairs.items():
        diff = 50 * (result["probe_last"]["finishes"] - result["fast_last"]["finishes"])
        contrasts.append(diff)
        layouts[p[0]].append(diff)
        openings[p[0], result["cut"], result["prefix"]].append(diff)
    omitted = [mean(d for k, v in layouts.items() if k != t for d in v) for t in layouts]
    return dict(
        equal_pair_pp=mean(contrasts),
        equal_track_pp=mean(map(mean, layouts.values())),
        equal_prefix_pp=mean(map(mean, openings.values())),
        opening_groups=len(openings),
        omit_track_pp=[min(omitted), max(omitted)],
    )


def verify(panel, guide="source"):
    """Check one complete panel and guide. Never substitute unfinished cells."""
    require(panel in TRACKS and guide in ("source", *NAMES), "unknown panel or guide")
    require(panel == "new" or guide == "source", "only Source was measured on the original panel")
    selected = cohort(panel)
    mixed = ledger("placement/switches", 488) if panel == "old" else ledger("layouts/blocks", 216)
    picks = select(panel, selected, mixed)
    intact = intact_old(selected) if panel == "old" else intact_new(selected, guide)
    if guide != "source":
        mixed = check_new_mixed(mixed, selected, guide)
    entries = intact | mixed
    require(len(entries) == 8 * len(selected), "missing comparison")
    pairs = {}
    for p, meta in selected.items():
        matrix, prefix = grid(p, meta, entries, panel, guide)
        pairs[p] = per_pair(meta, picks[p], matrix, prefix)
    tracks = {t: aggregate({p: r for p, r in pairs.items() if p[0] == t}) for t in TRACKS[panel]}
    result = dict(pairs=pairs, tracks=tracks, totals=aggregate(pairs), weights=weights(pairs))
    require(result["weights"]["opening_groups"] == (7 if panel == "old" else 19), "opening groups")
    if panel == "new":
        distinct = {k: v for k, v in pairs.items() if v["distinct"]}
        require(len(distinct) == 22, "distinct guides")
        result["distinct"] = aggregate(distinct)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("panel", choices=tuple(TRACKS))
    cli.add_argument("guide", nargs="?", default="source", choices=("source", *NAMES))
    args = cli.parse_args()
    print(
        json.dumps({k: v for k, v in verify(args.panel, args.guide).items() if k != "pairs"}, sort_keys=True, indent=2)
    )
