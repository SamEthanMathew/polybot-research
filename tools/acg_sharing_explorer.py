"""Generate the author's offline block comparison using only finished numerical records."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import acg_ending_report as endings
import acg_fast_report as fresh
import acg_sharing
import acg_sharing_report
from acg_report_io import DOC, OUT, emit, read, require

TEMPLATE = Path(__file__).with_suffix(".html")
OUTPUT = DOC / "window-explorer.html"
alternatives = acg_sharing.alternatives


def series(panel, cases, decisions=None):
    """Export the two openings with absolute suppliers always in AA AB BA BB order."""
    group = []
    if decisions is None:
        decisions = endings.decisions()[{"Five": "old", "Nine": "new"}[panel]]
    for x in cases:
        if x["panel"] != panel:
            continue
        area, number = x["track"].split("-")
        require(area in ("summer", "desert", "winter") and number.isdigit(), "unknown layout")
        index = [int(x["seed"]), int(x["worker"])] if panel == "Five" else [int(x["replicate"])]
        wins = [
            [int(x[k + "_" + col + "_ms"]) if x[k + "_" + col + "_ms"] else None for col in acg_sharing.BLOCKS]
            for k in "AB"
        ]
        require(all(n is None or 0 < n < 50100 for row in wins for n in row), "invalid time")
        entry = decisions[x["track"], *index]
        probe = entry["probe"]
        ranks = entry["ranks"] if panel == "Fastest" else [[1, entry["borrow_A"]], [1, entry["borrow_B"]]]
        saved = [int(x["standard_ms"]), int(x["once_ms"])]
        fast = "A" if saved[0] <= saved[1] else "B"
        require(probe == (fast if ranks[0] == ranks[1] else "B" if ranks[0] < ranks[1] else "A"), "wrong donor")
        require(fast == entry["fast"], "wrong previous time")
        group.append([x["track"], index, *saved, wins, probe, ranks])
    require(len(group) == len(decisions), "missing cases")
    require(len(group) == len({(x[0], tuple(x[1])) for x in group}), "duplicate")
    return group


def prospective():
    """Recover the same matrices as the other two panels from the separate fastest-reference study."""
    checked = fresh.verify()["panels"]["All"]["performance"]
    current = fresh.FOLDER

    def entries(name):
        return fresh.index(read(current / name / "results.json"))

    generated, qualified, probes, observed = [entries(k) for k in ("generation", "qualification", "probes", "play")]
    choices = {tuple(v["pair"]): v for v in read(current / "decisions.json")["choices"]}
    trials, metrics = {}, {}
    for pair, v in choices.items():
        sample = fresh.selection(pair, qualified[pair]["qualification"], generated)
        trials[pair] = fresh.matrix(pair, sample, observed)
        metrics[pair] = acg_sharing.analyse(trials[pair])
        ranks = []
        for arm in acg_sharing.RECEIVERS:
            trial = probes[*pair, arm]["row"]
            hand = trial["handoff"]
            if hand["finished_during_playback"]:
                ranks.append([0, hand["frame"]])
            elif hand["early"]:
                ranks.append([2, 0])
            else:
                ranks.append([1, trial["choice"]["scores"]["source"]["value"]])
        v["ranks"] = ranks
    tracks = {t: acg_sharing.totals(v for p, v in metrics.items() if p[0] == t) for t in sorted({p[0] for p in trials})}
    totals = acg_sharing.totals(metrics.values())
    require(all(totals[k] == n for k, n in checked["ceilings"].items()), "wrong prospective total")
    return (trials, dict(pairs=metrics, tracks=tracks, totals=totals)), choices


def rounds(assignment_grids=None):
    """Present all three additional streams in the order of the first Fastest panel."""
    import acg_recipient as changed

    if assignment_grids is None:
        # Only closed, checked ledgers may supply the public copy.
        checked = changed.verify()
        records = fresh.index(read(fresh.FOLDER / "streams/results.json"))
        assignment_grids = changed.source_panels(records)
    else:
        checked = None
    by_round = []
    original = assignment_grids["R0"]
    for k in range(1, 4):
        inputs = assignment_grids["R" + str(k)]
        require(list(inputs) == list(original), "changed pair identities")
        for p, pair in inputs.items():
            first = original[p]
            require(
                pair.base == first.base and pair.saved == first.saved and pair.changes == first.changes,
                "changed starting or saved laps",
            )
        stats = {p: acg_sharing.analyse(v) for p, v in inputs.items()}
        tracks = {
            t: acg_sharing.totals(v for p, v in stats.items() if p[0] == t) for t in sorted({p[0] for p in inputs})
        }
        totals = acg_sharing.totals(stats.values())
        if checked:
            sample = checked["results"]["R" + str(k)]
            require(
                totals["fast_last"]["finishes"] == sample["late"]["finishes"] + sample["donor_finishes"],
                "different Fast total",
            )
        by_round.append((inputs, dict(pairs=stats, tracks=tracks, totals=totals)))
    return by_round


def generate(earlier=False, *, initial=False):
    path = OUT / "layouts/sharing-cases.csv"
    with path.open(encoding="utf8", newline="") as f:
        cases = list(csv.DictReader(f))
    require(len(cases) == 176, "wrong number of pairs")
    panels = []
    for name, panel in (("old", "Five"), ("new", "Nine")):
        source, metrics = acg_sharing.evaluate(name)
        rows = series(panel, cases)
        require(rows == series(panel, acg_sharing_report.cases(panel, source, metrics)), "outdated measurements")
        panels.append(rows)
    alternatives_by_guide = [series("Nine", acg_sharing_report.cases("Nine", *pair)) for pair in alternatives()]
    repeats = []
    if not earlier:
        pairs, choices = prospective()
        panels.append(series("Fastest", acg_sharing_report.cases("Fastest", *pairs), choices))
        if not initial:
            repeats = [series("Fastest", acg_sharing_report.cases("Fastest", *p), choices) for p in rounds()]
    four = {name: blocks(name) for name in ("Nine", "Fresh")} if repeats else None
    html = render(panels, alternatives_by_guide, repeats, four)
    if earlier:
        # Test the old data with the current UI. The archived HTML is immutable.
        marker = '<script type="application/json" id="data">'
        require(html.count(marker) == 1, "missing early panel data")
        data = html.split(marker, 1)[1].split("</script>", 1)[0]
        require(
            hashlib.sha256(data.encode()).hexdigest()
            == "8af3c03a11d64b49e81a7d0ebc568917aade8c43f82044d6b30975f1acddb31a",
            "early comparison differs from the archived time explorer",
        )
    return html


def block_tables(folder):
    """Read the two published numerical tables. No raw tapes or states enter the page."""

    def table(kind):
        with (folder / f"segments-{kind}.csv").open(encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))

    return table("pairs"), table("cells")


def blocks(panel="Nine"):
    require(panel in ("Nine", "Fresh"), "unknown four-block panel")
    if panel == "Nine":
        import acg_segments_report as report

        report.verify()
    pairs, cells = block_tables(OUT / ("layouts" if panel == "Nine" else "fast"))
    return four_block_data(cells, pairs, expected=54 if panel == "Nine" else 69)


def four_block_data(cells, pairs, *, expected=54):
    import acg_keep_audit as audit
    from acg_segments_results import WINDOWS

    require(len(pairs) == expected, "four-block panel size")
    audit.verify(pairs, cells)

    def key(r):
        return r["track"], int(r["replicate"])

    grouped = {}
    for row in cells:
        p = key(row)
        group = grouped.setdefault(p, {})
        j = row["opening"], row["window"]
        ms, steps = int(row["finish_ms"]) if row["finish_ms"] else None, int(row["charged"])
        require(j not in group and (ms is None or 0 < ms <= 50100) and 0 < steps <= 27_000_000, "invalid cell")
        group[j] = [ms, steps]
    require(len(grouped) == len(set(map(key, pairs))) == expected, "four-block coverage")
    data = []
    for row in pairs:
        p = key(row)
        require(len(grouped[p]) == 32, "four-block schedule")
        changes = [int(row[f"changes_{k}"]) for k in range(1, 5)]
        require(all(0 <= v <= 2000 for v in changes), "tick counts")
        matrix = [[grouped[p][o, w] for w in WINDOWS] for o in "AB"]
        data.append([*p, int(row["saved_a_ms"]), int(row["saved_b_ms"]), changes, matrix])
    return data


def extra(panels, four):
    slots = ["__EXTRA_CSS__", "__NAVIGATION__", "__QUARTERS__", "__EXTRA_JS__"]
    if not four:
        return dict.fromkeys(slots, "")
    # Preserve the original Nine-only render path for standalone regression checks.
    if not isinstance(four, dict):
        four = {"Nine": four}
    require(set(four) in ({"Nine"}, {"Nine", "Fresh"}), "unexpected four-block panel")
    for name, fine in four.items():
        index, size = (1, 54) if name == "Nine" else (2, 69)
        coarse = {(row[0], *row[1]): row for row in panels[index]}
        require(len(fine) == len(coarse) == size, "different " + name + " sample")
        for t, i, a, b, _changes, cells in fine:
            old = coarse.pop((t, i), None)
            require(old and [a, b] == old[2:4], "wrong opening")
            anchors = [[row[k][0] for k in (0, 3, 12, 15)] for row in cells]
            require(anchors == old[4], "earlier windows changed")
    content = TEMPLATE.with_name("acg_segments_explorer.html").read_text(encoding="utf-8")
    require(content.count("__BLOCK_DATA__") == 1, "four-block template")
    encoded = json.dumps(four, separators=(",", ":"), allow_nan=False)
    require("<" not in encoded and ">" not in encoded, "invalid four-block data")
    return dict(zip(slots, content.replace("__BLOCK_DATA__", encoded).split("<!-- section -->"), strict=True))


def render(panels, extras=(), repeats=(), four=None):
    views = [[p] for p in panels]
    if extras:
        require(len(views) in (2, 3) and len(extras) == 2, "guide menu")
        original = [row[:4] + row[5:] for row in panels[1]]
        for group in extras:
            require([row[:4] + row[5:] for row in group] == original, "guide changes pair, donor or starting score")
            views[1].append(group)
    if repeats:
        require(len(views) == 3 and len(repeats) == 3, "round menu")
        original = [row[:4] + row[5:] for row in panels[2]]
        for group in repeats:
            require([row[:4] + row[5:] for row in group] == original, "changed decisions or ordering across rounds")
            views[2].append(group)
    data = json.dumps(views, separators=(",", ":"), allow_nan=False)
    require("<" not in data and ">" not in data, "unexpected content")
    template = TEMPLATE.read_text()
    require(template.count("__CASES__") == 1, "missing data slot")
    html = template.replace("__CASES__", data)
    for marker, body in extra(panels, four).items():
        require(html.count(marker) == 1, "missing block selection slot")
        html = html.replace(marker, body)
    require(
        not any(t in html for t in ("http:", "https:", "fetch(", "XMLHttpRequest", "WebSocket", "/usr1/")),
        "external or local reference",
    )
    return html


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument(
        "--earlier", action="store_true", help="Preview only the earlier two panels in a separate file."
    )
    args = parser.parse_args()
    output = OUTPUT if not args.earlier else DOC / "manuscript/build/earlier-time-explorer.html"
    page = generate(args.earlier)
    if not args.earlier or args.write:
        emit({output: page}, args.write)
    print("Offline block comparison verified.", output.name)
