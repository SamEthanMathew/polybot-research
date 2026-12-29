"""Reproduce 3-to-8 s paired transitions and checkpoint costs from three reduced ledgers."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "results/research/acg-exchange"
OUT = ROOT / "results/research/acg-followup/transitions/summary.json"
REPORT = ROOT / "docs/research/acg-followup/transitions/report.md"
DIGESTS = {
    "release.json": "55e96c7432a82038f25a91cdc8bd1e2b5c036d66b8ce6802cb6979e758f3946e",
    "deadline.json": "63de26651169842078356ff4277f86c0a26130caef3b4a79ac1d7aa2f56db905",
    "stops.json": "f85a9ac4e4931d467efbd415ae0910558f15ffa3853386aed6af2491c8ad3a51",
}
RECEIVERS = ("standard", "once")
TRACK_PAIRS = {"desert-1": 30, "summer-5": 38, "summer-7": 24, "winter-3": 23, "winter-5": 7}
CELLS = [(h, m) for h in (3000, 8000) for m in ("own", "exchange")]
STAGES = {
    "early": "Stopped before handoff",
    "first_action": "First pool expired within the proposed second",
    "first_prediction": "First pool expired during predicted continuation",
    "later_empty": "Lost all candidates after acting",
    "limit": "Reached the final limit",
    "finish": "Finished",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(name):
    raw = (SOURCE / name).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == DIGESTS[name], f"Input differs from the reviewed ledger: {name}")
    return json.loads(raw)


def index(rows):
    result = {}
    for r in rows:
        case = (r["track"], r["seed"], r["worker"], r["receiver"])
        key = (case, r["h"], r["mode"])
        require(key not in result, f"Duplicate receiver and condition: {key}")
        result[key] = r
    return result


def check_row(r):
    path, terminal = r["path"], r["terminal"]
    stop, limit = r["b"] + r["h"], r["base_ms"] + 300
    require(r["control"] is False and r["b"] <= r["prefix_ticks"] <= stop < limit, "Bad playback interval")
    require((terminal == "deadline") == (r["release"] is None) == (not path), "Inconsistent playback exit")
    require(r["ticks"] == r["base_ms"] + r["prefix_ticks"] + sum(x["steps"] for x in path), "Bad charge")
    require(r["cpu_us"] > 0 and r["wall_ms"] > 0, "Missing timing measurement")
    require(
        (terminal == "finish")
        == (r["finish_ms"] is not None)
        == (r["input_sha256"] is not None)
        == (r["verified"] is True),
        "Inconsistent finish evidence",
    )
    if not path:
        require(r["end_frame"] == r["prefix_ticks"], "Playback stop time differs")
        return
    require(r["prefix_ticks"] == stop and terminal in ("finish", "limit", "no_candidate"), "Bad handoff")
    draws = r["draws"]
    for i, decision in enumerate(path):
        start = stop + 1000 * i
        require(decision["a"] == start < limit and decision["draws"] > draws, "Decision clock mismatch")
        require(-1 <= decision["index"] <= 128 and decision["steps"] > 0, "Invalid decision")
        require(
            (decision["index"] == -1) == (i == len(path) - 1 and terminal == "no_candidate"),
            "Bad empty-pool classification",
        )
        draws = decision["draws"]
    if terminal == "finish":
        require(start < r["finish_ms"] == r["end_frame"] <= min(start + 1000, limit), "Bad finish time")
    else:
        require(r["end_frame"] == (limit if terminal == "limit" else start), "Bad failure time")


def classify(r, stop):
    """Locate a first-pool failure in the proposed second or the subsequent forecast."""
    if stop is None:
        require(r["path"] and r["path"][0]["index"] >= 0, "Unexplained missing first action")
        return "later_empty" if r["terminal"] == "no_candidate" else r["terminal"]
    first, bins = stop["initial"], stop["stops"]
    require(all(stop[k] == r[k] for k in ("b", "terminal", "ticks")), "Stop replay differs")
    require(first["at"] == r["prefix_ticks"] and first["late"] == (not r["path"]), "Wrong stop frame")
    if first["late"]:
        require(not bins and first["at"] == first["cutoff"] + 1 and stop["draws"] == r["draws"], "Invalid early exit")
        return "early"
    require(
        len(r["path"]) == 1 and r["path"][0]["index"] == -1 and r["path"][0]["draws"] == stop["draws"],
        "Not a first-pool failure",
    )
    require(len(bins) == 1 and bins[0]["n"] == 129, "Expected one common stop for 129 candidate slots")
    end = bins[0]
    duration = end["at"] - first["at"]
    require(
        end["late"]
        and end["at"] == end["cutoff"] + 1
        and end["cp"] == first["cp"]
        and end["cutoff"] == first["cutoff"],
        "Unexpected checkpoint or deadline",
    )
    require(0 < duration < 4000 and 129 * duration == r["path"][0]["steps"], "Incorrect pool charge")
    return "first_action" if duration <= 1000 else "first_prediction"


def paired_data():
    release, deadline, stops = (read(name) for name in DIGESTS)
    require(
        deadline["hashes"]["results/research/acg-exchange/release.json"] == DIGESTS["release.json"],
        "Cutoff comparison references a different release",
    )
    rows = [r for r in release["rows"] if not r["control"] and (r["h"], r["mode"]) in CELLS]
    old, new, stop = index(rows), index(deadline["rows"]), index(stops["rows"])
    pairs = {case[:3] for case, _, _ in old}
    require(Counter(p[0] for p in pairs) == TRACK_PAIRS, "Unexpected selected track or pair count")
    cases = sorted((*pair, arm) for pair in pairs for arm in RECEIVERS)
    require(set(old) == set(new) == {(c, h, m) for c in cases for h, m in CELLS}, "Incomplete factorial grid")
    blocked = {k for k, r in old.items() if not r["path"] or r["path"][0]["index"] < 0}
    require(set(stop) == blocked and all(k[1:] == (8000, "exchange") for k in blocked), "Stop set mismatch")
    for (case, h, mode), r in old.items():
        n = new[case, h, mode]
        check_row(r)
        check_row(n)
        base = old[case, 3000, "own"]
        require(all(r[k] == base[k] for k in ("base_ms", "b", "stream", "prefix_sha256")), "Receiver changed")
        other = (*case[:3], RECEIVERS[1 - RECEIVERS.index(case[3])])
        donor = old[other if mode == "exchange" else case, h, "own"]
        require(
            all(r[k] == donor[k] for k in ("stream", "base_ms", "b", "draws", "lock_sha256")),
            "Different donor window or starting stream",
        )
        fixed = ("base_ms", "b", "stream", "draws", "prefix_sha256", "lock_sha256")
        require(all(r[k] == n[k] for k in fixed), "Cutoff arms have different fixed inputs")
        require(n["terminal"] in ("limit", "finish") and n["path"][0]["index"] >= 0, "Unexpected unguarded exit")
        if r["release"] is not None:
            require(r["release"] == n["release"], "Release measurements differ")
        require(
            all((d["a"], d["draws"]) == (e["a"], e["draws"]) for d, e in zip(r["path"], n["path"], strict=False)),
            "Draws differ at an overlapping decision",
        )
        require(
            r["finish_ms"] == n["finish_ms"] and r["input_sha256"] == n["input_sha256"],
            "Finish result, time or applied inputs changed",
        )
        if r["terminal"] == "finish":
            require(
                [d["index"] for d in r["path"]] == [d["index"] for d in n["path"]], "Successful chosen segments differ"
            )
    require(deadline["verified"] == sum(r["terminal"] == "finish" for r in new.values()), "Bad verifier count")
    stage = {c: classify(old[c, 8000, "exchange"], stop.get((c, 8000, "exchange"))) for c in cases}
    return cases, old, new, stage


def transitions(cases, old, stage):
    result = {"receivers": len(cases)}
    for label, mode in (("own", "own"), ("borrowed", "exchange")):
        outcomes = Counter(tuple(old[c, h, mode]["terminal"] == "finish" for h in (3000, 8000)) for c in cases)
        result[label] = {
            "both": outcomes[True, True],
            "only_3s": outcomes[True, False],
            "only_8s": outcomes[False, True],
            "neither": outcomes[False, False],
        }
    gap = [
        sum((old[c, h, "own"]["terminal"] == "finish") - (old[c, h, "exchange"]["terminal"] == "finish") for c in cases)
        for h in (3000, 8000)
    ]
    result["gap_change_pp"] = round(100 * (gap[1] - gap[0]) / len(cases), 6)
    cross = Counter((stage[c], old[c, 3000, "exchange"]["terminal"] == "finish") for c in cases)
    result["borrowed_8s_stage_by_3s"] = {
        s: {"finished_3s": cross[s, True], "failed_3s": cross[s, False]} for s in STAGES
    }
    return result


def step_comparison(before, after):
    a, b = sum(r["ticks"] for r in before), sum(r["ticks"] for r in after)
    return {"with_cutoffs": a, "without_cutoffs": b, "saved_percent": round(100 * (b - a) / b, 6)}


def costs(rows):
    reference = sum(r["base_ms"] for r in rows)
    prefix = sum(r["b"] for r in rows)
    playback = sum(r["prefix_ticks"] - r["b"] for r in rows)
    search = sum(d["steps"] for r in rows for d in r["path"])
    return {
        "reference_ticks": reference,
        "receiver_prefix_ticks": prefix,
        "fixed_playback_ticks": playback,
        "search_and_commit_ticks": search,
        "total_ticks": reference + prefix + playback + search,
        "median_ticks": median(r["ticks"] for r in rows),
        "cpu_us_sum": sum(r["cpu_us"] for r in rows),
        "wall_ms_sum": sum(r["wall_ms"] for r in rows),
    }


def cell_cost(before, after):
    a, b = costs(before), costs(after)
    pairs = list(zip(before, after, strict=True))
    return {
        "with_cutoffs": a,
        "without_cutoffs": b,
        "saved_ticks": b["total_ticks"] - a["total_ticks"],
        "saved_percent": step_comparison(before, after)["saved_percent"],
        "without_over_with": round(b["total_ticks"] / a["total_ticks"], 6),
        "median_paired_ticks_saved": median(y["ticks"] - x["ticks"] for x, y in pairs),
        "paired_cost_with_vs_without": {
            f: {
                "lower": sum(x[f] < y[f] for x, y in pairs),
                "same": sum(x[f] == y[f] for x, y in pairs),
                "higher": sum(x[f] > y[f] for x, y in pairs),
            }
            for f in ("ticks", "cpu_us", "wall_ms")
        },
        "matched_successful_times_inputs_and_choices": sum(r["terminal"] == "finish" for r in before),
        "failure_in_both": sum(r["terminal"] != "finish" for r in before),
    }


def calculate():
    cases, old, new, stage = paired_data()
    cells = {(h, m): ("borrowed" if m == "exchange" else "own") + f"_{h // 1000}s" for h, m in CELLS}

    def summarize(group, detail=False):
        result = transitions(group, old, stage)
        measure = cell_cost if detail else step_comparison
        result["cost"] = {
            name: measure([old[c, h, m] for c in group], [new[c, h, m] for c in group])
            for (h, m), name in cells.items()
        }
        return result

    return {
        "status": "Exploratory reanalysis of the same selected pairs. No new trajectories.",
        "source_sha256": DIGESTS,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "pairs": len(cases) // 2,
        "matched_conditions": len(new),
        "matched_successful_times_inputs_and_choices": sum(r["terminal"] == "finish" for r in old.values()),
        "distinct_prefixes": {
            arm: len({(c[0], r["b"], r["prefix_sha256"]) for (c, _, _), r in old.items() if c[3] == arm})
            for arm in RECEIVERS
        },
        "all": summarize(cases, detail=True),
        "by_track": {t: summarize([c for c in cases if c[0] == t]) for t in TRACK_PAIRS},
        "by_receiver": {d: summarize([c for c in cases if c[3] == d]) for d in RECEIVERS},
    }


def render(data):
    group = data["all"]
    borrowed, own = group["borrowed"], group["own"]
    stages = group["borrowed_8s_stage_by_3s"]
    blocked = sum(stages[s]["finished_3s"] for s in ("early", "first_action", "first_prediction"))
    reversals = [t.replace("-", " ").title() for t, g in data["by_track"].items() if g["borrowed"]["only_8s"]]
    stage_rows = [
        f"| {label} | {stages[s]['finished_3s']} | {stages[s]['failed_3s']} | {sum(stages[s].values())} |"
        for s, label in STAGES.items()
    ]
    cost_rows = []
    for name, cell in group["cost"].items():
        with_guard, without = cell["with_cutoffs"], cell["without_cutoffs"]
        mode, seconds = name.split("_")
        label = f"{mode.capitalize()}, {seconds.removesuffix('s')} s"
        cost_rows.append(
            f"| {label} | {cell['matched_successful_times_inputs_and_choices']} | {with_guard['total_ticks']:,} "
            f"| {without['total_ticks']:,} | {cell['saved_percent']:.1f}% |"
        )
    cost = group["cost"]["borrowed_8s"]
    on, off = cost["with_cutoffs"], cost["without_cutoffs"]
    paired = cost["paired_cost_with_vs_without"]
    same_8s = group["cost"]["own_8s"]
    wall_on = same_8s["with_cutoffs"]["wall_ms_sum"] / 3_600_000
    wall_off = same_8s["without_cutoffs"]["wall_ms_sum"] / 3_600_000
    return f"""# Who finished after three or eight seconds of playback?

This exploratory analysis follows the same {group["receivers"]} receivers from {data["pairs"]} pairs in which both
original searches finished. The pairs came from five selected tracks and shared {data["distinct_prefixes"]["standard"]}
distinct Standard prefixes. Each receiver was assigned its own or its partner's controls before replanning.
The two directions of each pair share a search stream.

With borrowed controls, {borrowed["both"]} receivers finished at both durations, {borrowed["only_3s"]} only after
three seconds, {borrowed["only_8s"]} only after eight and {borrowed["neither"]} at neither. All {borrowed["only_8s"]}
that finished only after eight seconds came from {", ".join(reversals)}. With own controls the corresponding counts
were {own["both"]}, {own["only_3s"]}, {own["only_8s"]} and {own["neither"]}. The own-minus-borrowed gap widened by
{group["gap_change_pp"]:.1f} percentage points. Changing the playback duration also changes the controls, state and
time remaining.

## Where did the losses occur?

Of the {borrowed["only_3s"]} receivers that finished only after three borrowed seconds, {blocked} never committed a
new action after eight seconds and {borrowed["only_3s"] - blocked} acted but failed. The table classifies all receivers
under the original checkpoint rule. A first pool expired when all 129 candidate slots hit a checkpoint cutoff.

| Outcome after eight borrowed seconds | Finished after 3 s | Failed after 3 s | Total |
|---|---:|---:|---:|
{chr(10).join(stage_rows)}

## What did intermediate checkpoint cutoffs save?

Removing these cutoffs preserved every finish or failure across {data["matched_conditions"]} matched comparisons.
All {data["matched_successful_times_inputs_and_choices"]} finishes matched on finish time, applied input digest
and chosen candidate indices. The game checkpoints remained mandatory and the final limit stayed 300 ms beyond the
starting lap time. Failed attempts could stop at different stages.

| Playback | Finishes with either setting | Ticks with cutoffs | Ticks without cutoffs | Fraction saved |
|---|---:|---:|---:|---:|
{chr(10).join(cost_rows)}

We divide the difference in total simulator ticks by the total without cutoffs. After eight borrowed seconds,
removing cutoffs let every receiver act and used {cost["without_over_with"]:.2f} times as many ticks. Of
{cost["saved_ticks"]:,} ticks saved, only {off["fixed_playback_ticks"] - on["fixed_playback_ticks"]:,} came from
shorter playback in the {sum(stages["early"].values())} early exits. Reference construction and receiver prefixes
cost the same. The remaining {off["search_and_commit_ticks"] - on["search_and_commit_ticks"]:,} ticks came from
rollouts and commitments.

Cutoffs saved simulator ticks for {paired["ticks"]["lower"]} of {group["receivers"]} eight-second borrowed attempts.
Yet {paired["wall_ms"]["higher"]} took longer by the wall clock and {paired["cpu_us"]["higher"]} used more CPU time
with cutoffs. For eight seconds of own controls, summed wall times were {wall_on:.1f} hours with cutoffs and
{wall_off:.1f} without, despite the tick savings. The timers covered reference construction through search,
excluding worker setup, donor decoding, acquiring the original solutions and verification. Machine load can vary
across runs. Summing individual durations does not measure elapsed time for a parallel batch.

## Reproduction

Run **python3 tools/acg_playback_transitions.py** from the repository root to check both outputs, or add
**--write** to regenerate them. The [summary](../../../../results/research/acg-followup/transitions/summary.json)
includes source hashes, track and receiver breakdowns, cost components and timing totals.
The [script](../../../../tools/acg_playback_transitions.py) matches the release, deadline and stop ledgers by
track, seed, worker, receiver, duration and assignment. It checks recorded outcomes and arithmetic without
running the game.
"""


def verify(write=False):
    """Recalculate and check both artifacts by default. Return the summary for downstream checks."""
    summary = calculate()
    outputs = {
        OUT: json.dumps(summary, indent=2, allow_nan=False) + "\n",
        REPORT: render(summary),
    }
    for path, content in outputs.items():
        if write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content.encode("utf-8"))
        require(path.is_file() and path.read_bytes() == content.encode("utf-8"), f"Stale or missing {path.name}")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="regenerate the summary and report")
    mode.add_argument("--check", action="store_true", help="check existing outputs (default)")
    args = parser.parse_args()
    result = verify(args.write)
    action = "Wrote and checked" if args.write else "Checked"
    print(action, result["matched_conditions"], "matched playback comparisons.")
