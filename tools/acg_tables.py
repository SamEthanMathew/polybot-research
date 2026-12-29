"""Generate the four editable LNCS tables from the reduced numerical records."""

import argparse
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / "results/research"
AUDIT = RESEARCH / "acg-audit"
OUT = ROOT / "docs/paper/acg2027/tables"
TRACKS = ["summer-5", "winter-3", "winter-5", "desert-1", "summer-7"]
HUMAN = "summer-5-human"
ARMS = ["g1-keymix", "g1-colored", "g1-solid", "g1-pulse", "g1-pulse-tube", "g1-pulse-ss"]
LABELS = {
    "F1-colored": "Pulse vs Coloured", "F1-keymix": "Pulse vs Key mix",
    "F1-solid": "Pulse vs Solid", "F2-standard": "Multi vs Standard",
    "F2-single": "Multi vs Single", "single-standard": "Single vs Standard",
}


def name(track):
    return track.replace("-", "~").title().replace("~Human", " (leaderboard)")


def probability(p):
    if p < .0001:
        return r"$<.0001$"
    if p >= .99995:
        return "1"
    return f"{p:.4f}".lstrip("0")


def number(x):
    return f"{int(x):,}".replace(",", r"\,")


def row(*cells):
    return " & ".join(map(str, cells)) + r" \\"


def ic(x):
    return "$" + rf"{int(x.median_ms)}\ [{int(x.ci_lo_ms)},{int(x.ci_hi_ms)}]$"


def emit(out, title, cols, items):
    content = [r"% Derived by tools/acg_tables.py. Change the source data or generator.", r"\centering\small",
               r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}" + cols + r"@{}}", r"\toprule",
               *items, r"\bottomrule", r"\end{tabular*}", ""]
    (out / f"{title}.tex").write_text("\n".join(content))


def starts(out, runs, contrasts):
    probes = pd.read_csv(AUDIT / "profiles.csv").set_index("profile")
    items = [row("Starting lap", "$T$", "Gap", "Budget", "Changed", "$h$ (s)", "Wins", r"$\Delta$ [CI]"),
             r"\midrule"]
    for t in [HUMAN, *TRACKS]:
        base = probes.loc[t]
        selected = runs[runs.base_ms == base.base_ms]
        assert selected.budget_ticks.nunique() == 1
        gap = "---" if t == HUMAN else int(base.base_ms - selected.target_ms.iloc[0])
        if t == "summer-5":
            wins = ci = "---"
        else:
            comp = "human" if t == HUMAN else "A2"
            d = contrasts[(contrasts.comparison == comp) & (contrasts.track == t.removesuffix("-human"))].iloc[0]
            wins, ci = f"{d.wins}/{d.n_pairs}", ic(d)
        items.append(row(name(t), number(base.base_ms), gap, f"{selected.budget_ticks.iloc[0]/1e9:.2f}",
                         number(base.changed), f"{base.h_5pct_2s/1000:.3f}", wins, ci))
        if t == HUMAN:
            items.append(r"\midrule")
    emit(out, "starts", "lrrrrrrr", items)


def gains(out, runs):
    fresh = runs[runs.cohort == "mechanism"]
    items = [r" & \multicolumn{4}{c}{Tracking score} & \multicolumn{2}{c}{2\,m, $30^\circ$ match} \\",
             r"\cmidrule(lr){2-5}\cmidrule(l){6-7}",
             row("Track", "Key mix", "Coloured", "Solid", "Standard", "Single", "Multi"), r"\midrule"]
    for t in TRACKS:
        subset = fresh[fresh.track == t]
        cells = []
        for arm in ARMS:
            v = subset[subset.arm == arm].verified_gain_ms
            assert len(v) == 5
            cells.append(f"{int(v.median())} ({(v > 0).sum()})")
        items.append(row(name(t), *cells))
    items += [r"\midrule", row("Improved", *[f"{sum(fresh[fresh.arm == arm].verified_gain_ms > 0)}/25"
                                               for arm in ARMS])]
    emit(out, "gains", "lrrrrrr", items)


def paired(out, tracks):
    comps = pd.read_csv(RESEARCH / "acg2027/comparisons.csv").set_index("comparison")
    items = [row("Comparison", "W/T/L", r"$\Delta$ [CI]", "$p_H$", "$p_T$", "$p_L$", "$p_B$"), r"\midrule"]
    for c, label in LABELS.items():
        d = comps.loc[c]
        assert d.n_pairs == 25 and (tracks.comparison == c).sum() == 5
        if c in ("F2-standard", "single-standard"):
            items.append(r"\midrule")
        if c == "single-standard":
            label += r"$^{*}$"
            p = [d.declared_p, d.tied_p, d.perm_p]
        else:
            p = [d.holm_p, d.tied_holm_p, d.perm_holm_p]
        items.append(row(label, f"{d.wins}/{d.ties}/{d.losses}", ic(d), *map(probability, p+[d.track_p])))
    emit(out, "tests", "lrrrrrr", items)


def wtl(diff):
    return "/".join(map(str, [(diff > 0).sum(), (diff == 0).sum(), (diff < 0).sum()]))


def passes(out, runs):
    passes = pd.read_csv(AUDIT / "pass_summary.csv")
    first = pd.read_csv(AUDIT / "initial_best.csv")
    details = passes[passes.cohort == "mechanism"].set_index(["track", "scheme"])
    items = [r" & \multicolumn{3}{c}{Standard} & \multicolumn{3}{c}{Single} & "
             r"\multicolumn{2}{c}{Single vs Standard} \\",
             r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}\cmidrule(l){8-9}",
             row("Track", "Fin.", "Tie", "Gain", "Fin.", "Tie", "Gain", "First W/T/L", "Final W/T/L"),
             r"\midrule"]
    for track in TRACKS:
        a = details.loc[(track, "standard")]
        b = details.loc[(track, "single")]
        assert a.workers == b.workers == 80
        early = first[(first.track == track) & (first.cohort == "mechanism")].diff_ms
        end = runs[(runs.cohort == "mechanism") & (runs.track == track)].pivot(
            index="seed", columns="arm", values="verified_gain_ms")
        final = end["g1-pulse-tube"] - end["g1-pulse"]
        assert len(early) == len(final) == 5
        items.append(row(name(track), *(int(r[k]) for r in (a, b) for k in ("finishes", "ties", "improved")),
                         wtl(early), wtl(final)))
    emit(out, "passes", "lrrrrrrrr", items)


def tables(out=OUT):
    out.mkdir(parents=True, exist_ok=True)
    runs = pd.read_csv(RESEARCH / "acg2027/runs.csv")
    tracks = pd.read_csv(RESEARCH / "acg2027/tracks.csv")
    starts(out, runs, tracks)
    gains(out, runs)
    paired(out, tracks)
    passes(out, runs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT)
    tables(parser.parse_args().out)
