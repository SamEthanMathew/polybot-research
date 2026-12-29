"""Measurements for the matched Nine and Fresh four-position comparisons.

The Nine menu and swap comparisons are exploratory. Only the Fresh tests have
a prior direction. All predicted counts use whole pairs with equal weights.
"""

import argparse
from fractions import Fraction

import acg_fast_segments_audit as added
import acg_keep as calc
import acg_segments_report as show
import acg_segments_results as grid
from acg_report_io import DOC, OUT, TEX, csv_text, emit, json_text, label, md_table, require, sha, tex_table

FOLDER = {"Nine": "layouts", "Fresh": "fast"}
NAMES = {
    "original": "Coarse",
    "intersection": "Both own",
    "all": "Full",
    "keep1": "Keep 1",
    "keep2": "Keep 2",
    "fast": "Fast",
    "retry1": "Retry 1",
    "retry2": "Retry 2",
}
HEAD = {
    "keep-search": ("Set", "Windows", "Trials", "Joint", "Fin", "Added", "Miss", "Steps", "Share"),
    "keep-reciprocal": ("Set", "Rule", "Trials", "Fin", "Joint", "Exits", "Play", "Borrow", "Steps"),
    "keep-sensitivity": ("Set", "Test", "Win", "Tie", "Loss", "Pairs", "Tracks", "Prefixes", "Low", "High"),
    "keep-layouts": ("Track", "N", "Base", "K1", "K2", "All", "A1", "A2", "Fast", "R1", "R2"),
    "keep-toggle": ("Set", "Pos", "Both", "Own", "Other", "Fail", "Gap", "Equal", "Win", "Tie", "Loss"),
    "keep-restrictions": ("Set", "Share", "Joint", "Fin", "Pairs", "Tracks", "Prefixes", "Fast", "Two"),
    "keep-actual": ("Set", "Trials", "Fin", "Exits", "Late", "Search", "Checks", "Total"),
    "keep-map": ("Set", "Free", "Full", "Conflict", "1", "2", "3", "4", "Any", "Short"),
}


def pct(v):
    return f"{float(Fraction(v)) * 100:.1f}"


def saved_tables(name, info, expanded):
    t = {k: [] for k in HEAD}
    full = info["menus"]["all"]
    for k in calc.MENUS:
        r = info["menus"][k]
        gain = info["improved"].get(k, {}).get("additional", "--")
        t["keep-search"].append(
            [
                name,
                NAMES[k],
                r["cells"],
                r["two"],
                r["finishes"],
                gain,
                full["two"] - r["two"],
                show.million(r["charged"]),
                pct(Fraction(r["charged"], full["charged"])),
            ]
        )
    for k in calc.RULES:
        r = info["rules"][k]
        t["keep-reciprocal"].append(
            [
                name,
                NAMES[k],
                r["cells"],
                r["finishes"],
                r["two"],
                r["exits"],
                f"{r['played'] / 1000:.2f}",
                f"{r['borrowed'] / 1000:.2f}",
                show.million(r["charged"]),
            ]
        )
    for panel, sets in [(name, info["matched"]), *([("New", info["unseen"]["metrics"])] if info["unseen"] else [])]:
        for k, m in sets.items():
            t["keep-sensitivity"].append(
                [
                    panel,
                    "Menu" if k == "menus" else "Swap",
                    m["win"],
                    m["tie"],
                    m["loss"],
                    *(pct(m["weights"][u]) for u in calc.WEIGHTS),
                    m["low"],
                    m["high"],
                ]
            )
    tracks = dict(info["tracks"])
    tracks["all"] = info
    if info["unseen"]:
        tracks["new"] = info["unseen"]
    for code, r in tracks.items():
        t["keep-layouts"].append(
            [
                label(code) if "-" in code else code.title(),
                r["n"],
                *(r["menus"][k]["two"] for k in ("intersection", "keep1", "keep2", "all")),
                *(r["rules"][k]["finishes"] for k in ("keep1", "keep2", "fast", "retry1", "retry2")),
            ]
        )
    for k, z in info["toggles"].items():
        m = z["effect"]
        t["keep-toggle"].append(
            [
                name,
                k,
                z["both"],
                z["own"],
                z["other"],
                z["neither"],
                pct(m["weights"]["pairs"]),
                pct(m["weights"]["prefixes"]),
                m["win"],
                m["tie"],
                m["loss"],
            ]
        )
    for subset in grid.SIX:
        r = expanded["masks"][subset]
        t["keep-restrictions"].append(
            [
                name,
                subset,
                r["joint"],
                r["finishes"],
                *(pct(expanded["weights"][subset][u]) for u in calc.WEIGHTS),
                r["fast"],
                r["fast_both"],
            ]
        )
    for k in ("Earlier", "Added"):
        r = expanded["work"][k]
        t["keep-actual"].append(
            [
                name + " " + k.lower(),
                r["jobs"],
                r["finishes"],
                r["early"],
                r["late_crossings"],
                *(show.million(r[z]) for z in ("ticks", "replay", "charged")),
            ]
        )
    pos = expanded["positions"]
    free = pos["feasible"]
    whole = pos["distance"]["0"]
    t["keep-map"].append(
        [
            name,
            free,
            whole,
            free - whole,
            *(pos["occurrences"][s] for s in grid.SLOTS),
            pos["no_mandatory_conflict"],
            pos["impossible"],
        ]
    )
    return t


def caption_tables(groups):
    files = {}
    for key, fields in HEAD.items():
        panels = ["Fresh"] if key == "keep-layouts" else list(FOLDER)
        rows = [r for p in panels for r in groups[p][key]]
        left = 2 if key in ("keep-search", "keep-reciprocal", "keep-sensitivity") else 1
        files[TEX / (key + ".tex")] = tex_table("l" * left + "r" * (len(fields) - left), fields, rows, small=True)
    return files


def groups_table(study):
    m = study["masks"]
    old = study["expanded"]
    return [
        [k or "Free", old[k]["previous"], m[k]["joint"], old[k]["original"], m[k]["finishes"]] for k in grid.EARLIER
    ]


def format_omit(summary):
    by = summary["matched"]
    a, b = by["menus"], by["rules"]
    return [[label(t), a["omit"][t], b["omit"][t]] for t in sorted(a["omit"])]


def outcome(m):
    return "passed" if m["total"] > 0 else "failed"


def summary_text(name, info, sections, t):
    earlier = name == "Nine"
    n = info["n"]
    a, b = info["matched"]["menus"], info["matched"]["rules"]
    x, y = info["menus"], info["rules"]
    pair = info["receivers"]
    f = info["collisions"]
    u = sections["positions"]
    flow = sections["expanded"]
    mode = "Exploratory comparison on Nine" if earlier else "Predictions on unmeasured windows on Fresh"
    exposure = (
        "We made both comparisons after seeing the complete [Nine grid](segments-report.md).\n"
        "They motivated the [later predictions on Fresh](../fast/segments-plan.md)."
        if earlier
        else "We knew the four original assignments on both openings on Fresh and all results on Nine.\n"
        "The [plan](segments-plan.md) preceded the twelve additional windows on each opening on Fresh.\n"
        "A tie fails either prediction. These are the same selected pairs and original search draws.\n\n"
        f"The primary prediction **{outcome(a)}**. The secondary prediction **{outcome(b)}**."
    )

    def table(key):
        return md_table(HEAD[key], t[key])

    fresh_only = ""
    if not earlier:
        v = info["unseen"]
        fresh_only = (
            "New is the subset of 12 pairs where neither opening appeared on Five or Nine. "
            "Their tracks were still familiar. "
            f"The menus kept both on {v['menus']['keep1']['two']} and {v['menus']['keep2']['two']} pairs, "
            f"and the two swap assignments gave {v['rules']['keep1']['finishes']} "
            f"and {v['rules']['keep2']['finishes']} individual finishes.\n\n"
        )
    sides = [[k, info["changes"]["own"][k], info["changes"]["crossed"][k]] for k in grid.SLOTS]
    return f"""# {mode}

{exposure}

## Two equally sized searches

Require agreement in the last two of four two-second positions. Either lap can supply either shared
position. In Keep 1 each car must use its own position 1. In Keep 2 each must use its own position 2.
Each menu includes the same two previously measured windows on each opening. Their intersection
(Both own) keeps both initial positions own and allows all four endings. Coarse is AAAA, AABB, BBAA
and BBBB. Full tests all 16 per opening.

{table("keep-search")}

Joint gives pairs where both can finish out of {n}. Fin counts the maximum individual finishes out
of {2 * n}. Added counts joint successes beyond Both own. Miss counts those lost relative to Full.
Steps are millions of charged simulator steps across every trial in a menu. Share is the percentage
of Full's steps. We count each scheduled opening and window once, including early exits. These
are sums over recorded trials, with no stopping after a success. They exclude the cost of getting
the two solutions and the internal steps of the game verifier.

Keep 1 permitted two finishes on {x["keep1"]["two"]} pairs, against {x["keep2"]["two"]} for Keep 2.
It gained {a["win"]}, tied on {a["tie"]} and lost {a["loss"]}. The full menu permitted both on
{x["all"]["two"]}. A witness for each maximum is in keep-menus.csv.

## Matched assignments with a fixed ending

Take F from the faster saved solution, A on a tie. Use ABFF on A and BAFF on B (Keep 1).
Swap these same two sequences for Keep 2. Fast instead gives each opening its own first half.
Retry 1 and Retry 2 retain all Fast successes and try the indicated assignment only for each
failure. All rules keep the same ending FF. No extra search stream is used.

{table("keep-reciprocal")}

Fin counts individual finishes and Joint counts pairs finishing both. Exits counts trials ending
before all eight scheduled seconds elapsed. Play and Borrow give seconds of playback and seconds
with a different supplier. Steps include direct checks. A recovery after Fast counts both trials.
The tests with fixed sequences have no hindsight about search outcomes. Each unused alternative
is costed only for the rule that tries it.

The two swap assignments yielded {y["keep1"]["finishes"]} versus {y["keep2"]["finishes"]} finishes.
Among {2 * n} receivers the paired counts were {pair["both"]} both, {pair["only1"]} only Keep 1,
{pair["only2"]} only Keep 2 and {pair["neither"]} neither. Keep 1 minus Keep 2 per pair gave
{", ".join(f"{k} ({v})" for k, v in info["deltas"].items())}, with frequencies in parentheses.
The retries added {y["retry1"]["finishes"] - y["fast"]["finishes"]} and
{y["retry2"]["finishes"] - y["fast"]["finishes"]} individual finishes over Fast.

## Dependence on repeated openings

{table("keep-sensitivity")}

Win, Tie and Loss compare Keep 1 to Keep 2 within a pair. Menu counts feasibility of two
finishes and Swap counts individual successes. The next three columns give the difference in
percentage points with equal pair, track or Standard opening weights. Low and High sum the
minimum and maximum count differences in each group of identical Standard prefixes. They
are attainable extremes over one representative per group. The two rows use different units.

{fresh_only}{table("keep-layouts")}

N counts pairs. Base, K1, K2 and All give joint successes for Both own, Keep 1, Keep 2 and
Full. A1 and A2 then give individual successes with the two fixed reciprocal assignments.
R1 and R2 include the second attempt after a failed Fast trial.

{md_table(("Omitted", "Menu", "Swap"), format_omit(info))}

Omit each represented track in turn and sum the remaining differences in counts.
These summaries describe repeated uses of the same attempts and histories.

## Where the two openings can agree

{table("keep-restrictions")}

Share gives the two required common positions. Joint gives pairs with two finishes, Fin the
individual maximum across {2 * n} openings. The next three entries give Joint as a percentage
under the three weightings above. Fast and Two give individual and joint successes when the
faster saved lap supplies both shared positions and the other positions stay own.

{md_table(("Share", "Joint 4", "Joint 16", "Fin 4", "Fin 16"), groups_table(sections))}

The columns compare four coarse windows and 16 windows per opening. Free leaves all positions
unrestricted and 1234 requires a whole common window. Of {flow[""]["current"]} feasible pairs
{flow["1234"]["current"]} can share a complete window. The distribution of the number of common
windows working on both openings, as count (frequency), is
{", ".join(f"{k} ({v})" for k, v in info["common"].items())}.

{table("keep-map")}

Full here means an entire common window. Conflict is Free minus Full. A position is mandatory
if every successful joint assignment differs there. The four position counts overlap. Any counts
conflicts without a mandatory position. Short lacks two individual successes. The direction of
each mandatory difference appears below. Own means A needed A and B needed B. Crossed reverses this.

{md_table(("Position", "Own", "Crossed"), sides)}

## Changing one position at a time

{table("keep-toggle")}

For each position change just the supplier, holding the other three positions and receiving
opening fixed. There are {16 * n} matched comparisons per position. Both, Own only, Other only
and Fail count comparisons. Gap gives the finish-rate difference in percentage points,
Equal weights Standard prefixes equally. The last three columns count pairs according to
the sign of the sum over the 16 comparisons. Earlier changes can propagate for longer.
The same attempt enters several contrasts.

## Inputs and work

{table("keep-actual")}

Each row includes both openings. Exits counts playback deadline exits and Late counts individual
late crossings on recorded finishes. Search includes traces, fixed playback and search, Checks
adds the starting time plus three times the finish time for each finish. The last three columns
are in millions of simulator steps. The two extra verification runtimes are separate.

The number of distinct planned windows per pair (frequency) was
{", ".join(f"{k} ({v})" for k, v in sorted(u["distinct"].items(), key=lambda x: int(x[0])))}.
Among the {24 * n} additional cells, {f["anchor"]} shared a scheduled eight-second sequence
with an earlier cell on that opening and {f["history"]} shared an applied history at the end
of playback. For the {4 * n} cells in the reciprocal test those counts were {f["reciprocal"]}
and {f["recorded"]}. Coincidences are retained. The procedure checks for identical outcomes
on repeated histories.

The reduced [records and witnesses](../../../../results/research/acg-followup/{FOLDER[name]}/) are separate.
The script reconstructs the tests by grouping successes by ending. A second calculation using
bit masks compares every admissible pair of windows from the reduced CSV rows.
"""


def bundle(name, cases, rows, unseen=None, audit=None):
    info, maps, raw = calc.series(cases, rows, unseen)
    pairs, choices, examples, cells, work = raw
    overall = grid.compare(cases)
    # The Six comparison was a directional prediction only on Nine.
    overall["strict_34_lead"] = overall.pop("predicted_strict_lead")
    overall.update(grid.transitions(cases.values()), positions=grid.positions(cases.values()), work=work)
    path = OUT / FOLDER[name]
    files = {path / ("keep-" + key + ".csv"): csv_text(records) for key, records in maps.items()}
    if name == "Nine":
        require(audit is None and unseen is None, "unexpected second protocol for Nine")
        for key, value in (("pairs", pairs), ("choices", choices), ("minimal", examples), ("cells", cells)):
            require((path / ("segments-" + key + ".csv")).read_text() == csv_text(value), "Nine grid mismatch")
        article = "keep-report.md"
    else:
        require(name == "Fresh" and audit is not None and unseen, "no Fresh audit")
        for key in ("jobs", "finishes", "ticks", "replay", "charged", "late_crossings"):
            require(work["Added"][key] == audit[key], "worker accounting " + key)
        require(
            {int(k): n for k, n in overall["positions"]["distinct"].items()} == audit["distinct_windows_per_pair"],
            "distinct supplier counts",
        )
        require((work["Earlier"]["jobs"], work["Earlier"]["finishes"]) == (552, 179), "changed anchor totals")
        require(info["rules"]["fast"]["finishes"] == 88 and info["rules"]["fast"]["two"] == 22, "original Fast")
        require(info["menus"]["original"]["two"] == 31, "original Last")
        require(info["menus"]["original"]["finishes"] == 99, "old count changed")
        info["predicted"] = {k: outcome(m) == "passed" for k, m in info["matched"].items()}
        overall["checks"] = audit
        for key, value in (("pairs", pairs), ("choices", choices), ("minimal", examples), ("cells", cells)):
            files[path / ("segments-" + key + ".csv")] = csv_text(value)
        files[path / "segments-summary.json"] = json_text(overall)
        article = "segments-report.md"
    files[path / "keep-summary.json"] = json_text(info)
    tables = saved_tables(name, info, overall)
    files[DOC / FOLDER[name] / article] = summary_text(name, info, overall, tables)
    return files, info, tables


def generate(nine, fresh):
    old, x, a = bundle("Nine", *nine)
    new, y, b = bundle("Fresh", *fresh)
    return old | new | caption_tables({"Nine": a, "Fresh": b}), x, y


def verify(write=False):
    require(sha(added.PLAN_PATH) == added.PLAN, "changed trial plan")
    audit = added.verify()
    files, x, y = generate(calc.nine_inputs(), (*calc.fresh_inputs(), audit))
    emit(files, write)
    return x, y


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--earlier-only", action="store_true", help="Check just the closed exploratory Nine grid.")
    args = parser.parse_args()
    if args.earlier_only:
        files, earlier, _ = bundle("Nine", *calc.nine_inputs())
        emit(files, args.write)
        print("Nine: exploratory", earlier["matched"])
    else:
        earlier, later = verify(args.write)
        print("Fresh", later["predicted"], later["matched"])
