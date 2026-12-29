"""Prepare pair-level evidence for sharing a window or one of its blocks."""

import argparse
from collections import Counter

import acg_sharing as s
from acg_report_io import DOC, OUT, TEX, csv_text, emit, json_text, label, md_table, require, tex_table

HEADERS = {
    "sharing": ("Panel", "Track", "N", "Own", "Free", "Both", "First", "Last", "F1", "F2", "Low", "High"),
    "sharing-rules": ("Panel", "Choice", "Fin", "Better", "Equal", "Slower", "Failed", "Gain", "Search", "Replay"),
    "sharing-intact": ("Panel", "Seconds", "Guide", "N", "Own", "Borrow", "Free", "Shared", "Lost"),
}


def summary(row):
    return {**row, "intact": {f"{h}_{g}": v for (h, g), v in row["intact"].items()}}


def cases(panel, inputs, results):
    for key, pair in inputs.items():
        r = results["pairs"][key]
        yield dict(
            panel=panel,
            track=key[0],
            seed=key[1] if panel == "Five" else None,
            worker=key[2] if panel == "Five" else None,
            replicate=key[1] if panel in ("Nine", "Fastest") else None,
            starting_ms=pair.base,
            standard_ms=pair.saved[0],
            once_ms=pair.saved[1],
            faster="A" if pair.saved[0] <= pair.saved[1] else "B",
            **{
                receiver + "_" + col + "_ms": t.finish
                for receiver, row in zip("AB", pair.matrix, strict=True)
                for col, t in zip(s.BLOCKS, row, strict=True)
            },
            **{k: v for k, v in r.items() if type(v) is int},
            **{k + "_" + stat: val for k in ("fast_first", "fast_last") for stat, val in r[k].items()},
        )


def intact_cases(panel, results):
    for key, r in results["pairs"].items():
        for (h, g), m in r["intact"].items():
            yield dict(
                panel=panel,
                track=key[0],
                seed=key[1] if panel == "Five" else None,
                worker=key[2] if panel == "Five" else None,
                replicate=key[1] if panel == "Nine" else None,
                duration_ms=h,
                guide=g,
                **m,
            )


def tabulate(panel, inputs, data, tables):
    n = len(inputs) * 2
    tracks = Counter(k[0] for k in inputs)
    groups = [(label(t), v, 2 * tracks[t]) for t, v in data["tracks"].items()]
    groups.append(("All", data["totals"], n))
    for track, g, count in groups:
        f1, f2 = [g["fast_" + pos]["finishes"] for pos in ("first", "last")]
        tables["sharing"].append(
            [
                panel,
                track,
                count,
                g["own"],
                g["none"],
                g["both"],
                g["first"],
                g["last"],
                f1,
                f2,
                g["own_first_min"],
                g["own_first_max"],
            ]
        )
    own = s.totals(s.policy(p, ("AA", "BB")) for p in inputs.values())
    require(own["finishes"] == data["totals"]["own"], "own replay")
    for title, d in (("Own", own), ("F1", data["totals"]["fast_first"]), ("F2", data["totals"]["fast_last"])):
        require(d["better"] + d["tied"] + d["slower"] == d["finishes"] == n - d["failed"], "policy totals")
        tables["sharing-rules"].append(
            [
                panel,
                title,
                d["finishes"],
                d["better"],
                d["tied"],
                d["slower"],
                d["failed"],
                d["gain_ms"],
                f"{d['steps'] / 1e6:.2f}",
                f"{d['replay'] / 1e6:.2f}",
            ]
        )
    for (h, g), d in data["totals"]["intact"].items():
        tables["sharing-intact"].append(
            [panel, h // 1000, g.title(), n, d["own"], d["exchange"], d["none"], d["both"], d["conflicts"]]
        )
    patterns = Counter(
        "".join("1" if t.finish is not None else "0" for row in x.matrix for t in row) for x in inputs.values()
    )
    if panel == "Five":
        ex = inputs["desert-1", 7, 0]
        require(
            [[x.finish for x in row] for row in ex.matrix] == [[25130, 25168, None, None], [None, None, 25217, 25221]],
            "opening example",
        )
        require(patterns["11000011"] == 39, "example frequency")
    return dict(
        patterns=dict(patterns),
        own=own,
        totals=summary(data["totals"]),
        tracks={t: summary(row) for t, row in data["tracks"].items()},
    )


def report(tables, records):
    show = {k: md_table(HEADERS[k], v, 2) for k, v in tables.items()}
    five, nine = (records[k] for k in ("Five", "Nine"))
    return f"""# Can two openings share one block?

This [analysis](sharing-plan.md) reuses existing outcomes. Each pair has two
recorded solutions A and B, Standard and Once. For each prefix we evaluated
AA, AB, BA and BB. For example, BA plays the first four seconds of B after
the cut, then the last four of the assigned eight seconds from A. Both
blocks keep their original ticks. The starting lap guides replanning at the
same scheduled time. Failures during playback remain in the comparison.

## A bound on sharing

Allow the required shared block to depend on the pair. After inspecting the
outcomes, keep the set of block choices leading to at least one finish from
each opening, allowing different choices for any unshared part. If the two
sets intersect, a common choice serves both. If each is nonempty but they
are disjoint, exactly one must lose a finish. If at most one is nonempty,
agreement costs nothing. This also follows by enumerating every permissible
pair of assignments. An expected count under randomisation cannot exceed the
maximum over this finite list.

Free means each opening can use any of the four windows independently.
Both, First and Last respectively require the same whole window, first block
or last block. Own uses each car's two original blocks and then replans.
F1 and F2 take the first or last block from the faster verified lap and
keep the other block own. Standard wins a tie in the saved times.
For the [extra sensitivity](sharing-sensitivity.md) Low and High allow
the worse or better last block for each pair, keeping the first own.
Compare both F2 and Low with First under the recorded outcomes.

{show["sharing"]}

The first pair on Desert 1 gives a concrete pattern. Only AA and AB finished
on prefix A. Only BA and BB finished on B. Either last block can serve both
while neither first block can. This exact pattern occurred in
{five["patterns"]["11000011"]} of 122 original pairs and {nine["patterns"].get("11000011", 0)}
of 54 additional pairs. We chose this illustration after seeing the outcomes.

## Cost and comparison with retaining a solution

Both proposed choices can be made using only times available before the new
attempt. They are evaluated by looking up one search per receiver in the
recorded alternatives. Keeping the original solution takes no new search
and already gives a finish for each receiver. Better, Equal and Slower compare
the attempted time with that solution. Failed means the attempt did not
finish. Gain sums positive improvements in ms if the receiver may keep its
old time. Search and Replay are millions of measured search steps and
standardised direct verification steps (T + 3F per finish). The earlier
experiments used one guide trace and the later ones built three. Acquiring
all outcomes, the original laps and internal verifier work are separate.

{show["sharing-rules"]}

## Without recombining controls

Restrict each decision to one of the two intact recorded windows. Free
allows the two openings to use different windows. Shared requires the
same window. Lost counts pairs with nonempty disjoint sets. For this binary
two-column case those pairs have exactly the two own successes or exactly
the two borrowed successes. The absolute reciprocal count contrast is two.

{show["sharing-intact"]}

Any grants each assigned window and receiver its best guide with hindsight.
All other rows fix one guide. The three-guide comparison is available
on the further panel. An [additional comparison](mixed-guides-report.md)
extends it to mixed windows. These are ceilings
over the recorded outcomes with fixed streams and deadlines. They do not
constrain a search with new actions, other streams or an earlier takeover.

The per-pair records in the numerical archive give all four finish times
for each receiver in absolute donor order. Blank times denote failures.
Both computations use the same observations. There is no independent
sample of controls or assumption of independence between directions.
"""


def article_table(records):
    body = []
    for panel, info in records.items():
        n = 2 * sum(info["patterns"].values())
        m = info["totals"]
        cols = [m[k] for k in ("none", "both", "first", "last", "own")]
        body.append([panel, n, *cols, m["fast_first"]["finishes"], m["fast_last"]["finishes"]])
    return tex_table(
        "lrrrrrrrr",
        ["Tracks", "$N$", "Free", "Both", "First", "Last", "Own", "Fast first", "Fast last"],
        body,
        True,
    )


def verify(write=False):
    import acg_sharing_audit as audit

    rows, uncut = [], []
    records, tables = {}, {k: [] for k in HEADERS}
    for name, panel in (("old", "Five"), ("new", "Nine")):
        inputs, data = s.evaluate(name)
        independent = audit.verify(name)
        for k in ("pairs", "tracks", "totals"):
            require(data[k] == independent[k], "independent sharing check " + panel + " " + k)
        rows.extend(cases(panel, inputs, data))
        uncut.extend(intact_cases(panel, data))
        records[panel] = tabulate(panel, inputs, data, tables)
    require(len(rows) == 176 and len(uncut) == 798, "window coverage")
    folder = OUT / "layouts"
    files = {
        folder / "sharing-cases.csv": csv_text(rows),
        folder / "sharing-intact.csv": csv_text(uncut),
        folder / "sharing-summary.json": json_text(
            dict(plan_sha256=s.PLAN_SHA, sensitivity_sha256=s.SENSITIVITY_SHA, panels=records)
        ),
        DOC / "layouts/sharing.md": report(tables, records),
        TEX / "sharing-main.tex": article_table(records),
    }
    for k, body in tables.items():
        header = HEADERS[k]
        count = 3 if k == "sharing-intact" else 2
        files[TEX / (k + ".tex")] = tex_table("l" * count + "r" * (len(header) - count), header, body, True)
    emit(files, write)
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    for k, study in verify(parser.parse_args().write).items():
        d = study["totals"]
        print(
            k,
            "free, both, first, last",
            *(d[v] for v in ("none", "both", "first", "last")),
            "faster lap on first and last",
            d["fast_first"]["finishes"],
            d["fast_last"]["finishes"],
        )
