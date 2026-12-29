"""Can a shared ending reproduce each target pair achievable with a shared beginning?"""

import argparse
from dataclasses import replace
from itertools import product
from math import inf

import acg_sharing as study
from acg_incumbent_choices import ledger
from acg_report_io import DOC, OUT, TEX, csv_text, emit, json_text, md_table, read, require, sha, tex_table

PLAN = DOC / "layouts/sharing-times-plan.md"
PLAN_SHA = "460b81bbba5520204f1ce63bf944620a32e6ef69b7f3378ced95a63512d8d21d"


def delay(old, new):
    """Least common nonnegative allowance to replace every old vector by some new vector."""

    def penalty(x, y):
        # A missing old finish imposes no requirement, even if y also fails.
        return max((b - a for a, b in zip(x, y, strict=True) if b > a), default=0)

    return max(min(penalty(x, y) for y in new) for x in old)


def choices(matrix, index):
    """Absolute suppliers. Keep the best time independently in each row for each supplier."""
    groups = [[i for i, code in enumerate(study.BLOCKS) if code[index] == s] for s in "AB"]
    return [tuple(min(row[j] for j in group) for row in matrix) for group in groups]


def direct(matrix, index):
    return [
        (matrix[0][i], matrix[1][j])
        for i, j in product(range(4), repeat=2)
        if study.BLOCKS[i][index] == study.BLOCKS[j][index]
    ]


def compare(times):
    require(len(times) == 2 and all(len(row) == 4 for row in times), "two openings with four absolute windows")
    require(all(t is None or (type(t) is int and t > 0) for row in times for t in row), "invalid finish time")
    matrix = tuple(tuple(t if t is not None else inf for t in row) for row in times)
    best = tuple(min(row) for row in matrix)
    free = sum(x < inf for x in best)
    first, last = (choices(matrix, i) for i in (0, 1))
    a, b = (direct(matrix, i) for i in (0, 1))
    require(len(a) == len(b) == 8, "wrong menu size")
    answer = {}
    for key, before, after, start, end in (("last", first, last, a, b), ("first", last, first, b, a)):
        d = delay(before, after)
        require(d == delay(start, end), "wrong change in best time")
        answer["to_" + key] = None if d == inf else d
    answer["free"] = free
    for key, vectors in (("first", first), ("last", last)):
        answer[key] = max(sum(t < inf for t in v) for v in vectors)
    answer["free_fastest"] = int(free == 2)
    answer["first_fastest"] = int(free == 2 and best in first)
    answer["last_fastest"] = int(free == 2 and best in last)
    # If either constraint can attain a singleton, both can retain that same singleton.
    for x, y in (("first", "last"), ("last", "first")):
        require((answer["to_" + y] is None) == (answer[x] > answer[y]), "binary comparison violated")
        require(
            not (answer[x + "_fastest"] and answer["to_" + y] == 0 and not answer[y + "_fastest"]),
            "lost fastest pair at zero delay",
        )
    return answer


def panels(complete):
    five, _ = study.evaluate("old")
    nine, _ = study.evaluate("new")
    yield "Five", "source", five
    yield "Nine", "source", nine
    intact, mixed = ledger("recovery"), ledger("mixed-guides")
    for g in study.RECEIVERS:
        result = {}
        for p, v in nine.items():
            matrix = []
            for i, r in enumerate(study.RECEIVERS):
                rows = (
                    intact[*p, r, "own", 8000, g],
                    mixed[*p, r, "OB", g],
                    mixed[*p, r, "BO", g],
                    intact[*p, r, "exchange", 8000, g],
                )
                trials = tuple(study.Trial(e["row"]["finish_ms"], e["row"]["ticks"]) for e in rows)
                matrix.append(trials[::-1] if i else trials)
            result[p] = replace(v, matrix=tuple(matrix))
        yield "Nine", g, result
    if complete:
        import acg_fast_report as fast

        generation, qualification, play = (
            fast.index(read(fast.FOLDER / k / "results.json")) for k in ("generation", "qualification", "play")
        )
        eligible = {p: e["qualification"] for p, e in qualification.items() if e["qualification"]["eligible"]}
        require(len(play) == 8 * len(eligible), "missing faster assignments")
        yield (
            "Fastest",
            "source",
            {p: fast.matrix(p, fast.selection(p, q, generation), play) for p, q in eligible.items()},
        )


def profile(rows):
    def split(time):
        buckets = dict(last_only=0, either=0, first_only=0, neither=0)
        for r in rows:
            ok = tuple((r["to_" + k] == 0 if time else r["to_" + k] is not None) for k in ("last", "first"))
            buckets[{(1, 0): "last_only", (1, 1): "either", (0, 1): "first_only", (0, 0): "neither"}[ok]] += 1
        require(time or not buckets["neither"], "incomparable binary counts")
        return buckets

    def ranges(key):
        vals = [r[key] for r in rows if r[key] is not None]
        return dict(
            zero=vals.count(0),
            positive=len(vals) - vals.count(0),
            lost=len(rows) - len(vals),
            max_ms=max(vals, default=None),
        )

    return dict(
        pairs=len(rows),
        finishes=split(False),
        times=split(True),
        to_last=ranges("to_last"),
        to_first=ranges("to_first"),
        fastest={key: sum(r[key + "_fastest"] for r in rows) for key in ("free", "first", "last")},
    )


def generate(complete):
    require(sha(PLAN) == PLAN_SHA, "changed analysis plan")
    records, results = [], {}
    fields = {
        "share-time": ("Set", "Guide", "Pairs", "L only", "Equal", "F only", "Neither", "Free", "First", "Last"),
        "share-delay": ("Set", "Guide", "L zero", "Later", "Lost", "Max", "F zero", "Later", "Lost", "Max"),
        "binary": ("Set", "Guide", "Pairs", "Last only", "Equal", "First only", "Neither"),
    }
    tables = {s: [] for s in fields}
    for panel, guide, pairs in panels(complete):
        cases = []
        for p, pair in sorted(pairs.items()):
            scores = study.analyse(pair, guide)
            times = tuple(tuple(t.finish for t in row) for row in pair.matrix)
            result = compare(times)
            for r, s in (("free", "none"), ("first", "first"), ("last", "last")):
                require(result[r] == scores[s], "different binary ceiling")
            cases.append(result)
            records.append(
                dict(
                    panel=panel,
                    guide=guide,
                    track=p[0],
                    seed=p[1] if len(p) == 3 else None,
                    worker=p[2] if len(p) == 3 else None,
                    replicate=p[1] if len(p) == 2 else None,
                    **result,
                )
            )
        d = profile(cases)
        results[panel + "/" + guide] = d
        tag = [panel, {"source": "Start", "standard": "Std", "once": "Once"}[guide]]
        tables["share-time"].append([*tag, len(cases), *d["times"].values(), *d["fastest"].values()])
        tables["share-delay"].append(
            [*tag, *("-" if v is None else v for k in ("to_last", "to_first") for v in d[k].values())]
        )
        tables["binary"].append([*tag, len(cases), *d["finishes"].values()])
    report = (
        """# Could both openings keep their lap times?

This [supplementary comparison](sharing-times-plan.md) holds the trials and game deadlines fixed. It
asks whether changing which four seconds both openings must share can sacrifice speed even when no
finish has to be lost. The earlier search outcomes were known. The faster starting laps, when
included, are a separate set. The alternative guides reuse the same nine-track cases.

## Preserving finishes

For every assignment sharing the first block, can one sharing the last retain every finish on the
same opening? Any single successful opening can be retained by giving it the identical window and
giving the other opening the required common block. Only joint success can distinguish the
constraints. Last only indicates that replacement works in that direction alone. Equal means it
works in both directions.

"""
        + md_table(fields["binary"], tables["binary"], 2)
        + """

## Preserving times

Now a replacement must also be at least as fast on every opening that finished. L only means Last
can replace every First outcome, while First cannot do the converse. Neither means each leaves at
least one target pair that the other cannot reach. Equal permits replacement in both directions.
Free counts pairs with any finish on both openings. Among these, First and Last count how often a
shared block can give both openings their individual fastest times in this experiment.

"""
        + md_table(fields["share-time"], tables["share-time"], 2)
        + """

## Allowing a delay

For each source choice minimise the worst delay over the replacements. Then take the largest such
delay over source choices. The first four numbers replace First by Last, then the reverse. Later
counts pairs needing a strictly positive finite delay, Lost counts those requiring loss of a finish.
Max is the largest finite delay in ms. Ties cost zero. In the case file a blank delay means a lost
finish.

"""
        + md_table(fields["share-delay"], tables["share-delay"], 2)
        + """

For either supplier of the shared block, minimise separately on each opening. This gives two time
vectors per constraint. Comparing those vectors gives the same delays as all eight assignments per
constraint. A replacement can depend on the entire pair and the outcome being matched. There is no
common decision across pairs, no charge for knowing all results and no change to the search. This
cannot establish a time saving over keeping the two previously verified laps.
"""
    )
    files = {
        OUT / "layouts/sharing-times-cases.csv": csv_text(records),
        OUT / "layouts/sharing-times.json": json_text(dict(plan_sha256=PLAN_SHA, panels=results)),
        DOC / "layouts/sharing-times-report.md": report,
    }
    for k in ("share-time", "share-delay"):
        files[TEX / (k + ".tex")] = tex_table("ll" + "r" * (len(fields[k]) - 2), fields[k], tables[k], small=True)
    return results, files


def verify(write=False, complete=True):
    results, files = generate(complete)
    emit(files, write)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--earlier", action="store_true")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    for k, r in verify(args.write, not args.earlier).items():
        print(k, r["pairs"], r["times"])
