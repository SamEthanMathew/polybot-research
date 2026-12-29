"""Reconstruct a post-hoc completion-first rule using six public historical ledgers."""

import argparse
import hashlib
import json
from collections import Counter
from itertools import product
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results/research"
TAIL = "acg-followup/extension-tail"
OUT = RESULTS / TAIL / "cascade-history.json"
REPORT = ROOT / "docs/research" / TAIL / "cascade-history.md"
SHA = {
    "acg-exchange/release.json": "55e96c7432a82038f25a91cdc8bd1e2b5c036d66b8ce6802cb6979e758f3946e",
    "acg-exchange/deadline.json": "63de26651169842078356ff4277f86c0a26130caef3b4a79ac1d7aa2f56db905",
    f"{TAIL}/reconstruct/results.json": "1e3aa23474b0bfd0ab151e15474b1704da67f46a89512ed6c3abbbe69e45caf1",
    f"{TAIL}/extend/results.json": "14e852c6694e34d3def20f1d315c91cfa8a319b8585d82afc7bcad2f79ed2ab8",
    f"{TAIL}/summary.json": "8ec79d6b134d3b7d46ce2634ec57a17e27495805168d41306a2929c0a8ab735d",
    f"{TAIL}/sensitivity.json": "14007caaaf8f788ebf172d779b58a2e62d34335727afcd0775615dfb7f65e8c1",
}
CELLS = tuple(product((3000, 8000), ("own", "exchange")))
ARMS = ("standard", "once")
GATES = ("timely", "complete", "all")
OLD, FINAL = 300, 2000
WINDOW = FINAL - OLD
HISTORY_KEY = ("track", "seed", "worker", "receiver", "h", "mode")


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    data = (RESULTS / path).read_bytes()
    require(digest(data) == SHA[path], f"Historical source has changed: {path}")
    return json.loads(data)


def history(name):
    rows = read(f"acg-exchange/{name}.json")["rows"]
    rows = [r for r in rows if not r["control"] and (r["h"], r["mode"]) in CELLS]
    index = {tuple(r[k] for k in HISTORY_KEY): r for r in rows}
    pairs = {k[:3] for k in index}
    require(len(rows) == len(index) == 976 and len(pairs) == 122, "Historical cohort changed")
    for pair, receiver, (h, mode) in product(pairs, ARMS, CELLS):
        require((*pair, receiver, h, mode) in index, "Incomplete reciprocal design")
    return index


def jobs(name):
    data = read(f"{TAIL}/{name}/results.json")
    index = {tuple(r["job"]): r for r in data["jobs"]}
    require(data["completed"] and len(index) == len(data["jobs"]), "Incomplete or duplicate jobs")
    require(all(r["status"] == "completed" and r["phase"] == name for r in index.values()), name)
    return index


def same_choices(x, y):
    def decisions(history):
        return [(d["a"], d["index"], d["draws"]) for d in history["path"]]

    return decisions(x) == decisions(y)


def check_history(k, d, guarded, r):
    g = guarded[k]
    mate = "standard" if k[3] == "once" else "once"
    partner_own = guarded[(*k[:3], mate, k[4], "own")]
    own = guarded[(*k[:5], "own")]
    require(d["prefix_sha256"] == own["prefix_sha256"], k)
    require(d["lock_sha256"] == (partner_own if k[5] == "exchange" else own)["lock_sha256"], k)
    for field in ("stream", "b", "base_ms", "prefix_sha256", "lock_sha256"):
        require(d[field] == r[field] == g[field], k)
    require(d["release"] == r["release"] and d["draws"] == r["draws_at_release"], k)
    require(d["prefix_ticks"] == r["prefix_ticks"] == d["b"] + k[4], k)
    decisions = [[v["a"], v["index"], v["draws"], v["steps"]] for v in d["path"]]
    require(digest(json.dumps(decisions, separators=(",", ":")).encode()) == r["decision_sha256"], k)
    require(len(decisions) == r["decisions"] and decisions[-1][2] == r["end_draws"], k)
    require(d["ticks"] == r["historical_steps"] == r["base_ms"] + r["prefix_ticks"] + sum(v[3] for v in decisions), k)
    end = r["endpoint"]
    require(end == r["check"]["end"] and end["frame"] == d["end_frame"], k)
    require(d["finish_ms"] == g["finish_ms"] and d["input_sha256"] == g["input_sha256"], k)
    if d["terminal"] == "finish":
        require(d["verified"] and g["verified"] and r["check"]["game_verified"] and r["historical_input_match"], k)
        require(end["finished"] and end["frame"] == d["finish_ms"] and end["input_sha256"] == d["input_sha256"], k)
    else:
        require(d["terminal"] == "limit" and not end["finished"] and end["frame"] == d["base_ms"] + OLD, k)
        require(d["input_sha256"] is None and r["historical_input_match"] is None, k)


def check_tail(k, r, e):
    """Check branch equivalence through L and derive admission using only pre-extension measurements."""
    q = r["check"]
    ref, crossed = q["reference_crossings"], q["crossings"]
    require(len(crossed) == r["endpoint"]["checkpoint"] <= len(ref), k)
    late = [
        dict(checkpoint=i, frame=frame, limit=ref[i] + 2000) for i, frame in enumerate(crossed) if frame > ref[i] + 2000
    ]
    require(q["strict_violations"] == late and all(t <= r["endpoint"]["frame"] for t in crossed), k)
    require(e["cutoff"] == r["endpoint"] and e["draws_at_cutoff"] == r["end_draws"], k)
    require(e["stream"] == r["stream"] and e["base_ms"] == r["base_ms"], k)
    a, s = e["aligned"], e["standard"]
    require(e["setup_steps"] == 2 * r["base_ms"] + OLD, k)
    require(e["ticks"] == e["setup_steps"] + a["ticks"] + s["ticks"], k)
    require(a["endpoint"] == s["first_unedited"], k)
    for z in (a, s):
        v, end = z["check"], z["endpoint"]
        require(z["cutoff_sha256"] == v["cutoff_sha256"] == e["cutoff"]["input_sha256"], k)
        require(v["end"] == end and v["crossings"] == crossed and v["reference_crossings"] == ref, k)
        require(v["verification_steps"] == e["base_ms"] + end["frame"], k)
        require(v["verifier_calls"] == int(end["finished"]) and bool(v["game_verified"]) == end["finished"], k)
        require(e["base_ms"] + OLD < end["frame"] <= e["base_ms"] + FINAL, k)
        require(end["finished"] or end["frame"] == e["base_ms"] + FINAL, k)
    path = s["path"]
    require(a["ticks"] == a["endpoint"]["frame"] - e["cutoff"]["frame"], k)
    require(len(path) in (1, 2) and (len(path) == 2) == (s["endpoint"]["frame"] > e["cutoff"]["frame"] + 1000), k)
    require(s["ticks"] == sum(t["rollout"] + t["commit"] for t in path), k)
    for i, d in enumerate(path):
        require(d["a"] == e["cutoff"]["frame"] + 1000 * i and 0 <= d["index"] <= 128, k)
        require(d["commit"] == min(1000, s["endpoint"]["frame"] - d["a"]), k)
        require(0 < d["rollout"] <= 129 * (WINDOW - 1000 * i), k)
    # The last 700 ms are entirely committed. A failing Standard pass
    # cannot have passed over a finishing candidate under finish priority.
    if len(path) == 2:
        if s["endpoint"]["finished"]:
            require(path[1]["index"] == 0, "Edited second winner would require another measurement")
        else:
            require(path[1]["rollout"] == 129 * 700, k)
    if a["endpoint"]["finished"] and a["ticks"] <= 1000:
        require(s["endpoint"]["finished"] and s["endpoint"]["frame"] <= a["endpoint"]["frame"], k)
    complete = len(crossed) == len(ref)
    return {**e, "all": True, "complete": complete, "timely": complete and not late}


def finished(row, arm):
    return row[arm]["endpoint"]["finished"]


def steps(row, gate, charge_slot=True):
    if not row[gate]:
        return 0
    test = row["aligned"]["ticks"]
    if finished(row, "aligned"):
        return test
    path = row["standard"]["path"]
    return int(charge_slot) * test + path[0]["rollout"] + sum(d["commit"] for d in path)


def summary_for(rows, gate):
    """Count aligned wins before considering a search. A declined row retains the timeout."""
    eligible = [r for r in rows if r[gate]]
    kept = [r for r in eligible if finished(r, "aligned")]
    try_search = [r for r in eligible if not finished(r, "aligned")]
    paths = [r["standard"]["path"] for r in try_search]
    wins = [r for r in try_search if finished(r, "standard")]
    single = sum(len(r["standard"]["path"]) == 1 for r in wins)
    components = {
        "alignment": sum(r["aligned"]["ticks"] for r in eligible),
        "rollouts_at_L": sum(p[0]["rollout"] for p in paths),
        "first_commit": sum(p[0]["commit"] for p in paths),
        "realignment": sum(p[1]["commit"] for p in paths if len(p) == 2),
    }
    total = sum(components.values())
    reused = total - WINDOW * len(try_search)
    require(sum(steps(r, gate) for r in rows) == total, "Tail accounting")
    require(sum(steps(r, gate, False) for r in rows) == reused, "Slot reuse accounting")
    controls = sum(r["standard"]["ticks"] for r in eligible)
    return dict(
        timeouts=len(rows),
        admitted=len(eligible),
        aligned_wins=len(kept),
        search_calls=len(try_search),
        search_wins=len(wins),
        in_first_commit=single,
        after_realignment=len(wins) - single,
        realignments=sum(len(p) == 2 for p in paths),
        finishes=len(kept) + len(wins),
        missed_standard=sum(finished(r, "standard") for r in rows if not r[gate]),
        missed_aligned=sum(finished(r, "aligned") for r in rows if not r[gate]),
        components=components,
        steps=total,
        reusing_unedited=reused,
        standard_admitted=controls,
        savings_on_admitted=controls - total,
        setup_admitted=sum(r["setup_steps"] for r in eligible),
    )


def mechanism(rows):
    matched = [r for r in rows if finished(r, "aligned")]
    short = [r for r in matched if r["aligned"]["ticks"] <= 1000]
    long = [r for r in matched if r["aligned"]["ticks"] > 1000]
    second = [r for r in rows if len(r["standard"]["path"]) == 2]
    second_wins = [r for r in second if finished(r, "standard")]
    require(all(finished(r, "standard") for r in matched), "Aligned-only successes would change the comparison")
    require(all(not finished(r, "standard") or r["timely"] for r in rows), "Gate loses a Standard finish")
    winning = [r for r in rows if finished(r, "standard")]
    differences = []
    replay = Counter()
    for r in winning:
        chosen = "aligned" if finished(r, "aligned") else "standard"
        differences.append(r[chosen]["endpoint"]["frame"] - r["standard"]["endpoint"]["frame"])
        replay["cascade"] += r[chosen]["check"]["verification_steps"]
        replay["standard"] += r["standard"]["check"]["verification_steps"]
    delay = [x for x in differences if x > 0]
    first_slot = sum(r["standard"]["path"][0]["index"] == 0 for r in long)
    unedited = sum(r["standard"]["path"][1]["index"] == 0 for r in second_wins)
    dropped = sum(r["standard"]["path"][1]["rollout"] for r in second)
    return dict(
        aligned=len(matched),
        aligned_in_first_commit=len(short),
        aligned_after_commit=len(long),
        later_unedited_winner=first_slot,
        later_edited_winner=len(long) - first_slot,
        identical_success_tapes=sum(r["aligned"]["endpoint"] == r["standard"]["endpoint"] for r in matched),
        second_decisions=len(second),
        second_wins=len(second_wins),
        second_wins_unedited=unedited,
        second_rollout_steps=dropped,
        standard_with_direct_realignment=sum(r["standard"]["ticks"] for r in rows) - dropped,
        paired_time_ms=dict(
            successes=len(winning),
            equal=differences.count(0),
            faster=sum(d < 0 for d in differences),
            slower=len(delay),
            slower_median=median(delay),
            slower_range=[min(delay), max(delay)],
            total_delay=sum(delay),
            counts={str(x): n for x, n in sorted(Counter(differences).items())},
        ),
        successful_output_replay_steps=dict(replay),
        verifier_calls_per_rule=len(winning),
    )


def thresholds(old, rows, planned):
    """Every inclusive reading of the same two measured tails. Ranges are exact per case."""
    sign = {(8000, "own"): 1, (8000, "exchange"): -1, (3000, "own"): -1, (3000, "exchange"): 1}
    base = sum(sign[k[4:]] for k, h in old.items() if h["terminal"] == "finish")

    # None finishes before L. A value one tick after U marks a nonfinish.
    def offset(row, arm):
        return row[arm]["endpoint"]["frame"] - row["base_ms"] if finished(row, arm) else FINAL + 1

    late = [(sign[tuple(r["job"][4:])], offset(r, "aligned"), offset(r, "standard")) for r in rows]
    intervals = []
    for t in range(OLD, FINAL + 1):
        a = s = lo = hi = base
        for weight, ta, ts in late:
            x, y = weight * (ta <= t), weight * (ts <= t)
            a += x
            s += y
            lo += min(x, y)
            hi += max(x, y)
        point = dict(lower=lo, aligned=a, standard=s, upper=hi)
        require(lo <= min(a, s) <= max(a, s) <= hi, "Invalid threshold bounds")
        if t in planned:
            require({"allowance_ms": t, **point} == planned[t], "Prior sensitivity mismatch")
        if intervals and point == intervals[-1]["counts"]:
            intervals[-1]["through_ms"] = t
        else:
            intervals.append(dict(from_ms=t, through_ms=t, counts=point))
    extrema = {}
    for name in ("lower", "aligned", "standard", "upper"):
        points = [(i["counts"][name], i["from_ms"]) for i in intervals]
        low, start = min(points)
        high = max(v for v, _ in points)
        extrema[name] = dict(
            minimum=low, first_min_ms=start, maximum=high, first_max_ms=min(t for v, t in points if v == high)
        )
    return dict(denominator=len(old) // 4, thresholds=FINAL - OLD + 1, extrema=extrema, intervals=intervals)


def calculate():
    guarded, old = history("release"), history("deadline")
    prefix, tail = jobs("reconstruct"), jobs("extend")
    historic = read(f"{TAIL}/summary.json")
    sensitivity = read(f"{TAIL}/sensitivity.json")
    require(guarded.keys() == old.keys() == prefix.keys(), "Missing historical case")
    require(tail.keys() == {k for k, h in old.items() if h["terminal"] == "limit"}, "Timeout population")
    for k, d in old.items():
        check_history(k, d, guarded, prefix[k])
    cases = [check_tail(k, prefix[k], tail[k]) for k in sorted(tail)]
    require(len(cases) == 385, "Expected 385 historical timeouts")
    totals = {gate: summary_for(cases, gate) for gate in GATES}
    by_cell = {}
    for cell in CELLS:
        name = f"{cell[0]}_{cell[1]}"
        data = [r for r in cases if tuple(r["job"][4:]) == cell]
        ref = historic["overall"]["cells"][name]
        require(ref["limits"] == len(data) and ref["previous"] + len(data) == ref["attempts"] == 244, name)
        for arm in ("aligned", "standard"):
            require(sum(finished(r, arm) for r in data) == ref[arm]["added"], name)
        by_cell[name] = summary_for(data, "timely")
    by_track = {t: summary_for([r for r in cases if r["job"][0] == t], "timely") for t in sorted({k[0] for k in tail})}
    equal = {k for k in tail if same_choices(guarded[k], old[k])}
    require(equal == {tuple(r["job"]) for r in cases if r["timely"]}, "Review the observed history overlap")
    all_cost = totals["all"]["standard_admitted"]
    require(
        sum(r["standard"]["ticks"] for r in cases) == historic["work"]["extension"]["by_policy"]["standard"], "Work"
    )
    require(sum(r["aligned"]["ticks"] for r in cases) == historic["work"]["extension"]["by_policy"]["aligned"], "Work")
    prior_work = sum(r["ticks"] for r in old.values())
    require(prior_work == historic["work"]["historical"]["ticks"], "Historical work mismatch")
    proposed, common = totals["timely"]["steps"], totals["all"]["setup_admitted"]
    points = {row["allowance_ms"]: row for row in sensitivity["overall"]["numerators"]}
    require(set(points) == {300, 500, 1000, 2000}, "Planned allowance checks")
    return dict(
        status="Post-hoc policy inference on reconstructed cutoff-free timeouts",
        sha256=SHA,
        assignments=len(old),
        timeouts=len(cases),
        retained=len(old) - len(cases),
        guarded_limit=sum(g["terminal"] == "limit" for g in guarded.values()),
        same_choices=len(equal),
        rules=totals,
        timely_by_cell=by_cell,
        timely_by_track=by_track,
        mechanism=mechanism(cases),
        costs=dict(
            historical=prior_work,
            common_setup=common,
            standard_after_setup=all_cost,
            timely_after_setup=proposed,
            saved_steps=all_cost - proposed,
        ),
        gap=thresholds(old, cases, points),
    )


def render(data):
    rules, mech, costs = data["rules"], data["mechanism"], data["costs"]
    gated, full = rules["timely"], rules["all"]
    parts, setup = gated["components"], gated["setup_admitted"]
    time, replay = mech["paired_time_ms"], mech["successful_output_replay_steps"]
    gap = data["gap"]
    limits, last, n = gap["extrema"]["lower"], gap["intervals"][-1]["counts"], gap["denominator"]
    charges = costs["standard_after_setup"]
    shared = costs["common_setup"]
    gross = charges + shared + costs["historical"]

    def line(name, box):
        return (
            f"| {name} | {box['admitted']} | {box['aligned_wins']} | {box['search_calls']} "
            f"| {box['search_wins']} | {box['finishes']} | {box['steps']:,} | {box['standard_admitted']:,} |"
        )

    header = (
        "| Eligible histories | Admitted | Aligned wins | Searches | Search wins | Total wins | Cascade | Standard |\n"
        "|---|---:|---:|---:|---:|---:|---:|---:|"
    )
    track = "\n".join(line(k.replace("-", " ").title(), v) for k, v in data["timely_by_track"].items())
    return f"""# How much search did the late finishes need?

**Post-hoc analysis, 28 December 2026.** On the original five layouts the proposed rule would recover
the same {gated["finishes"]} additional assignments as Standard. It would accept a slower time in
{time["slower"]}. We inferred these results from both recorded continuations after seeing their outcomes.
No independent trial or fresh simulation enters this comparison.

## Rule for an offline search

Use the [reconstructed histories](acg_tail_report.md) without intermediate cutoffs. Retain
{data["retained"]} finishes. At the old limit L, 300 ms after the starting time T, inspect the other
{data["timeouts"]} assignments. Decline an extension unless all checkpoints were crossed by their
respective reference times plus 2,000 ms, inclusive. This test uses actual crossings. The historical
planner tested the next pending checkpoint after advancing a tick.

Try continuous alignment to the starting lap for up to 1,700 ms. Keep any finish. Otherwise return to
L, evaluate the ordinary 129 candidates once with the original random stream and apply the selected
segment for up to 1,000 ms. If unfinished, initialize alignment again and follow it directly for up to
700 ms. This rule requires restoring a simulation state. It cannot return an actual moving car to L.

## Outcomes and estimated additional simulator steps

Standard uses the same admitted cases in each row and makes a second search decision if needed.
Skipped cases remain timeouts. No rule in this table loses an observed Standard finish.

{header}
{line("All checkpoints on time", gated)}
{line("All checkpoints regardless of time", rules["complete"])}
{line("All timeouts", full)}

For the first row, {parts["alignment"]:,} alignment steps plus {parts["rollouts_at_L"]:,} rollout steps,
{parts["first_commit"]:,} committed steps and {parts["realignment"]:,} realignment steps yield
{gated["steps"]:,}. Of {gated["search_wins"]} added search finishes, {gated["in_first_commit"]} occur in
the first commitment and {gated["after_realignment"]} on fresh alignment. The calculation repeats
the failed aligned rollout in slot zero. Reusing it would cost {gated["reusing_unedited"]:,} steps,
or {full["reusing_unedited"]:,} without the gate.

**With admission held fixed**, the cascade saves {gated["savings_on_admitted"] / gated["standard_admitted"]:.1%}
of tail steps. Including {setup:,} reference and cutoff setup steps for the admitted cases gives
{gated["savings_on_admitted"] / (gated["standard_admitted"] + setup):.1%}. Compared with full Standard on
all timeouts, savings are {costs["saved_steps"] / charges:.1%} for tail work,
{costs["saved_steps"] / (charges + shared):.1%} including the same {shared:,} setup steps on all cases,
and {costs["saved_steps"] / gross:.2%} also counting {costs["historical"]:,} historical steps.
The latter two calculations keep all setup work even if admission could be tested earlier.
The recorded reconstruction and validation costs are separate. A fresh reference and output replay
per accepted late finish would add {replay["cascade"]:,} steps under this rule and
{replay["standard"]:,} under Standard, plus {mech["verifier_calls_per_rule"]} verifier calls each.

Among {time["successes"]} matched finishes, {time["equal"]} times are equal and {time["slower"]} slower
with the cascade. The delays span {time["slower_range"][0]}–{time["slower_range"][1]} ms
with a median of {time["slower_median"]} ms and sum of {time["total_delay"]} ms.
The following rows apply the timely checkpoint test.

{header}
{track}

## Why these outcomes can be inferred

[Standard](../../../../tools/acg_tail_core.mjs) evaluated continuous alignment in slot zero at L.
Its first unedited endpoint matches the aligned arm in every case. Of {mech["aligned"]} aligned finishes,
{mech["aligned_in_first_commit"]} fall inside the first commitment. Since finishes rank ahead of failures,
Standard must finish at least as early in those cases given deterministic restoration. Among the
{mech["aligned_after_commit"]} later ones, {mech["later_edited_winner"]} chose an edited first segment.
An edit starts fresh alignment at its end, reproduced by the next unedited candidate. The other
{mech["later_unedited_winner"]} chose the unedited first segment, whose continuous alignment may differ
from a fresh lookup at the next decision. In total {mech["identical_success_tapes"]} successful tapes
matched exactly.

All {mech["second_wins"]} finishes among {mech["second_decisions"]} second decisions selected the
unedited slot. A failed second decision cannot contain a finishing unedited candidate because the
remaining 700 ms are committed in full. Dropping the second rollouts would therefore save
{mech["second_rollout_steps"]:,} steps and preserve every Standard finish and time here. We still charge
for executing the remaining inputs. Failed trajectories can change. The additional decision to accept
an aligned finish at L explains the observed time tradeoff.

## How much can the paired contrast move?

Using the [signed count](sensitivity-plan.md), I checked all {gap["thresholds"]:,} common inclusive
reporting thresholds from 300 through 2,000 ms beyond T. At each threshold each timeout may take either
observed branch with hindsight. For each assignment choose the lower or higher signed contribution
and sum with the retained results. The minimum across all thresholds and choices is
{limits["minimum"]}/{n} ({100 * limits["minimum"] / n:.1f} percentage points), first reached at
T + {limits["first_min_ms"]} ms. At T + 2,000 ms the possible numerators span {last["lower"]}–{last["upper"]}.
This reads already executed paths. Changing an earlier scoring horizon or allowing a different
extension could change the result.

The {data["same_choices"]} admissions happen to match the timeouts with the same decision starts,
indices and draw counts with and without intermediate cutoffs. There were {data["guarded_limit"]}
guarded final-limit cases. The comparison uses only the reconstructed cutoff-free histories.
Their historical unfinished tapes were unavailable. The selected pairs, directions and repeated
assignments are dependent. A new panel of guarded timeouts can test this rule on different histories.

Run `python3 tools/acg_tail_cascade_history.py` to check the report and
[counts, steps and thresholds](../../../../results/research/acg-followup/extension-tail/cascade-history.json).
Use `--write` to regenerate both from the six reduced inputs.
"""


def verify(write=False):
    """Recompute from public ledgers and verify both artifacts, returning the complete summary."""
    result = calculate()
    content = {OUT: json.dumps(result, indent=2, allow_nan=False) + "\n", REPORT: render(result)}
    for path, text in content.items():
        data = text.encode("utf-8")
        if write:
            path.write_bytes(data)
        require(path.is_file() and path.read_bytes() == data, f"Missing or out of date: {path.name}")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="regenerate both outputs")
    mode.add_argument("--check", action="store_true", help="check both outputs (default)")
    result = verify(parser.parse_args().write)
    print("Checked", result["timeouts"], "timeouts and", result["gap"]["thresholds"], "reporting thresholds.")
