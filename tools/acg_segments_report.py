"""Check the predeclared Nine comparison and write reproducible tables."""

import argparse
from collections import Counter
from fractions import Fraction

import acg_segments_audit as audit
import acg_segments_results as study
from acg_report_io import DOC, OUT, TEX, csv_text, emit, json_text, label, md_table, require, sha, tex_table

DATA = OUT / "layouts"
PLAN = DOC / "layouts/segments-plan.md"
NAMES = ("Common", "Ending", "Neither", "Short")
HEAD = {
    "segments-six": ("Share", "Pairs", "Tracks", "Prefixes", "Win", "Tie", "Loss", "Fin", "Fast", "Two"),
    "segments-track": ("Track", "Pairs", *study.SIX),
    "segments-all": ("Share", "Choices", "Two", "Zero", "Joint", "Best", "Fast", "Joint fast", "Cost"),
    "segments-old": ("Share", "Fin 4", "Fin 16", "Joint 4", "Joint 16", "Gain"),
    "segments-flow": ("From", "N", "Common", "Either", "12 only", "34 only", "Neither", "Short"),
    "segments-diff": ("Differ", "Mandatory", "Minimal", "Shortest", "Sufficient"),
    "segments-work": ("Order", "N", "Fin", "Early", "Late", "Search", "Checks", "Total"),
    "segments-unique": ("Share", "Labelled", "Two", "Zero", "Distinct", "Two", "Zero"),
}


def display(s):
    return "None" if s == "" else s


def measures(cases, rows):
    cells, work = [], {}
    for w in study.WINDOWS:
        subtotal = Counter()
        for p, q in cases.items():
            for opening in "AB":
                r = rows[p][opening][w]
                f = r["finish_ms"]
                fee = study.cost(r["base_ms"], r)
                strict = r["late_crossings"]
                cell = dict(
                    track=p[0],
                    replicate=p[1],
                    opening=opening,
                    window=w,
                    original=int(w in study.ANCHORS),
                    distinct=q["distinct"],
                    base_ms=r["base_ms"],
                    played=r["handoff"]["frame"] - r["b"],
                    terminal=r["terminal"],
                    finish_ms=f,
                    late_crossings=strict,
                    **fee,
                    charged=fee["ticks"] + fee["replay"],
                )
                cells.append(cell)
                subtotal.update(
                    jobs=1,
                    finishes=int(f is not None),
                    early=int(r["terminal"] == "deadline"),
                    **fee,
                    charged=cell["charged"],
                    late_crossings=strict,
                )
        work[w] = dict(subtotal)
    for key, original in [("Earlier", True), ("Added", False)]:
        # Sum only the per-window fields, skipping the other subtotal.
        work[key] = {
            k: sum(work[w][k] for w in study.WINDOWS if (w in study.ANCHORS) == original) for k in work["AAAA"]
        }
    return cells, work


def export(cases):
    pairs, restrictions, examples = [], [], []
    for p, r in cases.items():
        ids = dict(track=p[0], replicate=p[1])
        pairs.append(
            dict(
                **ids,
                cut=r["prefix"][1],
                standard_prefix=r["prefix"][2],
                saved_a_ms=r["saved"][0],
                saved_b_ms=r["saved"][1],
                faster=r["faster"],
                group=r["group"],
                distinct=r["distinct"],
                identical=display(r["identical"]),
                **{"changes_" + k: n for k, n in zip(study.SLOTS, r["changes"], strict=True)},
                distance=r["distance"],
                mandatory=display(r["mandatory"]),
                minimal=" ".join(map(display, r["minimal"])),
            )
        )
        for s, v in r["masks"].items():
            a, b = v["witness"]
            fast = study.rule(r["faster"], s)
            restrictions.append(
                dict(
                    **ids,
                    share=display(s),
                    earlier=r["old"].get(s),
                    witness_a=a,
                    witness_b=b,
                    fast_a=fast[0],
                    fast_b=fast[1],
                    **{k: u for k, u in v.items() if k != "witness"},
                )
            )
        for s in r["minimal"]:
            keep = study.complement(s)
            a, b = r["masks"][keep]["witness"]
            examples.append(
                dict(
                    **ids,
                    differ=display(s),
                    share=display(keep),
                    window_a=a,
                    window_b=b,
                    shortest=int(len(s) == r["distance"]),
                )
            )
    return pairs, restrictions, examples


def percentage(x):
    return f"{100 * float(Fraction(x)):.1f}"


def million(x):
    return f"{x / 1e6:,.2f}"


def tables(summary):
    t = {k: [] for k in HEAD}
    for k in study.SIX:
        v, m, rates = (summary[g][k] for g in ("masks", "matched", "weights"))
        t["segments-six"].append(
            [
                k,
                v["joint"],
                percentage(rates["tracks"]),
                percentage(rates["prefixes"]),
                m["win"],
                m["tie"],
                m["loss"],
                v["finishes"],
                v["fast"],
                v["fast_both"],
            ]
        )
    for track, m in summary["tracks"].items():
        t["segments-track"].append([label(track), m[""]["n"], *(m[s]["joint"] for s in study.SIX)])
    t["segments-track"].append(["All", summary["masks"][""]["n"], *(summary["masks"][s]["joint"] for s in study.SIX)])
    for s in study.SHARED:
        v = summary["masks"][s]
        t["segments-all"].append(
            [
                display(s),
                v["choices"],
                v["two"],
                v["zero"],
                v["joint"],
                v["finishes"],
                v["fast"],
                v["fast_both"],
                million(v["charged"]),
            ]
        )
        t["segments-unique"].append(
            [
                display(s),
                *(v[k] for k in ("choices", "two", "zero", "distinct_choices", "distinct_two", "distinct_zero")),
            ]
        )
        pos = summary["positions"]
        other = summary["masks"][study.complement(s)]["joint"]
        t["segments-diff"].append(
            [display(s), *(pos[field].get(s, 0) for field in ("mandatory", "minimal", "shortest")), other]
        )
    for s in study.EARLIER:
        m = summary["expanded"][s]
        t["segments-old"].append([display(s), m["original"], m["now"], m["previous"], m["current"], m["gained"]])
    for name, key in zip(NAMES, study.GROUPS, strict=True):
        m = summary["transition"][key]
        t["segments-flow"].append([name, *(m[k] for k in ("n", "full", "both", "early", "late", "neither", "short"))])
    for order in (*study.WINDOWS, "Earlier", "Added"):
        n = summary["work"][order]
        t["segments-work"].append(
            [
                order,
                n["jobs"],
                n["finishes"],
                n["early"],
                n["late_crossings"],
                *(million(n[k]) for k in ("ticks", "replay", "charged")),
            ]
        )
    return t


def comparisons(cases, rows):
    """Post hoc orientation, representative choices, and the two closest comparisons."""
    own, crossed = Counter(), Counter()
    signatures, margins = Counter(), {}
    require(cases and cases.keys() == rows.keys(), "missing pair")
    for p, case in cases.items():
        m = case["masks"]
        feasible = {k: int(v["best"] == 2) for k, v in m.items()}
        signature = "".join(str(feasible[s]) for s in study.SIX)
        signatures[signature] += 1
        # Compare the least favourable way of leaving 1 free with the best way of sharing it.
        margins[p] = {k: feasible["34"] - feasible[k] for k in study.SIX}
        margins[p]["free1"] = min(feasible[s] for s in study.SIX if "1" not in s) - max(
            feasible[s] for s in study.SIX if "1" in s
        )
        for s in ("23", "234"):
            margins[p]["fast_" + s] = m["34"]["fast"] - m[s]["fast"]
        if not feasible[""]:
            continue
        for i, position in enumerate(study.SLOTS):
            choices = [{w[i] for w in study.WINDOWS if rows[p][o][w]["finish_ms"] is not None} for o in "AB"]
            require(all(choices), "missing successful windows")
            forced = choices[0].isdisjoint(choices[1])
            require(forced == (position in case["mandatory"]), "supplier projection mismatch")
            if forced:
                require(choices in ([{"A"}, {"B"}], [{"B"}, {"A"}]), "unknown orientation")
                (own if "A" in choices[0] else crossed)[position] += 1

    by_margin = {}
    for key in next(iter(margins.values())):
        track_totals = Counter()
        grouped = {}
        for p, r in cases.items():
            d = margins[p][key]
            require(d in (-1, 0, 1), "invalid pair difference")
            track_totals[p[0]] += d
            grouped.setdefault(r["prefix"], []).append(d)
        moves = Counter(row[key] for row in margins.values())
        total = sum(track_totals.values())
        require(moves[1] - moves[-1] == total, "wrong matched total")
        by_margin[key] = dict(
            wins=moves[1],
            losses=moves[-1],
            ties=moves[0],
            total=total,
            low=sum(min(g) for g in grouped.values()),
            high=sum(max(g) for g in grouped.values()),
            omit={track: total - contribution for track, contribution in track_totals.items()},
        )
    return dict(
        own={k: own[k] for k in study.SLOTS},
        crossed={k: crossed[k] for k in study.SLOTS},
        patterns=dict(signatures),
        margins=by_margin,
    )


def afterword(extra):
    """Values here depend on the original panels, with no additional simulation."""
    sides = [[k, extra["own"][k], extra["crossed"][k]] for k in study.SLOTS]
    comparison = []
    for k in (*study.SIX[:-1], "free1", "fast_23", "fast_234"):
        m = extra["margins"][k]
        omitted = m["omit"].values()
        comparison.append([k, m["wins"], m["ties"], m["losses"], m["low"], m["high"], min(omitted), max(omitted)])
    marks = [[key, extra["patterns"][key]] for key in sorted(extra["patterns"])]
    return "\n".join(
        [
            "## Descriptive checks after inspection",
            "",
            "The mandatory-position counts above were planned. We then checked their direction.",
            "At such a position either both openings need their own inputs, or both need the other's.",
            "",
            md_table(("Position", "Own", "Crossed"), sides),
            "",
            "A 1 marks a pair where both can finish under that restriction. The six digits are in order",
            "12, 13, 14, 23, 24 and 34. Each pair contributes once.",
            "",
            md_table(("Pattern", "Pairs"), marks),
            "",
            "The first five rows compare 34 with the indicated requirement. The free1 row compares",
            "the worst of 23, 24 and 34 on each pair against the best of 12, 13 and 14 on that pair.",
            "These six rows score the possibility of two finishes. For the two fast rows we compare",
            "individual finishes when using the faster lap under 34 with using it under 23 or 234.",
            "Only the recipient changes, so these differences are at most one in magnitude.",
            "",
            md_table(("Against", "Win", "Tie", "Loss", "Low", "High", "Omit low", "Omit high"), comparison),
            "",
            "Low and High sum the minimum and maximum within each of the 19 Standard prefix groups,",
            "covering all choices of one pair per group. Omit low and high omit one track at a time",
            "and retain all other pairs. The numerical summary gives every track omission separately.",
        ]
    )


def markdown(summary, tables):
    def table(key):
        k = "segments-" + key
        return md_table(HEAD[k], tables[k])

    data = summary["masks"]
    a = summary["checks"]
    late = data["34"]["joint"]
    mx = max(data[k]["joint"] for k in study.SIX if k != "34")
    strongest = " and ".join(k for k in study.SIX if k != "34" and data[k]["joint"] == mx)
    answer = "passed" if summary["predicted_strict_lead"] else "failed"
    pos = summary["positions"]
    flow = summary["transition"]
    tie = flow["ending"]["full"] + flow["unresolved"]["full"]
    counts = ", ".join(f"{n} with {k}" for k, n in sorted(pos["distinct"].items(), key=lambda x: int(x[0])))
    distance = ", ".join(f"{i} ({n})" for i, n in pos["distance"].items())
    forced = ", ".join(f"{k} ({n})" for k, n in pos["occurrences"].items())
    return "\n".join(
        [
            "# Where can the two openings agree?",
            "",
            f"The [prediction](segments-plan.md) **{answer}**. Requiring agreement at positions 3 and 4",
            f"allowed both openings to finish in {late} of 54 pairs. The largest count among the other",
            f"choices was {mx}, for {strongest}. A tie for first fails. The earlier four-window results",
            "on these same pairs were known before we ran the twelve additional windows per opening.",
            "",
            "## Six ways to share four seconds",
            "",
            "Positions 1 to 4 are consecutive two-second periods in the original eight seconds.",
            "For example, 13 requires the same suppliers at positions 1 and 3. At the other two",
            "positions the openings can choose independently. Each restriction allows 64 labelled",
            "joint assignments. All 32 opening and window combinations on a pair were measured.",
            "We kept every assignment including any that stopped before the scheduled handoff.",
            "",
            table("six"),
            "",
            "Pairs counts cases permitting two finishes. Tracks and Prefixes report this percentage",
            "with equal weight on each of nine tracks and 19 Standard prefixes respectively.",
            "Win, Tie and Loss compare 34 with the row on the same pairs. Fin counts the maximum",
            "individual finishes out of 108. Fast and Two count finishes and joint successes when",
            "both use the faster saved lap at the required positions and their own inputs elsewhere.",
            "Standard supplies a tie. The same choices at 12 and 34 were already measured.",
            "",
            table("track"),
            "",
            "Cells count pairs allowing two finishes under the required agreement. The same pair",
            "can contribute to several columns. The tracks, prefixes and columns are dependent.",
            "",
            "## What the extra choices changed",
            "",
            table("old"),
            "",
            "Fin and Joint count individual finishes and pairs that permit both. Columns 4 and 16",
            "refer to numbers of available windows per opening. Gain counts additional joint successes.",
            "The four older windows were AAAA, AABB, BBAA and BBBB in two-second notation.",
            "",
            table("flow"),
            "",
            f"A new common window solved {tie} of the 37 original conflicts. The rows separate pairs",
            "which originally permitted one window for both, only a common ending, neither half",
            "despite two individual successes, or too few successes even without agreement (Short).",
            "Read across for the new partition. Common takes precedence. Either then means each",
            "half can be shared separately but the entire window cannot. Neither still permits",
            "two finishes without either of these constraints.",
            "",
            "## How much must differ?",
            "",
            f"The minimum number of different positions and its frequency were {distance}.",
            f"On {pos['impossible']} pairs no choice finished both. Mandatory position counts were {forced}.",
            f"In {pos['no_mandatory_conflict']} pairs some position had to differ but none in particular.",
            "",
            table("diff"),
            "",
            "Among pairs allowing two finishes, Mandatory counts the exact set of positions where",
            "all successful joint choices differ. Minimal counts pairs in which the indicated set",
            "works and no proper subset works. Shortest counts those where its cardinality is also",
            "minimum. Sufficient counts cases allowing differences confined to these positions.",
            "For example, if one success differs only in 1 and another only in 23, both may be minimal",
            "even though only the first is shortest. Each pair can appear in multiple rows for the",
            "last three columns. None denotes the empty set.",
            "",
            "## All restrictions",
            "",
            table("all"),
            "",
            "Choices counts ordered joint assignments. Two and Zero count those finishing both and",
            "neither. Joint counts pairs permitting two finishes. Best counts the maximum individual",
            "finishes. Fast and Joint fast use the rule based on the faster saved lap. With no",
            "restrictions this rule is Own. Cost charges only those two choices per pair, in millions",
            "of steps including direct checks. Finding a hindsight optimum has no charge here.",
            "",
            "For each opening group its successful windows by their suppliers at shared positions.",
            "The groups represented on both openings permit two finishes. Multiply the two success",
            "counts in each group and sum to count choices finishing both. With a uniform choice each",
            "opening sees every window equally often, irrespective of the required agreement. A separate",
            "enumeration of all 256 assignments checked each optimum, count, witness and minimal set.",
            "",
            f"Pairs by number of distinct planned windows per opening were {counts}.",
            f"Across openings there were {a['same_window_pairs']} unordered pairs of labels with identical",
            f"planned controls and {a['same_stop_only_pairs']} further pairs with the same played history.",
            "Collapse equal supplier blocks to one representative at each position. Label multiplicity",
            "is constant within pair and restriction, so neither the best result nor the proportion of",
            "joint choices finishing both within a pair changes. Dividing pooled distinct counts can",
            "give pairs unequal weights and change the ranking. The prediction counts every pair once.",
            "",
            table("unique"),
            "",
            afterword(summary["post_hoc"]),
            "",
            "## Acquisition work",
            "",
            table("work"),
            "",
            "Each row includes both openings. Earlier and Added are subtotals. Early counts checkpoint",
            "exits during playback. Late counts individual checkpoint violations discovered on finishes.",
            "Search includes reference traces and playback. Checks adds T + 3F on each finish at F.",
            "The last three columns are in millions of steps. Game verifier internals are outside the meter.",
            "",
            f"Of the {a['jobs']:,} added trials {a['finishes']} finished. The total charge was {a['charged']:,}",
            f"of {a['reserve']:,} reserved steps. Late crossings totalled {a['late_crossings']}.",
            f"They affected {a['late_finishes']} of {a['finishes']} finishes. These results use only",
            "one fixed search stream per pair. The calculation does not estimate general game performance.",
            "",
            "The [reduced files](../../../../results/research/acg-followup/layouts/) include",
            "segments-cells.csv, segments-pairs.csv, segments-choices.csv, segments-minimal.csv and",
            "segments-summary.json. In the CSV files None means an empty set and a blank means",
            "unavailable. In the JSON summary the empty string represents an empty subset.",
            "",
        ]
    )


def generate(cases, rows, checks):
    cells, work = measures(cases, rows)
    for k in ("jobs", "finishes", "late_crossings", "ticks", "replay", "charged"):
        require(work["Added"][k] == checks[k], "independent audit and summary disagree on " + k)
    require(work["Earlier"]["jobs"] == 432 and work["Earlier"]["finishes"] == 185, "original acquisition")
    result = study.compare(cases)
    pos = study.positions(cases.values())
    require({int(k): v for k, v in pos["distinct"].items()} == checks["distinct_windows_per_pair"], "distinct windows")
    result.update(study.transitions(cases.values()), checks=checks, work=work, positions=pos)
    result["post_hoc"] = comparisons(cases, rows)
    t = tables(result)
    pairs, choices, witnesses = export(cases)
    files = {
        DATA / "segments-cells.csv": csv_text(cells),
        DATA / "segments-pairs.csv": csv_text(pairs),
        DATA / "segments-choices.csv": csv_text(choices),
        DATA / "segments-minimal.csv": csv_text(witnesses),
        DATA / "segments-summary.json": json_text(result),
        PLAN.with_name("segments-report.md"): markdown(result, t),
    }
    for k, vals in t.items():
        fields = HEAD[k]
        files[TEX / (k + ".tex")] = tex_table("l" + "r" * (len(fields) - 1), fields, vals, small=True)
    return files, result


def verify(write=False):
    require(sha(PLAN) == audit.PLAN, "changed four-block plan")
    checked = audit.verify()
    pairs, rows = study.inputs()
    files, result = generate(study.calculate(pairs, rows), rows, checked)
    emit(files, write)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    stats = verify(p.parse_args().write)
    print({s: stats["masks"][s]["joint"] for s in study.SIX})
    print("Passed the strict prediction?", stats["predicted_strict_lead"])
