"""Generate the numerical reading copy. All counts and table cells come from reduced records."""

import argparse
import csv
import os
import re
import subprocess
import tempfile
from collections import Counter
from pathlib import Path
from statistics import median

if __package__:
    from . import acg_exchange as x
    from . import acg_exchange_review_support as extra
    from .acg_exchange_extensions import STAGES
else:
    import acg_exchange as x
    import acg_exchange_review_support as extra
    from acg_exchange_extensions import STAGES

DOC = x.release.PLAN.parent
OUT = x.OUT
s = x.s
TRACKS = (*s.DEV, "all")


def name(t):
    return t.replace("-", "~").title()


def vs(a, b):
    return f"{a}/{b}"


def wtl(row):
    return "/".join(str(row[k]) for k in ("wins", "ties", "losses"))


def off(n):
    return f"{n:.1f}" if n >= 0 else f"$-{abs(n):.1f}$"


def data(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def macro(title, headers, values):
    n = len(headers)
    lines = [
        "\\newcommand{\\" + title + "}{%",
        r"\begingroup\small",
        r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}l" + "r" * (n - 1) + r"@{}}",
        r"\toprule",
        " & ".join(headers) + r" \\",
        r"\midrule",
    ]
    for row in values:
        if row is None:
            lines.append(r"\midrule")
            continue
        assert len(row) == n, (title, row)
        cells = [f"${v}$" if re.fullmatch(r"-\d+(\.\d+)?", str(v)) else str(v) for v in row]
        lines.append(" & ".join(cells) + r" \\")
    return "\n".join([*lines, r"\bottomrule", r"\end{tabular*}\par\endgroup}", ""])


def opening():
    pairs, arms = x.release.source()
    # Count the controls actually used. Partner-specific assignments can share prefixes.
    trials = [
        (track, pair["b"], z)
        for track in s.DEV
        for pair in s.read(OUT / f"late-{track}.json")["results"]
        for z in pair["stages"][0]["trials"]
    ]
    for own, expect in [(False, 244), (True, 227)]:
        games = [(t, b, z["digest"]) for t, b, z in trials if (z["receiver"] == z["donor"]) == own]
        assert len(games) == len(pairs) * 2 == 244
        assert len(set(games)) == expect
    rows = []
    for t in TRACKS:
        selected = [k for k in pairs if t in ("all", k[0])]
        arm = [r for k, r in arms.items() if t in ("all", k[0])]
        both = len(selected)
        only = [sum(x.outcome(r) for r in arm if r["scheme"] == j) - both for j in x.ARMS]
        n = len(arm) // 2
        none = n - both - sum(only)
        if t == "all":
            rows.append(None)
        rows.append(
            [
                name(t),
                "---" if t == "all" else f"{arm[0]['base_ms'] / 1000:.3f}",
                n,
                both,
                *only,
                none,
                f"{100 * median(pairs[k]['position'] for k in selected):.2f}",
                f"{median(pairs[k]['heading'] for k in selected):.3f}",
            ]
        )
    return macro(
        "openingTable", ["Track", "$T$ (s)", "Pairs", "Both", "A only", "B only", "Neither", "cm", "Degrees"], rows
    )


def late():
    d = s.read(OUT / "late_summary.json")
    rows = []
    for t in TRACKS:
        if t == "all":
            rows.append(None)
        values = [d[t][stage] for stage in STAGES]
        cells = []
        for r in values:
            assert r["changed"] == r["n"] and r["changed_finishes"] == r["finishes"]
            a, b = (r["by_receiver"][arm]["finishes"] for arm in x.ARMS)
            assert a + b == r["finishes"]
            cells.append(f"{a + b} ({a}+{b})")
        rows.append([name(t), values[0]["n"], *cells])
    text = macro("cutsTable", ["Track", "$n$", "Opening", "8 s left", "3 s left", "1 s left"], rows)
    measures, counts = [], []
    for k, h in zip(STAGES, ["Opening", "8 s left", "3 s left", "1 s left"], strict=True):
        r = d["all"][k]
        a, _, b = r["remaining_ms"]
        measures.append(
            [
                h,
                f"{r['distance_m']['median'] * 100:.2f}",
                *[f"{r[v]['median']:.3f}" for v in ("heading_deg", "speed_mps")],
                r["near"],
                r["same_checkpoint"],
                f"{a / 1000:.3f}--{b / 1000:.3f}",
            ]
        )
        counts.append(
            [
                h,
                *[r["pair_counts"][i] for i in ("0", "1", "2")],
                r["first_change_ms"],
                r["equal_time"],
                r["changed_faster"],
                r["changed_gains"],
            ]
        )
    return (
        text
        + macro("geometryTable", ["Cut", "cm", "Degrees", "m/s", "Near", "Same CP", "Time left (s)"], measures)
        + macro("latePairTable", ["Cut", "None", "One", "Both", "Delay (ms)", "Tied", "Faster", "A gain"], counts)
    )


def release():
    d = s.read(OUT / "release_summary.json")
    rows = []
    for h, arm in [(0, "immediate"), *((h, a) for h in x.DURATIONS for a in ("own", "exchange"))]:
        r = d["cells"][f"{arm}_{h}"]
        assert r["finish"] + r["by_deadline"] + r["no_candidate"] + r["limit"] == 244
        label = {"immediate": "Immediate", "own": f"{h} s own", "exchange": f"{h} s other"}[arm]
        rows.append(
            [
                label,
                r["finish"],
                r["by_deadline"],
                r["no_candidate"],
                r["limit"],
                r["improvements"],
                r["sum_ms"],
                round(r["steps"] / 1e6),
            ]
        )
    text = macro("releaseTable", ["Use", "Finished", "Early", "Empty", "Limit", "Gains", "Saved ms", "Steps"], rows)

    def counts(r):
        return [r[k] for k in ("both", "first_only", "second_only", "neither")]

    rows = []
    for h, name_h in [("1", "1 s"), ("1", "1 s changed"), ("3", "3 s"), ("8", "8 s")]:
        r = d["changed_only" if "changed" in name_h else "overall"][h]
        rows.append([name_h, r["n"], *counts(r), off(r["difference_pp"])])
    text += macro("binaryTable", ["Interval", "Cases", "Both", "Own only", "Other only", "Neither", "Gap (pp)"], rows)
    effects = []
    groups = [(name(t), d["by_track"][t]) for t in s.DEV] + [
        ("A receives", d["by_receiver"]["standard"]),
        ("B receives", d["by_receiver"]["once"]),
        ("All", d["overall"]),
    ]
    for label, row in groups:
        if label in ("A receives", "All"):
            effects.append(None)
        effects.append(
            [
                label,
                row["3"]["n"],
                *[vs(row[h]["first"], row[h]["second"]) for h in ["3", "8"]],
                *[off(row[h]["difference_pp"]) for h in ["1", "3", "8"]],
                off(row["change_pp"]),
            ]
        )
    text += macro("effectTable", ["Group", "Cases", "3 s", "8 s", "$D(1)$", "$D(3)$", "$D(8)$", "Change"], effects)
    weights = []
    for t, r in d["omit_track"].items():
        weights.append(["Omit " + name(t), *[off(r[h]["difference_pp"]) for h in ["1", "3", "8"]], off(r["change_pp"])])
    q = d["equal_track"]
    weights.append(["Equal tracks", *[off(q[h]) for h in ["1", "3", "8"]], off(q["change_pp"])])
    weights.extend(
        [
            None,
            [
                "Label interval",
                "---",
                "---",
                "---",
                "[" + ", ".join(off(v) for v in d["interval"]["percentile_95"]) + "]",
            ],
        ]
    )
    text += macro("weightTable", ["Contrast", "$D(1)$", "$D(3)$", "$D(8)$", "Change (pp)"], weights)
    prox = []
    for h in ("1", "3", "8"):
        q = d["donor_proximity"][h]
        prox.append(
            [
                h + " s",
                *[vs(q[k]["finishes"], q[k]["n"]) if q[k]["n"] else "---" for k in ("near", "far")],
                q["early"]["n"],
            ]
        )
    text += macro("proximityTable", ["Interval", "Near", "Outside", "Early exits"], prox)
    return text + macro(
        "transitionTable",
        ["Assignment", "Both", "3 s only", "8 s only", "Neither"],
        [[label, *counts(d["three_to_eight"][arm])] for arm, label in (("own", "Own"), ("exchange", "Other"))],
    )


def edit_table(d, title):
    groups = [(name(t), d["by_track"][t]) for t in s.DEV] + [
        ("A receives", d["by_receiver"]["standard"]),
        ("B receives", d["by_receiver"]["once"]),
        ("All", d["all"]),
    ]
    rows = []
    for label, r in groups:
        y = r["completion"]
        if label in ("A receives", "All"):
            rows.append(None)
        rows.append(
            [
                label,
                y["n"],
                y["second"],
                y["first"],
                y["second_only"],
                y["first_only"],
                off(y["difference_pp"]),
                r["retained"]["sum_ms"],
            ]
        )
    return macro(title, ["Group", "Cases", "Base", "Partner", "Base only", "Partner only", "Gap (pp)", "Net ms"], rows)


def editable():
    early = s.read(OUT / "immediate_summary.json")
    late = s.read(OUT / "editable_summary.json")
    contrast = s.read(OUT / "edit_comparison.json")
    text = edit_table(early, "immediateTable") + edit_table(late, "editableTable")
    trials = []
    for when, d in [("Immediate", early), ("After 3 s", late)]:
        for arm, label in [("standard", "Base"), ("editable", "Partner")]:
            r = d["all"]["arms"][arm]
            trials.append(
                [
                    when,
                    label,
                    r["improvements"],
                    r["sum_ms"],
                    f"{r['mean_ms']:.3f}",
                    f"{r['steps']:,}",
                    wtl(d["all"]["retained"]) if label == "Partner" else "---",
                ]
            )
    text += macro("editableGainTable", ["Release", "Search", "Gains", "Total ms", "Mean ms", "Steps", "W/T/L"], trials)
    usage = []
    for tag, description in [
        ("decisions", "Decisions reached"),
        ("donor_slots", "Donor-centred proposals"),
        ("changed_slots", "Changed at the same index"),
        ("unique_in_pool", "New segments across pools"),
        ("donor_chosen", "Selected from donor slots"),
        ("donor_novel", "New choice, full segment"),
        ("novel_applied", "New choice, applied keys"),
        ("novel_mutated", "New and mutated, full segment"),
        ("novel_mutated_applied", "New and mutated, applied keys"),
    ]:
        row = [description]
        for d in [early, late]:
            row.extend([f"{d['all']['counts'][tag]:,}", d["all"]["runs_with"].get(tag, "---")])
        usage.append(row)
    text += macro("usageTable", ["Measurement", "Immediate", "Cases", "After 3 s", "Cases"], usage)
    transitions = contrast["transitions"]
    labels = {"-1": "Base only", "0": "Tie", "1": "Partner only"}

    def exclusive(d):
        a = d["all"]["completion"]
        return [a["second_only"], a["ties"], a["first_only"]]

    rows = []
    for i, label in labels.items():
        vals = [transitions[i][j] for j in labels]
        rows.append([label, *vals, sum(vals)])
    assert [r[-1] for r in rows] == exclusive(early)
    assert [sum(r[i] for r in rows) for i in (1, 2, 3)] == exclusive(late)
    rows.extend([None, ["Total", *exclusive(late), contrast["cases"]]])
    text += macro("editTransition", ["Immediate / after 3 s", *labels.values(), "Total"], rows)
    net = contrast["immediate_minus_delayed_pp"]
    assert abs(net - (early["all"]["completion"]["difference_pp"] - late["all"]["completion"]["difference_pp"])) < 1e-10
    return text + "\\newcommand{\\editEffectDifference}{" + off(net) + "}\n"


def departure():
    d = s.read(OUT / "departure_summary.json")
    edited = s.read(OUT / "edited_summary.json")
    rows, study = [], []
    for t in TRACKS:
        if t == "all":
            rows.append(None)
            study.append(None)
        q = d[t]
        y = q["once_minus"]["forced"]
        rows.append(
            [
                name(t),
                *[vs(q["arms"][k]["finishes"], q["arms"][k]["improvements"]) for k in x.ALL_ARMS],
                wtl(y),
                y["sum_ms"],
            ]
        )
        z = edited[t]
        n = z["pairs"]
        cm = f"{100 * z['distance_m']['median']:.2f}" if n else "---"
        study.append(
            [name(t), n, cm, z["distinct_tapes"], z["assignments"], z["cross_finishes"], z["own_gains"], z["retained"]]
        )
    out = macro("departureTable", ["Track", "Standard", "Once", "Forced", "Uniform", "W/T/L", "Net ms"], rows)
    comparisons = []
    for a in x.ALL_ARMS:
        r = d["all"]["arms"][a]
        y = d["all"]["once_minus"].get(a)
        comparisons.append(
            [
                a.title(),
                r["sum_ms"],
                f"{r['steps']:,}",
                wtl(y) if y else "---",
                f"{y['mean_ms']:.3f}" if y else "---",
                y["median_ms"] if y else "---",
            ]
        )
    out += macro("choiceTable", ["Comparator", "Total ms", "Steps", "W/T/L", "Mean diff.", "Median diff."], comparisons)
    return out + macro(
        "editedTable", ["Track", "Pairs", "cm", "Distinct", "Tested", "Finished", "Original gains", "Kept"], study
    )


def scores():
    d = s.read(s.OUT / "transfer_summary.json")
    omit = {r["track"]: r for r in data(x.HISTORY / "transfer_sensitivity.csv")}
    rows = []
    for t in s.TRANSFER:
        j = d["tracks"][t]
        assert j["arms"]["standard"]["budget"] == j["arms"]["relaxed"]["budget"]
        steps = j["arms"]["standard"]["budget"] / 5e6
        assert steps == int(steps)
        rows.append(
            [
                name(t),
                int(steps),
                *[str(v) if v >= 0 else f"$-{abs(v)}$" for v in j["differences_ms"]],
                off(j["mean_ms"]),
                f"{float(omit[t]['loo_mean']):.2f}",
                omit[t]["loo_signflip"],
            ]
        )
    out = macro("scoreTable", ["Track", "Cap", "1", "2", "3", "4", "5", "Mean", "Omit", "$p$"], rows)
    measures = []
    for arm in ("standard", "relaxed"):
        counts = Counter()
        for v in data(x.HISTORY / "copying.csv"):
            if v["arm"] == arm:
                counts.update(
                    {k: int(v[k]) for k in ("completed", "interrupted", "failed", "slower", "tied", "copy", "improved")}
                )
        a = d["arms"][arm]
        assert counts["completed"] == a["completed"] and counts["improved"] == a["updates"]
        assert counts["completed"] - counts["failed"] == a["finishes"]
        measures.append(
            [
                arm.title(),
                a["completed"],
                counts["failed"],
                counts["slower"],
                counts["copy"],
                counts["tied"],
                counts["improved"],
                counts["interrupted"],
            ]
        )
    return out + macro(
        "copyTable",
        ["Rule", "Complete", "Failed", "Slower", "Copies", "Other ties", "Updates", "Interrupted"],
        measures,
    )


def checks():
    d = s.read(OUT / "runtime_combined.json")["combined"]
    rows = []
    for delta, title in (
        ("0", "Original TAS times"),
        ("-1", "Original times less one tick"),
        ("1", "Original times plus one tick"),
    ):
        values = d["original"][delta]
        rows.append([title, values["n"], values["accepted"], values["n"] - values["accepted"]])
    rows.append(None)
    for phase, title in (
        ("dev", "Standard and Once finishes"),
        ("late", "Successful full exchanges"),
        ("release", "Fresh recovery finishes"),
        ("editable", "Editing after the three-second exchange"),
        ("immediate", "Editing immediately at the opening cut"),
        ("departure", "Forced and Uniform finishes"),
        ("edited", "Successful Once and Forced exchanges"),
        ("transfer", "Final laps in the score comparison"),
        ("hold", "Hold after the four cuts"),
        ("throttle", "Throttle after the four cuts"),
        ("clock", "Editing at the original ticks with Clock"),
        ("deadline", "Search without intermediate deadlines"),
    ):
        group = d["by_group"].get(phase, {"n": 0, "accepted": 0})
        rows.append([title, group["n"], group["accepted"], group["n"] - group["accepted"]])
    assert sum(i[1] for i in rows[4:]) == d["observations"]
    rows.extend(
        [
            None,
            ["Distinct outputs across the study groups", d["distinct"], d["accepted"], d["distinct"] - d["accepted"]],
        ]
    )
    return macro("runtimeTable", ["Group", "Targets", "Accepted", "Rejected"], rows)


def renderers():
    return dict(
        example=lambda: extra.example(macro),
        opening=opening,
        late=late,
        simple=lambda: extra.simple(macro),
        dynamics=lambda: extra.dynamics(macro),
        release=release,
        failures=lambda: extra.failures(macro),
        deadlines=lambda: extra.deadlines(macro),
        editable=editable,
        timing=lambda: extra.timing(macro),
        selection=lambda: extra.selection(macro),
        departure=departure,
        score=scores,
        prefixes=lambda: extra.prefixes(macro),
        reference=lambda: extra.reference(macro),
        checks=checks,
    )


def build(stages):
    chunks = renderers()
    source = "".join(render() for k, render in chunks.items() if stages is None or k in stages)
    pages = sum(2 if k in ("release", "editable") else 1 for k in chunks if stages is None or k in stages)
    with tempfile.TemporaryDirectory() as staging:
        d = Path(staging)
        (d / "evidence-data.tex").write_text(source)
        (d / "evidence.tex").write_bytes((DOC / "evidence.tex").read_bytes())
        (d / "figures").symlink_to(DOC / "figures", target_is_directory=True)
        env = dict(os.environ, TZ="UTC", SOURCE_DATE_EPOCH="1798070400")
        for _ in range(2):
            p = subprocess.run(
                ["pdflatex", "-halt-on-error", "-interaction=nonstopmode", "evidence.tex"],
                cwd=d,
                env=env,
                capture_output=True,
                check=False,
            )
            if p.returncode:
                raise RuntimeError(p.stdout[-850:])
        log = (d / "evidence.log").read_text(errors="replace")
        warnings = [
            line for line in log.splitlines() if re.search(r"Underfull|Overfull|LaTeX Warning|Missing character", line)
        ]
        assert not warnings, warnings
        count = int(re.search(r"Output written on evidence.pdf \((\d+) page", log)[1])
        assert count == pages, (count, pages)
        return source.encode(), (d / "evidence.pdf").read_bytes(), count


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    cli.add_argument("--preview", nargs="+", choices=renderers())
    args = cli.parse_args()
    source, pdf, n = build(args.preview)
    if args.preview:
        (DOC / "build").mkdir(exist_ok=True)
        (DOC / "build/evidence-preview.pdf").write_bytes(pdf)
        print("Previewed", n, "pages")
        return
    for path, data in [(DOC / "evidence-data.tex", source), (DOC / "evidence.pdf", pdf)]:
        if args.write:
            path.write_bytes(data)
        else:
            assert path.read_bytes() == data, path
    print("Recomputed the", n, "pages of the numerical companion.")


if __name__ == "__main__":
    main()
