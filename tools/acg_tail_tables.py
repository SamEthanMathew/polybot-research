"""Typeset fixed-history extension diagnostics and cross-check the paired sensitivity algebra."""

from __future__ import annotations

import argparse

from acg_report_io import DOC, OUT, TEX, emit, label, read, require, tex_table

BASE = OUT / "extension-tail"
STAGES = dict(early="Early", first_empty="First", later_empty="Later", limit="Limit", finish="Finish")
CELLS = ("3000_own", "3000_exchange", "8000_own", "8000_exchange")
ARMS = ("aligned", "standard")


def counts(x):
    p = x["paired"]
    n = x["limits"]
    together = p["both"]
    replay = p["aligned_only"]
    search = p["standard_only"]
    require(n + x["previous"] == x["attempts"] and sum(p.values()) == n, "wrong number of limits")
    require(
        x["aligned"]["added"] == together + replay and x["standard"]["added"] == together + search,
        "unmatched late outcomes",
    )
    first, second = (x[k]["total"] for k in ARMS)
    require(first - second == replay - search and first == together + replay + x["previous"], "extension margins")
    return [x["previous"], n, together, replay, search, p["neither"], first, second]


def calculate(study, sensitivity):
    all_rows = study["overall"]["cells"]
    require(set(all_rows) == set(CELLS), "extension conditions")
    main = []
    for k, title, previous in zip(
        CELLS, ["Own 3", "Borrowed 3", "Own 8", "Borrowed 8"], [211, 137, 220, 23], strict=True
    ):
        x = all_rows[k]
        require(x["previous"] == previous and x["attempts"] == 244, "wrong original finishes")
        main.append([title, *counts(x)])
    rows = [[title, *counts(study["prior_stage_8s_exchanged"][k])] for k, title in STAGES.items()]
    require([sum(col) for col in zip(*(p[1:] for p in rows), strict=True)] == main[-1][1:], "wrong prior stages")
    header = ["Play (s)", "Old", "Limit", "Both", "A only", "S only", "Neither", "A", "S"]
    body = tex_table("lrrrrrrrr", header, main, True)
    stages = tex_table("lrrrrrrrr", ["Prior", *header[1:]], rows, True)
    totals, intervals = [], []
    for group in ("by_track", "by_receiver", "overall"):
        blocks = study[group] if group != "overall" else {"All": study["overall"]}
        for name, x in blocks.items():
            sub = sensitivity[group][name] if group != "overall" else sensitivity["overall"]
            n = sub["history"]["n"]
            title = label(name) if group == "by_track" else name.title()
            cell = x["cells"]
            # Enumerating the four marginal extrema is equivalent to a separate choice per prior timeout.
            margins = [counts(cell[k]) for k in CELLS]
            lo = [old + both for old, _, both, *_ in margins]
            hi = [n - p[5] for p in margins]
            lower = lo[2] - hi[3] - hi[0] + lo[1]
            upper = hi[2] - lo[3] - lo[0] + hi[1]
            final = sub["numerators"][-1]
            require(
                final["allowance_ms"] == 2000 and (lower, upper) == (final["lower"], final["upper"]), "wrong bounds"
            )
            require(upper - lower == sum(c[3] + c[4] for c in margins), "interval width")
            values = []
            for key in ("previous", *ARMS):
                g = x["gap_numerators"][key]
                require(g["n"] == n and g["d8_minus_d3"] == g["d8"] - g["d3"], "gap denominators")
                values.append(g["d8_minus_d3"])
            require(values == [sub["history"]["numerator"], final["aligned"], final["standard"]], "final differences")
            totals.append([title, n, *values, lower, upper, f"{100 * lower / n:.1f}", f"{100 * upper / n:.1f}"])
    for r in sensitivity["overall"]["numerators"]:
        pct = [f"{100 * r[k] / 244:.2f}" for k in ("aligned", "standard", "lower", "upper")]
        intervals.append([r["allowance_ms"], r["aligned"], r["standard"], r["lower"], r["upper"], *pct])
    stability = tex_table("lrrrrrrrr", ["Group", "N", "Old", "A", "S", "Min", "Max", "Min pp", "Max pp"], totals, True)
    offsets = tex_table(
        "rrrrrrrrr", ["ms", "A", "S", "Min", "Max", "A pp", "S pp", "Min pp", "Max pp"], intervals, True
    )
    return {"tail-outcomes": body, "tail-stages": stages, "tail-bounds": stability, "tail-offsets": offsets}


def checkpoint_table(audit):
    strata = {
        "all_timely": "All on time",
        "all_reached_but_late": "All, some late",
        "missing_no_late_observed": "Missing, none late",
        "missing_with_late_observed": "Missing, some late",
        "timeouts": "All timeouts",
    }
    table = []
    for key, name in strata.items():
        x = audit[key]
        stage = [x["prior_endings"][k] for k in ("early", "first_empty", "later_empty", "limit")]
        require(x["n"] == sum(stage), "unclassified timeouts")
        require((x["late_crossings"] == 0) == (x["with_late_crossing"] == 0), "inconsistent crossings")
        table.append([name, x["n"], *stage, x["same_winners"], *[x["finishes"][p] for p in ARMS]])
    require([sum(r) for r in zip(*(t[1:] for t in table[:-1]), strict=True)] == table[-1][1:], "partition")
    require(table[0][1:] == [97, 0, 0, 0, 97, 97, 78, 90], "timely cases")
    require(table[-1][1:] == [385, 6, 140, 141, 98, 97, 78, 90], "overall extensions")
    require(not any(audit["additional_crossings"].values()), "additional mandatory crossings")
    require(len(audit["prior_limits_outside_all_timely"]) == 1, "prior limit discrepancy")
    return tex_table("lrrrrrrrr", ["At cutoff", "N", "Early", "First", "Later", "Limit", "Same", "A", "S"], table, True)


def historical(data):
    rows = []
    for k, title in (("all", "All"), ("complete", "Complete"), ("timely", "On time")):
        r = data["rules"][k]
        require(r["aligned_wins"] + r["search_wins"] == r["finishes"], "unexpected late benefit")
        require(r["admitted"] == r["aligned_wins"] + r["search_calls"], "unassigned trials")
        require(sum(r["components"].values()) == r["steps"], "unaccounted cost")
        rows.append(
            [
                title,
                r["admitted"],
                r["aligned_wins"],
                r["search_calls"],
                r["search_wins"],
                r["finishes"],
                f"{r['steps']:,}",
                f"{r['standard_admitted']:,}",
            ]
        )
    return tex_table("lrrrrrrr", ["Screen", "Tried", "Play", "Search", "Add", "Fin", "Rule", "Standard"], rows, True)


def verify(write=False):
    out = calculate(read(BASE / "summary.json"), read(BASE / "sensitivity.json"))
    out["tail-play-first"] = historical(read(BASE / "cascade-history.json"))
    out["tail-checkpoints"] = checkpoint_table(read(BASE / "display.json")["post_hoc_checkpoint_audit"])
    emit({TEX / (name + ".tex"): content for name, content in out.items()}, write)
    graphic = BASE / "late-finishes.pdf"
    copy = DOC / "manuscript/figures/late-finishes.pdf"
    if write:
        copy.write_bytes(graphic.read_bytes())
    require(copy.read_bytes() == graphic.read_bytes(), "figure differs from measured extensions")


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--write", action="store_true")
    verify(args.parse_args().write)
