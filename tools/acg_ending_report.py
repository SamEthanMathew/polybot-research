"""Compare forced ending choices using frozen donors, paired outcomes and logical work."""

import argparse
from fractions import Fraction

import acg_ending_choices as choices
import acg_sharing as s
from acg_report_io import DOC, OUT, TEX, csv_text, emit, json_text, label, md_table, require, sha, tex_table
from acg_sharing_weights import openings, weighted

SELECTION_SHA = "2e7ac241e8bd6de23562242b74ffd9807df545489821fa376aead49e977e97a3"
RULES = ("own", "a_last", "b_last", "fast_last", "probe_last")
TITLES = ("Own", "A", "B", "Fast", "Probe")
GUIDE = {"source": "Start", "standard": "Std", "once": "Once"}
HEAD = {
    "ending-results": ("Set", "Guide", "N", "Own", "A", "B", "Coin", "Fast", "Probe", "Low", "High", "First", "Last"),
    "ending-tracks": ("Set", "Track", "N", "Own", "Fast", "Probe", "Diff", "Win", "Tie", "Loss", "Add", "Drop"),
    "ending-cost": (
        "Set",
        "Rule",
        "Fin",
        "Better",
        "Equal",
        "Slower",
        "Fail",
        "Gain",
        "Search",
        "Test",
        "Check",
        "Total",
    ),
}
FOLDER = OUT / "layouts"


def decide(pair, metrics, v):
    require(pair.base == v["starting"] and pair.saved == (v["saved_A"], v["saved_B"]), "wrong times")
    require(v["fast"] in ("A", "B") and v["probe"] in ("A", "B"), "missing decision")
    data = dict(fast=v["fast"], probe=v["probe"])
    for name, col in zip(
        ("first", "last", "low", "high"), ("first", "last", "own_first_min", "own_first_max"), strict=True
    ):
        data[name] = metrics[col]
    for rule, x in zip(RULES, (None, "A", "B", v["fast"], v["probe"]), strict=True):
        codes = ("AA", "BB") if x is None else ("A" + x, "B" + x)
        stats = s.policy(pair, codes)
        stats["probes"] = 2 * (v["cut"] + 8000) if rule == "probe_last" else 0
        if x is not None:
            require(data["low"] <= stats["finishes"] <= data["high"] <= data["last"], "bound violated")
            require(abs(stats["finishes"] - metrics["own"]) <= 1, "only one receiver can change")
        data[rule] = stats
    require(data["own"]["finishes"] == metrics["own"], "own disagrees")
    require(all(data["fast_last"][k] == val for k, val in metrics["fast_last"].items()), "fast changed")
    late = sum(
        row[s.BLOCKS.index(code)].finish is not None for row, code in zip(pair.matrix, ("AB", "BA"), strict=True)
    )
    count = data["a_last"]["finishes"] + data["b_last"]["finishes"]
    require(count == metrics["own"] + late == data["low"] + data["high"], "fair coin identity")
    data["score_tie"] = int(v["borrow_A"] == v["borrow_B"])
    return data


def comparisons(r):
    a, b, c = [r[rule]["finishes"] for rule in ("own", "fast_last", "probe_last")]
    return dict(
        different=int(r["fast"] != r["probe"]),
        score_ties=r["score_tie"],
        win=int(c > b),
        tie=int(c == b),
        loss=int(c < b),
        add=int(c > a),
        drop=int(c < a),
        fast_add=int(b > a),
        fast_drop=int(b < a),
        switch_gain=max(c - b, 0),
        switch_loss=max(b - c, 0),
    )


def coin_distribution(rows):
    """Exact policy randomness conditional on fixed, possibly dependent pairs."""
    states, mult = {0: 1}, 1
    for r in rows:
        counts = [r[k]["finishes"] for k in ("a_last", "b_last")]
        require(min(counts) == r["low"] and max(counts) == r["high"], "inconsistent bounds")
        updated = {}
        for n, w in states.items():
            for x in counts:
                updated[n + x] = updated.get(n + x, 0) + w
        mult *= 2
        require(sum(updated.values()) == mult, "probability mass")
        states = updated
    return states


def coin_report(rows, totals, groups):
    states = coin_distribution(rows.values())
    denom = sum(states.values())
    mean = Fraction(sum(n * w for n, w in states.items()), denom)
    require(mean == Fraction(totals["coin"]), "incorrect expectation")
    require((min(states), max(states)) == (totals["low"], totals["high"]), "incorrect support")
    # Weighted differences are computed separately before averaging.
    deltas = {
        p: (r["a_last"]["finishes"] - r["first"], r["b_last"]["finishes"] - r["first"], 0) for p, r in rows.items()
    }
    margins = {}
    for unit, index in groups.items():
        a, b, _ = weighted(deltas, index)
        margins[unit] = str((a + b) / 2)
    require(Fraction(margins["pair"]) == 50 * (mean - totals["first"]) / len(rows), "incorrect weighting")
    return dict(
        paths=str(denom),
        mass={str(k): str(v) for k, v in sorted(states.items())},
        minus_first_pp=margins,
        fraction_above_first=str(Fraction(sum(w for k, w in states.items() if k > totals["first"]), denom)),
        fraction_reaching_probe=str(
            Fraction(sum(w for k, w in states.items() if k >= totals["probe_last"]["finishes"]), denom)
        ),
        expected_steps={k: str(Fraction(totals["a_last"][k] + totals["b_last"][k], 2)) for k in ("steps", "replay")},
    )


def summarize(pairs, prefixes):
    result = s.totals({k: r[k] for k in (*RULES, "low", "high", "first", "last")} for r in pairs.values())
    status = s.totals(comparisons(r) for r in pairs.values())
    flips = {
        p: (
            r["probe_last"]["finishes"] - r["fast_last"]["finishes"],
            r["probe_last"]["finishes"] - r["own"]["finishes"],
            r["probe_last"]["finishes"] - r["first"],
        )
        for p, r in pairs.items()
    }
    groups = {
        "pair": {p: p for p in pairs},
        "track": {p: p[0] for p in pairs},
        "prefix": {p: prefixes[p] for p in pairs},
    }
    w = {
        k: dict(zip(("fast", "own", "first"), map(str, weighted(flips, grp)), strict=True)) for k, grp in groups.items()
    }
    fast, probe, own = [result[k]["finishes"] for k in ("fast_last", "probe_last", "own")]
    require(probe - fast == status["switch_gain"] - status["switch_loss"], "pair gains")
    require(probe - own == status["add"] - status["drop"], "new exact gains")
    require(fast - own == status["fast_add"] - status["fast_drop"], "fast exact gains")
    require(status["win"] + status["tie"] + status["loss"] == len(pairs), "pair counts")
    require(status["win"] + status["loss"] <= status["different"], "unchanged donor")
    result.update(n=2 * len(pairs), comparisons=status, probe_minus_pp=w)
    result["coin"] = str(Fraction(result["low"] + result["high"], 2))
    result["coin_detail"] = coin_report(pairs, result, groups)
    return result


def distinct(pairs):
    data = s.ledger("recovery")
    ids = {p: [data[*p, "standard", "own", 8000, g]["row"]["guide_sha256"] for g in s.GUIDES] for p in pairs}
    require(all(len(set(h)) == 3 or h[0] == h[1] != h[2] for h in ids.values()), "unexpected guide coincidence")
    keys = {p for p, h in ids.items() if len(set(h)) == 3}
    require(len(keys) == 22, "wrong distinct guide count")
    return keys


def evaluate(name, guide, v, trial_data, crosscheck=True):
    inputs, metrics = trial_data
    require(inputs.keys() == v.keys() == metrics["pairs"].keys(), "incomplete pairing")
    rows = {p: decide(pair, metrics["pairs"][p], v[p]) for p, pair in inputs.items()}
    if crosscheck:
        import acg_ending_audit as audit

        other = audit.verify(name, guide)["pairs"]
        require(other.keys() == rows.keys(), "independent keys")
        for p, r in rows.items():
            for k in ("probe", "fast", "low", "high", "first", "last", *RULES):
                require(r[k] == other[p][k], f"independent mismatch {name} {guide} {p} {k}")
    groups = openings(name)
    summary = dict(all=summarize(rows, groups))
    by_track = {
        t: summarize({p: r for p, r in rows.items() if p[0] == t}, groups) for t in sorted({p[0] for p in rows})
    }
    keep = distinct(rows) if name == "new" else set()
    if keep:
        summary["distinct"] = summarize({p: r for p, r in rows.items() if p in keep}, groups)
    return rows, summary, by_track, keep


def decisions():
    require(sha(choices.SELECTION) == SELECTION_SHA, "different selection")
    data = choices.verify()
    return {k: {tuple(r["pair"]): r for r in data[j]} for k, j in (("old", "original"), ("new", "additional"))}


def cases(title, g, rows, keep):
    for p, r in rows.items():
        yield dict(
            panel=title,
            guide=g,
            track=p[0],
            seed=p[1] if len(p) == 3 else None,
            worker=p[2] if len(p) == 3 else None,
            replicate=p[1] if len(p) == 2 else None,
            distinct=int(p in keep) if title == "Nine" else None,
            **{k: val for k, val in r.items() if k not in RULES},
            **{k + "_" + stat: count for k in RULES for stat, count in r[k].items()},
            **comparisons(r),
        )


def tables(title, g, groups, tracks, t):
    for group, r in groups.items():
        tag = title if group == "all" else "Diff"
        a, b, c, d, e = [r[k]["finishes"] for k in RULES]
        t["ending-results"].append(
            (
                tag,
                GUIDE[g],
                r["n"],
                a,
                b,
                c,
                f"{float(Fraction(r['coin'])):g}",
                d,
                e,
                r["low"],
                r["high"],
                r["first"],
                r["last"],
            )
        )
    if g != "source":
        return
    for track, r in [*tracks.items(), ("all", groups["all"])]:
        tag = label(track) if track != "all" else "All"
        c = r["comparisons"]
        t["ending-tracks"].append(
            (
                title,
                tag,
                r["n"],
                r["own"]["finishes"],
                r["fast_last"]["finishes"],
                r["probe_last"]["finishes"],
                *(c[k] for k in ("different", "win", "tie", "loss", "add", "drop")),
            )
        )
    for key, rule in zip(RULES, TITLES, strict=True):
        d = groups["all"][key]
        work = (d["steps"], d["probes"], d["replay"])
        t["ending-cost"].append(
            (
                title,
                rule,
                *(d[k] for k in ("finishes", "better", "tied", "slower", "failed", "gain_ms")),
                *(f"{v / 1e6:.2f}" for v in (*work, sum(work))),
            )
        )


def article(t, summary):
    lines = [
        "# Choosing a common ending before replanning",
        "These are paired exploratory comparisons on previously inspected layouts. "
        "The [plan](ending-plan.md) and 176 decisions were fixed before calculating Probe's results. "
        "The original outcomes on both panels were already known. All guides reuse exactly the same decisions.",
        "## Attempts and bounds",
        "Keep both first blocks own. Choose a common ending from Standard (A), Once (B), the faster saved lap "
        "(Fast), or the donor whose ending led to a smaller starting-lap score on the other opening (Probe). "
        "The last two choices use only information available before replanning. Own keeps both whole windows. "
        "N counts receivers. Low and High select the worse or better common ending in hindsight with own first "
        "blocks. First and Last each maximise finishes with only the named block held common. "
        "Diff includes only the 22 pairs with all guides distinct.",
        "The fixed A, fixed B and fair-coin baselines were added during review. The coin selects a single ending "
        "with equal probability per pair. Its exact expected count is half of A plus B, also half of Own plus "
        "borrowing late on both receivers. This calculation needs no sampling.",
        md_table(HEAD["ending-results"], t["ending-results"], 2),
        "## Starting guide by track",
        "Diff counts pairs with a changed donor. Win, Tie and Loss compare the number of Probe and Fast finishes "
        "in each pair. Add and Drop count finishes gained and lost against Own. Only one receiver changes against Own.",
        md_table(HEAD["ending-tracks"], t["ending-tracks"], 2),
    ]
    for panel in ("Five", "Nine"):
        r = summary[panel]["source"]["all"]
        x = r["comparisons"]
        diffs = [float(Fraction(v["fast"])) for v in r["probe_minus_pp"].values()]
        lines.append(
            f"{panel} tracks. Probe gained {x['switch_gain']} and lost {x['switch_loss']} finishes on net-winning "
            f"and net-losing pairs respectively against Fast. There were {x['score_ties']} score ties. "
            f"Weighting pairs, tracks and distinct track-specific Standard prefixes equally in turn, "
            f"Probe minus Fast was {diffs[0]:+.2f}, {diffs[1]:+.2f} and {diffs[2]:+.2f} percentage points. "
            f"Against Own, Fast gained {x['fast_add']} finishes and lost {x['fast_drop']}."
        )
        coin = r["coin_detail"]
        gaps = [float(Fraction(q)) for q in coin["minus_first_pp"].values()]
        above = 100 * float(Fraction(coin["fraction_above_first"]))
        reach = 100 * float(Fraction(coin["fraction_reaching_probe"]))
        lines.append(
            f"Coin minus First under those same weights was {gaps[0]:+.2f}, {gaps[1]:+.2f} and {gaps[2]:+.2f} points. "
            f"An independent fair choice per pair would exceed First on {above:.4f}% of configurations "
            f"and reach or exceed Probe on {reach:.2f}%. "
            "These fractions describe policy randomness on fixed outcomes, without a model of independent tracks."
        )
    lines.extend(
        [
            "## Cost and retention under the starting guide",
            "All work columns count millions of simulator steps. Search includes traces, playback and replanning "
            "on both selected branches. Test charges both probes again from zero, reusing the starting trace. "
            "Check charges T + 3F per finish at F. Round each total separately. Charges omit obtaining saved laps, "
            "hidden verifier work and computing alternatives for the analysis. No equal-work comparison is implied.",
            "Better, Equal and Slower refer to the receiver's saved time. Gain sums only positive improvements "
            "in milliseconds. Retaining a better original leaves a valid finish even when an attempt fails.",
            md_table(HEAD["ending-cost"], t["ending-cost"], 2),
            "See the machine-readable summary for all track, guide and time comparisons. "
            "The decision file holds the two unrounded scores and saved times, separately from the outcome file. "
            "These results measure attempts under a common-ending requirement. They do not demonstrate an improved "
            "editing algorithm for unrestricted use.",
        ]
    )
    return "\n\n".join(lines) + "\n"


def main_row(tag, scope, result):
    return [
        tag,
        result["n"],
        scope["none"],
        scope["both"],
        result["first"],
        result["last"],
        result["own"]["finishes"],
        f"{float(Fraction(result['coin'])):g}",
        result["fast_last"]["finishes"],
        result["probe_last"]["finishes"],
    ]


def main_table(extra=()):
    v, body = decisions(), []
    for key, title in (("old", "Five"), ("new", "Nine")):
        trial = s.evaluate(key)
        _, summary, _, _ = evaluate(key, "source", v[key], trial)
        body.append(main_row(title, trial[1]["totals"], summary["all"]))
    table = tex_table(
        "lrrrrrrrrr",
        ["Set", "$N$", "Free", "Both", "First", "Last", "Own", "Coin", "Fast", "Probe"],
        [*body, *extra],
        small=True,
    )
    tiers = (
        r"& & \multicolumn{4}{c}{Best with hindsight}"
        r" & \multicolumn{4}{c}{Usable before search} \\"
        "\n"
        r"\cmidrule(lr){3-6}\cmidrule(lr){7-10}"
        "\n"
    )
    require(table.count("Set & $N$") == 1, "wrong table header")
    return table.replace("Set & $N$", tiers + "Set & $N$")


def generate():
    v = decisions()
    comparisons = [("old", "source", s.evaluate("old")), ("new", "source", s.evaluate("new"))]
    comparisons.extend(("new", g, data) for g, data in zip(s.RECEIVERS, s.alternatives(), strict=True))
    t = {k: [] for k in HEAD}
    summary, csv = dict(Five={}, Nine={}), []
    for panel, g, data in comparisons:
        title = "Five" if panel == "old" else "Nine"
        rows, groups, tracks, keep = evaluate(panel, g, v[panel], data)
        csv.extend(cases(title, g, rows, keep))
        summary[title][g] = dict(**groups, tracks=tracks)
        tables(title, g, groups, tracks, t)
    require(len(csv) == 284, "missing rows")
    doc = dict(selection_sha256=SELECTION_SHA, **summary)
    files = {
        TEX / "ending-main.tex": main_table(),
        FOLDER / "ending-summary.json": json_text(doc),
        FOLDER / "ending-cases.csv": csv_text(csv),
        DOC / "layouts/ending-report.md": article(t, summary),
    }
    for k, h in HEAD.items():
        files[TEX / (k + ".tex")] = tex_table("ll" + "r" * (len(h) - 2), h, t[k], small=True)
    return files, summary


def verify(write=False):
    files, data = generate()
    emit(files, write)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    for panel, groups in verify(parser.parse_args().write).items():
        for guide, r in groups.items():
            print(panel, guide, "Own, A, B, Fast, Probe", *(r["all"][rule]["finishes"] for rule in RULES))
