"""What changes when only the other opening takes the faster lap's block?"""

import argparse
from collections import Counter
from fractions import Fraction
from itertools import product

import acg_fast_report as fast
import acg_sharing as sharing
from acg_report_io import DOC, OUT, TEX, csv_text, emit, json_text, md_table, read, require, sha, tex_table

HERE = OUT / "fast"
INTENT = "5ecc5a63e167c2d0fa435fcbfc0faa4442084d00a8cf3feb29741e50f1bd3ef4"
RULES = ("own", "early", "late")
SLOTS = ("first", "last")
PAIRS = list(product(range(4), repeat=2))
HEAD = {
    "recipient": ("Set", "N", "Donor", "Own", "Early", "Late", "L only", "E only", "L vs O", "O vs L"),
    "recipient-gains": ("Set", "Trial", "Fin", "Improve", "ms", "Pair", "ms", "Extra", "ms", "T", "Cost"),
    "recipient-ties": ("Round", "L wins", "Ties", "F wins", "F min", "F max", "L min", "L max", "Low", "High"),
    "recipient-reuse": ("History", "Pairs", "R0", "R1", "R2", "R3"),
}


def effect(pair):
    """The donor keeps its own eight seconds, whichever rule we use."""
    d = int(pair.saved[1] < pair.saved[0])
    q = 1 - d
    best, baseline = pair.saved[d], pair.saved[q]
    require(0 < best <= baseline <= pair.base + 300, "invalid prior times")
    donor, receiver = "AB"[d], "AB"[q]
    own = pair.matrix[q][3 * q]
    incumbent = min(best, own.finish or best)
    fixed = pair.matrix[d][3 * d]
    stats = dict(
        donor=donor, recipient=receiver, saved=baseline, better=best, starting_ms=pair.base, fixed_ms=fixed.finish
    )
    for name, code in zip(RULES, (2 * receiver, donor + receiver, receiver + donor), strict=True):
        cell = pair.matrix[q][sharing.BLOCKS.index(code)]
        t = cell.finish
        require((t is None or 0 < t <= pair.base + 300) and cell.ticks > 0, "invalid trial")
        cost = cell.ticks + (pair.base + 3 * t if t is not None else 0)
        stats[name + "_ms"] = t
        stats[name + "_cost"] = cost
        stats[name + "_faster_start"] = int(t is not None and t < pair.base)
        stats[name + "_gain"] = max(0, baseline - (t or baseline))
        stats[name + "_pair"] = max(0, best - (t or best))
        stats[name + "_extra"] = max(0, incumbent - (t or incumbent))
        # Independently score the two-opening policy, including the donor.
        if name == "own":
            choices = ("AA", "BB")
        elif name == "early":
            choices = (donor + "A", donor + "B")
        else:
            choices = ("A" + donor, "B" + donor)
        summary = sharing.policy(pair, choices)
        require(
            summary["finishes"] == int(t is not None) + int(fixed.finish is not None)
            and summary["gain_ms"] == stats[name + "_gain"] + max(0, best - (fixed.finish or best))
            and summary["steps"] + summary["replay"]
            == cost + fixed.ticks + (pair.base + 3 * fixed.finish if fixed.finish else 0),
            "donor cancellation",
        )
    return stats


def effects(rows):
    require(rows, "empty panel")
    n = len(rows)
    out = dict(
        pairs=n,
        donor_a=sum(e["donor"] == "A" for e in rows),
        tied_times=sum(e["saved"] == e["better"] for e in rows),
        donor_finishes=sum(e["fixed_ms"] is not None for e in rows),
    )
    masks = Counter("".join(str(int(e[k + "_ms"] is not None)) for k in RULES) for e in rows)
    out["own_early_late"] = dict(masks)
    for k in RULES:
        d = dict(
            finishes=sum(e[k + "_ms"] is not None for e in rows),
            cost=sum(e[k + "_cost"] for e in rows),
            faster_start=sum(e[k + "_faster_start"] for e in rows),
        )
        for tag in ("gain", "pair", "extra"):
            gains = [e[k + "_" + tag] for e in rows]
            d[tag] = sum(t > 0 for t in gains)
            d[tag + "_ms"] = sum(gains)
        for suffix in ("", "_ms"):
            require(0 <= d["extra" + suffix] <= d["pair" + suffix] <= d["gain" + suffix], "thresholds")
        require(
            max(d["gain"], d["faster_start"]) <= d["finishes"] and (k != "own" or d["extra"] == 0),
            "recipient improvement",
        )
        out[k] = d
    for col, rival in ((1, "early"), (0, "own")):
        wins = sum(v for m, v in masks.items() if m[2] == "1" and m[col] == "0")
        losses = sum(v for m, v in masks.items() if m[2] == "0" and m[col] == "1")
        require(wins - losses == out["late"]["finishes"] - out[rival]["finishes"], "paired difference")
        out["late_over_" + rival], out[rival + "_over_late"] = wins, losses
    return out


def count(pair, j):
    return sum(pair.matrix[i][v].finish is not None for i, v in enumerate(j))


def transfer(original, now):
    """Score every round-zero tie, retaining both endpoints of its range in this new round."""
    result = {}
    for slot, side in enumerate(SLOTS):
        legal = [j for j in PAIRS if sharing.BLOCKS[j[0]][slot] == sharing.BLOCKS[j[1]][slot]]
        require(len(legal) == 8, "wrong legal joint menu")
        top = max(count(original, j) for j in legal)
        moved = [count(now, j) for j in legal if count(original, j) == top]
        result.update(
            {
                side: max(count(now, j) for j in legal),
                side + "_low": min(moved),
                side + "_high": max(moved),
                side + "_mean": str(Fraction(sum(moved), len(moved))),
                side + "_ties": len(moved),
            }
        )
    return result


def tie_range(rows):
    d = Counter()
    for r in rows:
        for side in SLOTS:
            a, b, c = [r[side + "_" + k] for k in ("low", "mean", "high")]
            require(0 <= a <= Fraction(b) <= c <= r[side] <= 2, "invalid bounds on transfer")
            d[side + "_low"] += a
            d[side + "_high"] += c
            d[side + "_mean"] += Fraction(b)
        diff = Fraction(r["last_mean"]) - Fraction(r["first_mean"])
        d["win" if diff > 0 else "loss" if diff < 0 else "tie"] += 1
    d["low"] = d["last_low"] - d["first_high"]
    d["high"] = d["last_high"] - d["first_low"]
    require(d["low"] <= d["last_mean"] - d["first_mean"] <= d["high"], "transfer range")
    for key in ("win", "loss", "tie"):
        d.setdefault(key, 0)
    require(sum(d[k] for k in ("win", "tie", "loss")) == len(rows), "counts")
    return {k: str(v) if isinstance(v, Fraction) else v for k, v in d.items()}


def prefixes(stage, sample):
    """Recover both histories from the actual playback, checking consistency over all orders."""
    entries = fast.index(read(OUT / stage / "results.json"))
    per_opening = 4 if stage == "fast/play" else 2
    require(len(entries) == 2 * per_opening * len(sample), "wrong prefix count")
    opening = {}
    for job, v in entries.items():
        p, who, order = job[:-2], job[-2], job[-1]
        x = v["row"]
        key = p, sharing.RECEIVERS.index(who)
        require(p in sample and x["receiver"] == who and x["order"] == order, "wrong prefix label")
        value = (p[0], x["b"], x["prefix_sha256"])
        require(opening.setdefault(key, value) == value, "different prefix within arm")
    return {p: (opening[p, 0], opening[p, 1]) for p in sample}


def overlap(earlier, fresh):
    seen = {v for group in earlier for arm in group.values() for v in arm}
    classes = {p: tuple(x in seen for x in v) for p, v in fresh.items()}
    hist = {}
    for i, role in enumerate("AB"):
        h = {v[i] for v in fresh.values()}
        hist[role] = dict(prefixes=len(h), repeated=len(h & seen), pairs=sum(e[i] for e in classes.values()))
    hist["overlap"] = sum(any(e) for e in classes.values())
    hist["different"] = len(classes) - hist["overlap"]
    return classes, hist


def source_panels(extra=None):
    panels = {title: sharing.evaluate(dataset)[0] for title, dataset in (("Five", "old"), ("Nine", "new"))}
    gen, qual, play = (
        fast.index(read(HERE / name / "results.json")) for name in ("generation", "qualification", "play")
    )
    kept = {p: fast.selection(p, v["qualification"], gen) for p, v in qual.items() if v["qualification"]["eligible"]}
    panels["R0"] = {p: fast.matrix(p, v, play) for p, v in kept.items()}
    if extra is not None:
        require(len(extra) == 3 * len(play), "extra rounds")
        for k in (1, 2, 3):
            games = {p[:-1]: e for p, e in extra.items() if p[-1] == k}
            require(games.keys() == play.keys(), "incomplete round")
            panels[f"R{k}"] = {p: fast.matrix(p, v, games) for p, v in kept.items()}
    return panels


def analyse(panels):
    old = [prefixes(s, panels[k]) for s, k in (("placement/switches", "Five"), ("layouts/blocks", "Nine"))]
    classes, history = overlap(old, prefixes("fast/play", panels["R0"]))
    data, summary = [], {}
    for group, pairs in panels.items():
        fresh = group.startswith("R")
        cases = []
        for p, pair in sorted(pairs.items()):
            values = effect(pair)
            if fresh:
                a, b = classes[p]
                comp = transfer(panels["R0"][p], pair)
            else:
                a, b = None, None
                comp = {k: None for k in transfer(pair, pair)}
            row = dict(
                panel=group,
                track=p[0],
                seed=p[1] if len(p) == 3 else None,
                worker=p[2] if len(p) == 3 else None,
                replicate=p[1] if len(p) == 2 else None,
                earlier_A=None if a is None else int(a),
                earlier_B=None if b is None else int(b),
                **values,
                **comp,
            )
            data.append(row)
            cases.append(row)
        s = effects(cases)
        if fresh:
            s["transfer"] = tie_range(cases)
            for label in ("overlap", "different"):
                subset = [e for e in cases if bool(e["earlier_A"] or e["earlier_B"]) == (label == "overlap")]
                require(len(subset) == history[label], "overlap size")
                s[label] = {name: sum(e[name] for e in subset) for name in SLOTS}
                s[label]["difference"] = s[label]["last"] - s[label]["first"]
        summary[group] = s
    for tag, counts in zip(("Five", "Nine", "R0"), ((220, 122, 202), (103, 60, 76), (122, None, 88)), strict=True):
        s = summary[tag]
        for key, n in zip(RULES, counts, strict=True):
            require(n is None or s[key]["finishes"] + s["donor_finishes"] == n, "known total failed")
    return data, dict(history=history, results=summary)


def tables(summary):
    rows = {k: [] for k in HEAD}
    for panel, s in summary["results"].items():
        rows["recipient"].append(
            [
                panel,
                s["pairs"],
                s["donor_finishes"],
                *(s[k]["finishes"] for k in RULES),
                s["late_over_early"],
                s["early_over_late"],
                s["late_over_own"],
                s["own_over_late"],
            ]
        )
        for k in RULES:
            d = s[k]
            rows["recipient-gains"].append(
                [
                    panel,
                    k.title(),
                    d["finishes"],
                    d["gain"],
                    d["gain_ms"],
                    d["pair"],
                    d["pair_ms"],
                    d["extra"],
                    d["extra_ms"],
                    d["faster_start"],
                    f"{d['cost'] / 1_000_000:.2f}",
                ]
            )
        if "transfer" in s:
            t = s["transfer"]
            rows["recipient-ties"].append(
                [
                    panel[1:],
                    *(
                        t[name]
                        for name in (
                            "win",
                            "tie",
                            "loss",
                            "first_low",
                            "first_high",
                            "last_low",
                            "last_high",
                            "low",
                            "high",
                        )
                    ),
                ]
            )
    for key, label in (("overlap", "Repeated"), ("different", "Other")):
        rows["recipient-reuse"].append(
            [label, summary["history"][key], *(summary["results"]["R" + str(i)][key]["difference"] for i in range(4))]
        )
    return rows


def files(data, summary):
    raw = tables(summary)
    out = {HERE / "recipient-summary.json": json_text(summary), HERE / "recipient-cases.csv": csv_text(data)}
    display = {}
    for name, columns in HEAD.items():
        left = 2 if name == "recipient-gains" else 1
        out[TEX / (name + ".tex")] = tex_table("l" * left + "r" * (len(columns) - left), columns, raw[name], small=True)
        display[name] = md_table(columns, raw[name], left)
    hist = summary["history"]
    out[DOC / "fast/recipient-report.md"] = f"""# The opening that takes the faster lap's controls

This [supplementary description](recipient-note.md) followed all original results. We recorded it
during collection of the later rounds, before inspecting their outcomes. No additional laps or
searches enter. The [recipients](../../../../results/research/acg-followup/fast/recipient-cases.csv)
are selected by the two previously saved times. R0 through R3 use the same 69 Fastest pairs.

## Which attempt finishes?

The faster solution (A on ties) donates a block. Donor counts its finishes keeping both blocks own.
Only the other opening is compared in the remaining columns. It can keep both blocks own, take
the donor's first four seconds (Early) or the donor's last four (Late). The last four columns
show wins and losses for Late against Early and against Own. Each discordant pair counts once
in its comparison. The donor's contribution cancels.

{display["recipient"]}

## Is a finish useful to the editor?

Improve, Pair and Extra count finishes beating successively stronger targets. Improve beats the
recipient's saved time. Pair beats both saved times. Extra also beats any finish after keeping
both recipient blocks and replanning. In each case ms sums the positive improvements against
that target. Column T is a separate check of how often the recipient beat the starting lap.
This last comparison was added after inspecting the original recipient results. Its starting
lap need not share the chosen opening. The pair's best saved time need not be the best known
time on the track. Cost charges just the recipient attempt, including direct replay checks,
in millions of steps. Trying Own and a substitution incurs both charges.

{display["recipient-gains"]}

## Did the earlier winners carry over?

Choose uniformly among each pair's original winners on that side. Compare the exact expected
finish counts for Last and First by pair. L wins, Ties and F wins sum to 69. For each side
take the worst and best number of finishes available from the original ties in this round,
summing over pairs. Low subtracts the maximum for First from the minimum for Last. High
reverses the endpoints. These bounds include every tie choice. Picking the extreme values can
require seeing the outcomes and changing the tie choices between rounds.

{display["recipient-ties"]}

## Overlap in openings

Match track, cut tick and digest of applied controls against all openings on Five and Nine
regardless of role. Of {hist["A"]["prefixes"]} Standard and {hist["B"]["prefixes"]} Once
openings in the Fastest study, {hist["A"]["repeated"]} and {hist["B"]["repeated"]} respectively
had an earlier match. Repeated includes every pair with a match on either opening. R0 through
R3 show the difference in allowable finishes, Last minus First in each round. Both groups
reuse known tracks.

{display["recipient-reuse"]}

All four comparisons reuse measured outcomes. They give no sampling distribution for other
tracks and no assurance of savings in real search time.
"""
    return out


def verify(write=False):
    intent = HERE / "recipient-intent.json"
    require(sha(intent) == INTENT, "changed recipient intent")
    record = read(intent)
    require(sha(DOC / "fast/recipient-note.md") == record["note_sha256"], "changed description")
    ledger = read(HERE / "streams/results.json")
    require(ledger["manifest_sha256"] == record["streams_manifest"], "stream manifest mismatch")
    data, summary = analyse(source_panels(fast.index(ledger)))
    current = read(HERE / "streams-summary.json")["results"]["rounds"]
    require(len(data) == 452 and len(current) == 4, "incorrect total")
    for i, reference in enumerate(current):
        panel = summary["results"]["R" + str(i)]
        require(
            panel["late"]["finishes"] + panel["donor_finishes"] == reference["fast"]
            and panel["own"]["finishes"] + panel["donor_finishes"] == reference["own"],
            "wrong faster-lap or own outcome",
        )
        for side in SLOTS:
            require(panel["transfer"][side + "_mean"] == reference["transfer_" + side], "wrong transfer")
            require(panel["overlap"][side] + panel["different"][side] == reference[side], "wrong stratification")
    emit(files(data, summary), write)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    values = verify(parser.parse_args().write)
    print(json_text(tables(values)))
