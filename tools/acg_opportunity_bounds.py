"""Limits on rescue after an empty decision, conditional on the observed study paths."""

import argparse
from fractions import Fraction

import acg_playback_transitions as observed
from acg_report_io import OUT, TEX, emit, json_text, require, tex_table

LABELS = {
    "desert-1": "Desert 1",
    "summer-5": "Summer 5",
    "summer-7": "Summer 7",
    "winter-3": "Winter 3",
    "winter-5": "Winter 5",
}


def row(receivers, jobs, stages):
    """Give every possibly affected borrowed failure a finish before bounding the gap."""
    cells = {(h, mode): [jobs[k, h, mode] for k in receivers] for h, mode in observed.CELLS}
    o3, b3, o8, b8 = [sum(j["terminal"] == "finish" for j in vs) for vs in cells.values()]
    borrowed = cells[8000, "exchange"]
    first = sum(stages[k] == "first_prediction" for k in receivers)
    during = sum(stages[k] == "first_action" for k in receivers)
    later = sum(stages[k] == "later_empty" for k in receivers)
    require(first + during + later == sum(j["terminal"] == "no_candidate" for j in borrowed), "missed empty decision")
    for key, attempts in cells.items():
        if key != (8000, "exchange"):
            require(all(j["path"] and j["path"][0]["index"] >= 0 for j in attempts), "other initial rejection")
    # Empty decisions execute no commitment, so these steps belong to the 129 rollouts.
    later_calls = [
        r["path"][-1]
        for attempts in cells.values()
        for r in attempts
        if len(r["path"]) > 1 and r["terminal"] == "no_candidate"
    ]
    require(
        all(d["index"] == -1 and d["steps"] > 129 * 1000 for d in later_calls),
        "empty pool without evidence of a playable commitment",
    )
    # A slot costs up to 1,000 steps in the action and at most 3,000 more.
    # The excess beyond 129,000 is therefore attributable to at least this many slots.
    require(all(129 * 1000 < d["steps"] <= 129 * 4000 for d in later_calls), "invalid work")
    slot_bounds = [1 + (d["steps"] - 129 * 1000 - 1) // 3000 for d in later_calls]
    require(all(n >= 77 for n in slot_bounds), "fewer than 77 slots certified")
    gap = o8 - b8
    change = gap - o3 + b3
    room3 = sum(j["terminal"] == "no_candidate" for j in cells[3000, "own"])
    return dict(
        receivers=len(receivers),
        gap=gap,
        change=change,
        forecast=first,
        later=later,
        during=during,
        later_across_conditions=len(later_calls),
        certified_slots_across_later_pools=sum(slot_bounds),
        own_empty_3=room3,
        first_change_min=change - first,
        eligible_gap_min=gap - first - later,
        eligible_change_min=change - first - later - room3,
        all_empty_gap_min=gap - first - later - during,
    )


def aggregated(rows, key):
    parts = [(r[key], r["receivers"]) for r in rows]
    n = sum(v for v, _ in parts)
    d = sum(m for _, m in parts)
    pooled = Fraction(n, d)
    balanced = sum(Fraction(v, m) for v, m in parts) / len(parts)
    leave_out = [Fraction(n - v, d - m) for v, m in parts]
    return {
        k: str(x)
        for k, x in dict(pooled=pooled, balanced=balanced, omit_min=min(leave_out), omit_max=max(leave_out)).items()
    }


def calculate():
    keys, jobs, _, stages = observed.paired_data()
    by_track = {t: row([k for k in keys if k[0] == t], jobs, stages) for t in LABELS}
    total = row(keys, jobs, stages)
    require(all(sum(r[k] for r in by_track.values()) == v for k, v in total.items()), "partition")
    later_steps = [
        r["path"][-1]["steps"] for r in jobs.values() if len(r["path"]) > 1 and r["terminal"] == "no_candidate"
    ]
    require(min(later_steps) == 357017, "minimum work of later empty pool")
    total["min_later_steps"] = min(later_steps)
    total["min_later_slots_certified"] = (min(later_steps) - 129000 + 2999) // 3000
    fields = ("receivers", "gap", "change", "forecast", "during", "later", "first_change_min", "eligible_gap_min")
    labels = ("Track", "$N$", "$G$", "$C$", "$P$", "$A$", "$R$", "$C-P$", "$G-P-R$")
    table = [[LABELS.get(t, "All"), *(r[k] for k in fields)] for t, r in [*by_track.items(), ("overall", total)]]
    sensitivity = {
        k: aggregated(by_track.values(), k)
        for k in ("first_change_min", "eligible_gap_min", "eligible_change_min", "all_empty_gap_min")
    }
    require(table[-1][1:] == [244, 197, 123, 100, 40, 49, 23, 48], "article counts")
    require(total["later_across_conditions"] == 141, "later empty pools")
    require(total["eligible_change_min"] == -40 and total["all_empty_gap_min"] == 8, "scope of bounds")
    return dict(tracks=by_track, overall=total, rates=sensitivity), tex_table("lrrrrrrrr", labels, table, True)


def verify(write=False):
    result, table = calculate()
    emit({OUT / "transitions/rescue-bounds.json": json_text(result), TEX / "rescue-bounds.tex": table}, write)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    result = verify(parser.parse_args().write)
    for name, rates in result["rates"].items():
        print(name, {k: round(100 * float(Fraction(v)), 2) for k, v in rates.items()})
