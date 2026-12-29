"""Derived tables for the separate numerical supplement to the ACG paper."""

import argparse
from itertools import product

from acg_report_io import OUT, TEX, emit, label, read, require, tex_table


def reciprocal(summary):
    groups = summary["overall"]
    rows, pairs = [], []
    for h in (1, 3, 8):
        item = groups[str(1000 * h)]
        counts = [item["count_difference"][str(c)] for c in range(-2, 3)]
        require(sum(counts) == item["pairs"] == 122, "wrong cluster count")
        n = sum(c * count for c, count in zip(range(-2, 3), counts, strict=True))
        require(n == item["first_finishes"] - item["second_finishes"], "pair and receiver numerators differ")
        pairs.append([h, *counts, n, rf"\({item['difference_pp']:+.2f}\)"])
        for name, field in (("Prefix", "same_receiver"), ("Window", "same_window")):
            p = item[field]
            cells = [p[k] for k in ("both", "first_only", "second_only", "neither")]
            require(sum(cells) == 244 and cells[1] - cells[2] == n, "wrong conditional totals")
            rows.append([h, name, *cells, n])
    return {
        "counts": tex_table(
            "lrrrrrrr", [r"$h$ (s)", r"$-2$", r"$-1$", "0", r"$+1$", r"$+2$", r"$\sum C$", r"$D(h)$ (pp)"], pairs, True
        ),
        "fixed": tex_table(
            "llrrrrr", [r"$h$ (s)", "Held fixed", "Both", "Own only", "Borrowed only", "Neither", "Net"], rows, True
        ),
    }


def diagnostic(summary):
    full = summary["all"]
    stages = full["borrowed_8s_stage_by_3s"]
    steps, cross = [], []
    for title, k in [
        ("Deadline in playback", "early"),
        ("First pool, proposed second", "first_action"),
        ("First pool, predicted continuation", "first_prediction"),
        ("Empty pool after acting", "later_empty"),
        ("Final limit", "limit"),
        ("Finish", "finish"),
    ]:
        v = stages[k]
        cross.append([title, v["finished_3s"], v["failed_3s"], v["finished_3s"] + v["failed_3s"]])
    require(sum(r[1] for r in cross) == 137 and sum(r[3] for r in cross) == 244, "incorrect matched outcomes")
    for h, mode in product((3, 8), ("own", "borrowed")):
        c = full["cost"][f"{mode}_{h}s"]
        times = c["paired_cost_with_vs_without"]
        a, b = [c[m]["total_ticks"] for m in ("with_cutoffs", "without_cutoffs")]
        require(b - a == c["saved_ticks"], "cutoff total changed")
        steps.append(
            [
                mode.title(),
                h,
                f"{a:,}",
                f"{b:,}",
                f"{c['saved_percent']:.1f}",
                times["ticks"]["higher"],
                times["cpu_us"]["higher"],
                times["wall_ms"]["higher"],
            ]
        )
    return {
        "stages": tex_table("lrrr", ["After eight seconds", "Finished at 3 s", "Failed at 3 s", "Total"], cross, True),
        "work": tex_table(
            "llrrrrrr", ["Window", "s", "With", "Without", r"Saved (\%)", "Steps", "CPU", "Wall"], steps, True
        ),
    }


def proximity():
    selected = read(OUT / "proximity/summary.json")["thresholds"]
    entries = []
    for g in selected:
        cases = [g[k] for k in ("cases", "pairs", "both", "donor_only", "other_only", "neither")]
        require(sum(cases[2:]) == cases[0], "wrong proximity denominators")
        entries.append([f"{g['distance_m_le']:g}", f"{g['heading_degrees_le']:g}", *cases])
    return tex_table(
        "lrrrrrrr",
        ["Metres", "Degrees", "Cases", "Pairs", "Both", "Donor only", "Other only", "Neither"],
        entries,
        True,
    )


def incumbent():
    names = {"immediate": "Immediate"}
    names.update({f"{m}_{h}": f"{m.title()} {h} s" for h, m in product((1, 3, 8), ("own", "borrowed"))})
    old = read(OUT / "incumbent/summary.json")["conditions"]
    require(set(old) == set(names), "wrong baseline comparisons")
    rows = []
    for k, name in names.items():
        r = old[k]
        saved = r["own"]
        n = sum(saved[t] for t in ("faster", "ties", "slower", "failed"))
        require(n == 244 and saved["n"] == n, "wrong denominator")
        require(
            r["layout"]["faster"] <= r["free_receiver"]["faster"] <= r["at_cut"]["faster"] <= saved["faster"],
            "stronger incumbent increased wins",
        )
        rows.append(
            [
                name,
                n - saved["failed"],
                saved["faster"],
                saved["ties"],
                saved["slower"],
                f"{saved['retained_ms']:,}",
                r["at_cut"]["faster"],
                r["free_receiver"]["faster"],
                r["layout"]["faster"],
                f"{r['work']['total'] / 1e9:.3f}",
            ]
        )
    return tex_table(
        "lrrrrrrrrr", ["Search", "Finish", "Win", "Tie", "Loss", "Gain", "Cut", "Pair", "Track", "Work"], rows, True
    )


def slack():
    data = read(OUT / "slack/pilot.json")["rows"]
    cases = {(r["track"], r["mode"], r["width"], r["allowance"]): r for r in data}
    require(len(cases) == len(data) == 16, "incomplete pilot")
    rows = []
    for t, m, w in product(("desert-1", "winter-5"), ("own", "exchange"), (1, 4)):
        values = []
        for allowance in (300, 2000):
            r = cases[t, m, w, allowance]
            if r["terminal"] == "finish":
                require(r["verified"], "unverified slack finish")
                values.extend([rf"\({r['finish_ms'] - r['base_ms']:+d}\)", f"{r['ticks']:,}"])
            else:
                require(r["terminal"] == "limit", "unexpected slack exit")
                values.extend(["Limit", f"{r['ticks']:,}"])
        rows.append([label(t), "Own" if m == "own" else "Borrowed", w, *values])
    return tex_table("llrrrrr", ["Track", "Window", "Width", r"$+300$", "Steps", r"$+2{,}000$", "Steps"], rows, True)


def verify(write=False):
    tables = {
        **reciprocal(read(OUT / "transitions/pairs.json")),
        **diagnostic(read(OUT / "transitions/summary.json")),
        "proximity": proximity(),
        "incumbent": incumbent(),
        "allowances": slack(),
    }
    emit({TEX / (name + ".tex"): data for name, data in tables.items()}, write)
    return sorted(tables)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    print("Checked", ", ".join(verify(parser.parse_args().write)))
