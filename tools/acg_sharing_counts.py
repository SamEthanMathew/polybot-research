"""How many joint assignments work? An exact identity for a two-by-four success table."""

import argparse
from collections import Counter
from itertools import product

import acg_ending_report as decisions
import acg_sharing_times as timing
from acg_report_io import DOC, OUT, TEX, csv_text, emit, json_text, md_table, read, require, sha, tex_table

HERE = OUT / "layouts"
INTENT_SHA = "42ca90dcb0277d97b34e7c4e6ff74f5a49f6f2bfb08f94854495b913d7d449ba"
WINDOWS = ("AA", "AB", "BA", "BB")
GUIDE = {"source": "Start", "standard": "Std", "once": "Once"}
HEAD = {
    "count-work": ("Set", "Guide", "Pairs", "Choices", "F0", "F2", "L0", "L2", "Mean", "Plus", "Minus"),
    "count-donor": ("Set", "Guide", "Last wins", "Own", "Cross", "Either", "One", "Fast", "Probe"),
    "count-time": ("Set", "Guide", "Pairs", "Auto L", "Auto F", "Joint", "L", "F"),
}


def profile(bits, fast, probe):
    """Both rows use absolute column order. Change to own/late/early/borrowed only for d and m."""
    require(len(bits) == 2 and all(len(row) == 4 for row in bits), "wrong shape")
    require(all(type(x) is int and x in (0, 1) for row in bits for x in row), "nonbinary output")
    require(fast in ("A", "B") and probe in ("A", "B"), "invalid donor")
    a, b = bits
    out = {}
    for i, constraint in enumerate(("first", "last")):
        counts = [[sum(row[j] for j, w in enumerate(WINDOWS) if w[i] == supplier) for supplier in "AB"] for row in bits]
        k = sum(u * v for u, v in zip(*counts, strict=True))
        wins = [a[u] + b[v] for u, v in product(range(4), repeat=2) if WINDOWS[u][i] == WINDOWS[v][i]]
        require(len(wins) == 8 and wins.count(2) == k, "supplier product")
        require(sum(wins) == 2 * (sum(a) + sum(b)), "unbalanced cells")
        out.update({constraint: max(wins), constraint + "_two": k, constraint + "_zero": wins.count(0)})
    da, db = a[0] - a[3], b[3] - b[0]
    ma, mb = a[1] - a[2], b[2] - b[1]
    delta = out["last_two"] - out["first_two"]
    require(da * mb + db * ma == delta == out["last_zero"] - out["first_zero"], "cross product")
    out.update(d_a=da, d_b=db, m_a=ma, m_b=mb, a_times_b=da * mb, b_times_a=db * ma)
    win = out["last"] > out["first"]
    # Conditional on a Last-only double finish, the two feasible first-block sets are disjoint.
    own = win and not any(a[2:]) and not any(b[:2])
    cross = win and not any(a[:2]) and not any(b[2:])
    require(own + cross == win, "unclassified conflict")
    endings = {s: a[j] * b[2 + j] for j, s in enumerate("AB")}
    n = sum(endings.values())
    require(not win or (n == out["last_two"] if own else n == 0), "ending count")
    one = own and n == 1
    out.update(
        win=int(win),
        own=int(own),
        cross=int(cross),
        either=int(own and n == 2),
        one=int(one),
        fast_match=int(one and endings[fast]),
        probe_match=int(one and endings[probe]),
    )
    return out


def timing_cases(row, times):
    c = timing.compare(times)
    require((c["first"], c["last"]) == (row["first"], row["last"]), "different feasibility")
    auto_l, auto_f = (c[x] < 2 for x in ("first", "last"))
    both = not (auto_l or auto_f)
    to_l, to_f = (c["to_" + x] == 0 for x in ("last", "first"))
    require(to_l == (auto_l or both and to_l) and to_f == (auto_f or both and to_f), "singleton identity")
    return dict(
        automatic_l=int(auto_l),
        automatic_f=int(auto_f),
        joint=int(both),
        last_matches=int(both and to_l),
        first_matches=int(both and to_f),
    )


def totals(rows):
    require(rows, "empty panel")
    result = {k: sum(r[k] for r in rows) for k in rows[0]}
    terms = Counter(r[k] for r in rows for k in ("a_times_b", "b_times_a"))
    result.update(pairs=len(rows), assignments=8 * len(rows), positive=terms[1], negative=terms[-1])
    require(result["last_two"] - result["first_two"] == terms[1] - terms[-1], "total products")
    require(result["either"] + result["one"] == result["own"], "missing donors")
    return result


def verify(write=False):
    path = HERE / "sharing-counts-intent.json"
    intent = read(path)
    require(sha(path) == INTENT_SHA and sha(DOC / "layouts/sharing-counts-note.md") == intent["note_sha256"], "plan")
    earlier = decisions.decisions()
    later = {tuple(v["pair"]): v for v in read(OUT / "fast/decisions.json")["choices"]}
    choices = dict(Five=earlier["old"], Nine=earlier["new"], Fastest=later)
    cases, results = [], {}
    tables = {k: [] for k in HEAD}
    for panel, guide, pairs in timing.panels(True):
        rows = []
        lookup = choices[panel]
        require(lookup.keys() == pairs.keys(), "missing selection")
        for key, pair in sorted(pairs.items()):
            t = tuple(tuple(x.finish for x in row) for row in pair.matrix)
            bits = tuple(tuple(int(x is not None) for x in row) for row in t)
            a, b = (lookup[key][name] for name in ("fast", "probe"))
            d = profile(bits, a, b)
            d.update(timing_cases(d, t))
            rows.append(d)
            cases.append(
                dict(
                    panel=panel,
                    guide=guide,
                    track=key[0],
                    seed=key[1] if len(key) == 3 else None,
                    worker=key[2] if len(key) == 3 else None,
                    replicate=key[1] if len(key) == 2 else None,
                    mask="".join(str(x) for row in bits for x in row),
                    fast=a,
                    probe=b,
                    **d,
                )
            )
        s = totals(rows)
        results[panel + "/" + guide] = s
        tag = [panel, GUIDE[guide]]
        n = s["assignments"]
        mean = 1 + (s["first_two"] - s["first_zero"]) / n
        tables["count-work"].append(
            [
                *tag,
                len(rows),
                n,
                s["first_zero"],
                s["first_two"],
                s["last_zero"],
                s["last_two"],
                f"{mean:.3f}",
                s["positive"],
                s["negative"],
            ]
        )
        tables["count-donor"].append(
            [
                *tag,
                s["win"],
                s["own"],
                s["cross"],
                s["either"],
                s["one"],
                s["fast_match"],
                s["probe_match"],
            ]
        )
        tables["count-time"].append(
            [
                *tag,
                len(rows),
                s["automatic_l"],
                s["automatic_f"],
                s["joint"],
                s["last_matches"],
                s["first_matches"],
            ]
        )
    content = (
        """# Counting successful assignments and informative time comparisons

This [supplementary check](sharing-counts-note.md) followed the original observations. The three Nine
rows reuse the same pairs with different guiding laps. Fastest uses the previously selected 69 pairs and
the original stream only.

## The number of successes and the chance of two

Every opening–window outcome appears twice among the eight joint choices under each constraint. Mean is
the expected number of finishes **per pair** using a uniform draw, identical under First and Last. F0 and
F2 count joint choices finishing neither or both cars under First. L0 and L2 are the corresponding totals
under Last. An extra double success implies an extra double failure. Plus and Minus count positive and
negative products of the own versus borrowed contrast on one opening and the late versus early contrast
on its partner. Their difference is L2 minus F2, also L0 minus F0.

"""
        + md_table(HEAD["count-work"], tables["count-work"], 2)
        + """

## When only Last allows both cars to finish

On these pairs, Own means that both cars require their own first blocks and Cross means they both require
the other's first block. Within Own we count whether either ending serves both, or only one does. In the
latter subset Fast and Probe count how often the rule chose that ending. These subsets depend on the
outcomes. The rules were applied to all pairs.

"""
        + md_table(HEAD["count-donor"], tables["count-donor"], 2)
        + """

## When preserving both times is a real restriction

If First cannot finish both cars, Last can match every First assignment by keeping a successful car's
window, if any. Auto L counts these automatic matches. Auto F counts the reverse. Joint restricts to
pairs where both constraints separately permit two successes. L and F then count how often each matches
the other at zero delay on this same subset. Adding each automatic count to its respective restricted
count recovers the [full number of matches](sharing-times-report.md).

"""
        + md_table(HEAD["count-time"], tables["count-time"], 2)
        + "\n"
    )
    outputs = {
        DOC / "layouts/sharing-counts-report.md": content,
        HERE / "sharing-counts.json": json_text(dict(intent_sha256=INTENT_SHA, panels=results)),
        HERE / "sharing-counts-cases.csv": csv_text(cases),
    }
    for k, fields in HEAD.items():
        outputs[TEX / (k + ".tex")] = tex_table("ll" + "r" * (len(fields) - 2), fields, tables[k], small=True)
    emit(outputs, write)
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    for key, row in verify(args.write).items():
        print(key, row["first_two"], row["last_two"], "of", row["assignments"])
