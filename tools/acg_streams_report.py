"""Generate results, witnesses and tables for the four Fastest search streams."""

import argparse
from fractions import Fraction

import acg_streams_audit as audit
import acg_streams_results as study
from acg_report_io import DOC, OUT, TEX, csv_text, emit, json_text, label, md_table, require, sha, tex_table

DATA = OUT / "fast"
NAMES = {"first": "First", "last": "Last", "fast": "Fast", "probe": "Probe"}
HEAD = {
    "streams-rounds": (
        "Round",
        "OO",
        "OB",
        "BO",
        "BB",
        "Free",
        "Both",
        "First",
        "Last",
        "L wins",
        "Tie",
        "F wins",
        "Gap",
    ),
    "streams-rules": ("Round", "Own", "Coin", "Fast", "Probe", "Rescue", "Own cost", "Fast cost", "Probe cost"),
    "streams-choice": ("Round", "F2", "L2", "Uniform", "F kept", "L kept", "F gap", "L gap"),
    "streams-margin": ("Rounds", "Fixed", "Reply", "-2", "-1", "0", "1", "2", "Sum"),
    "streams-track": (
        "Track",
        "Pairs",
        "R0",
        "R1",
        "R2",
        "R3",
        "Last",
        "First",
        "Fast",
        "Probe",
        "Cells",
        "Pairs changed",
    ),
    "streams-conflicts": ("Round", "Last wins", "Own", "Cross", "Either", "One", "Fast", "Probe", "Plus", "Minus"),
}


def serial(assignment):
    return "/".join(assignment)


def mean(x):
    return f"{float(Fraction(x)):.2f}"


def export(cases, decisions):
    pair_rows, witnesses, cell_rows = [], [], []
    for pair, rec in sorted(cases.items()):
        track, replicate = pair
        identity = dict(track=track, replicate=replicate)
        frozen = decisions[pair]
        for k, r in enumerate(rec["rounds"]):
            basic = {
                key: str(value) if isinstance(value, Fraction) else value
                for key, value in r.items()
                if type(value) in (int, str, bool, Fraction)
            }
            pair_rows.append(
                dict(
                    **identity,
                    fast_donor=frozen["fast"],
                    probe_donor=frozen["probe"],
                    **basic,
                    winners_f=" ".join(map(serial, r["winners_first"])),
                    winners_l=" ".join(map(serial, r["winners_last"])),
                    **{rule + "_cost": x for rule, x in r["cost"].items()},
                    **{"count_" + key: value for key, value in r["profile"].items()},
                    round=k,
                )
            )
        for i, who in enumerate("AB"):
            for j, window in enumerate(study.WINDOWS):
                hits = [int(r["mask"][4 * i + j]) for r in rec["rounds"]]
                n = rec["cell_counts"][who][window]
                require(sum(hits) == n, "cell count")
                cell_rows.append(
                    dict(
                        **identity,
                        opening=who,
                        window=window,
                        **{f"r{k}": hit for k, hit in enumerate(hits)},
                        successes=n,
                        changed=int(0 < n < 4),
                    )
                )
        for scope in study.SETS:
            for fixed, d in rec[scope].items():
                row = rec["rounds"][d["round"]]
                target = "first" if fixed == "first" else "last"
                other = "first" if target == "last" else "last"
                a = row["n_" + target][d["assignment"]]
                b = row["n_" + other][d["reply"]]
                require(a - b == d["margin"] and b == row[other], "wrong worst case")
                witnesses.append(
                    dict(
                        **identity,
                        rounds=scope,
                        fixed=fixed,
                        reply_constraint=other,
                        assignment=serial(d["assignment"]),
                        all_best=" ".join(map(serial, d["ties"])),
                        adverse_round=d["round"],
                        reply=serial(d["reply"]),
                        fixed_finishes=a,
                        reply_finishes=b,
                        margin=d["margin"],
                    )
                )
    return {
        DATA / "streams-cases.csv": csv_text(pair_rows),
        DATA / "streams-witnesses.csv": csv_text(witnesses),
        DATA / "streams-cells.csv": csv_text(cell_rows),
    }


def tables(summary, tracks):
    body = {k: [] for k in HEAD}
    for r in summary["rounds"]:
        k = r["round"]
        body["streams-rounds"].append(
            [
                k,
                *(
                    r[key]
                    for key in (
                        "own",
                        "late",
                        "early",
                        "borrowed",
                        "free",
                        "both",
                        "first",
                        "last",
                        "favour_last",
                        "tie",
                        "favour_first",
                    )
                ),
                mean(r["percentage_points"]),
            ]
        )
        body["streams-rules"].append(
            [
                k,
                r["own"],
                f"{float(Fraction(r['coin'])):g}",
                r["fast"],
                r["probe"],
                r["fast_rescue"],
                *(f"{r['rule_steps'][rule] / 1_000_000:.2f}" for rule in study.RULES),
            ]
        )
        body["streams-choice"].append(
            [
                k,
                r["k_first"],
                r["k_last"],
                *(
                    mean(r[field])
                    for field in ("uniform", "transfer_first", "transfer_last", "regret_first", "regret_last")
                ),
            ]
        )
        c = r["count_profile"]
        body["streams-conflicts"].append(
            [
                k,
                *(
                    c[field]
                    for field in (
                        "win",
                        "own",
                        "cross",
                        "either",
                        "one",
                        "fast_match",
                        "probe_match",
                        "positive",
                        "negative",
                    )
                ),
            ]
        )
    for name in study.SETS:
        for fixed in study.FIXED:
            r = summary["margins"][name][fixed]
            body["streams-margin"].append(
                [
                    "0–3" if name == "full" else "1–3",
                    NAMES[fixed],
                    "Last" if fixed == "first" else "First",
                    *r["histogram"],
                    r["total"],
                ]
            )
    for key, s in [*tracks.items(), ("All", summary)]:
        body["streams-track"].append(
            [
                label(key) if key != "All" else key,
                s["pairs"],
                *(r["last"] - r["first"] for r in s["rounds"]),
                *(s["margins"]["full"][rule]["total"] for rule in study.FIXED),
                s["stability"]["changed_cells"],
                s["stability"]["changed_direction"],
            ]
        )
    return body


def markdown(summary, work, body):
    d = summary["stability"]
    results = summary["rounds"]
    sign = all(row["last"] > row["first"] for row in results[1:])
    full, fresh = (summary["margins"][name]["last"]["total"] for name in ("full", "fresh"))
    n = work["total"]
    text = {key: md_table(HEAD[key], rows, 3 if key == "streams-margin" else 1) for key, rows in body.items()}
    return f"""# Changing the recovery stream after the same inputs

This [supplementary experiment](streams-plan.md) followed the original [Fastest results](report.md).
Each round uses the same 69 selected pairs, eight assignments per pair and starting guide. The only
change is the common stream of proposals used for replanning within a pair. Round 0 is the earlier search.
The other rounds test three new streams. Every scheduled cell remains, including playback exits.

## Two predictions

The prediction that Last would lead First in every additional round was
**{"supported" if sign else "not supported"}**. The predicted positive margin for one fixed Last
assignment per pair against a stream-specific First assignment was
**{"supported" if full > 0 else "not supported"}**. Its sum was {full} finishes over all four rounds and
{fresh} using just the additional rounds. The latter calculation is supplementary.

OO, OB, BO and BB keep both blocks own, borrow late, borrow early or borrow both, respectively.
Free, Both, First and Last are the best finish counts in hindsight out of 138 receiving cases.
The next three columns compare Last with First by pair. Gap is their difference in percentage points.

{text["streams-rounds"]}

## What the fixed rules did

Use the original [donor choices](../../../../results/research/acg-followup/fast/decisions.json) in every
round. Rescue counts pairs where Last permits two finishes, First does not and Fast attains two.
Coin is the exact fair-coin expectation. Costs are in millions of steps, including direct checks of
the selected finishes. Each use of Probe pays the full cost of both original probes. Each round is
priced separately. The three rounds did not require rerunning the physical probes.

{text["streams-rules"]}

## Unknown stream and a fixed assignment

For each pair choose a joint assignment after seeing the whole specified set of rounds. Keep the same
two windows even in the round least favourable to this assignment compared with the best reply for
that round. Maximise this worst difference. The reply can vary by round. The Fast and Probe rows use
the previously fixed choices instead of maximising. The middle five columns count pairs at each margin.

{text["streams-margin"]}

The summed margin is exact if each pair can face its own adverse round. To see this, fix the assignments.
Each pair can reach its own minimum simultaneously. The worst total is the sum of the minima. Each fixed
assignment can then maximise its own minimum without restricting any other pair. This proves the result
by taking those maximisers together. Last and First use hindsight about the set of rounds. The bound
does not extend to other random streams or imply a single difficult round for all cases.

## Transferring the choices from round 0

F2 and L2 count choices that finish both out of 552 possible joint choices for each constraint. Uniform
gives the sum of expected individual finishes when sampling a legal assignment uniformly within each
pair. This mean agrees for both constraints. F kept and L kept use a uniform draw from the original
maximisers on each pair, with no access to the new outcomes. Each gap is the difference from maximising
anew in that round. Values here are rounded. The case file retains exact fractions.

{text["streams-choice"]}

The [additional decomposition](../layouts/sharing-counts-note.md) was specified during collection.
Where only Last can finish both, the first blocks must be either both own or both crossed. Among Own,
both endings may work or exactly one works. Fast and Probe here count correct choices only in the latter
subset. Plus minus Minus equals L2 minus F2 by the [product identity](../layouts/sharing-counts-report.md).

{text["streams-conflicts"]}

## Stability

The numbers of cells with 0, 1, 2, 3 and 4 successes were {", ".join(map(str, d["cell_counts"]))}.
Of 552 cells, {d["changed_cells"]} changed success status. The direction of the comparison changed in
{d["changed_direction"]} pairs including shifts to or from ties. Of these, {d["flipped"]} had a strict
win for each constraint at least once.

R0 to R3 are differences in optimal counts, Last minus First. The next four columns are each track's
contribution to the fixed margins using all four rounds. The last two columns count changed cells and
changed pair directions. Only represented tracks enter this table.

{text["streams-track"]}

## Collection and checks

The {n["jobs"]:,} additional jobs included {n["early"]} playback exits. There were {n["finishes"]}
finishes with {n["late_crossings"]} late checkpoint crossings on successes. Directly charged work was
{n["charged"]:,} steps including {n["replay"]:,} steps for explicit checks. The reserve was
{n["reserve"]:,}. All handoffs and source-guide scores were checked against the original assignments.
The game verifier's internal steps are outside the meter. Rechecking the same inputs under the same
game logic cannot validate a claim about different states or independently sampled tracks.

The reduced files include [individual assignments](../../../../results/research/acg-followup/fast/streams-cells.csv),
[pair and round data](../../../../results/research/acg-followup/fast/streams-cases.csv) and
[worst cases](../../../../results/research/acg-followup/fast/streams-witnesses.csv).
In those files the two letters of a window give the absolute suppliers. A slash separates the
assignment on A from that on B. The eight binary digits in each mask follow AA, AB, BA, BB
for opening A and then the same order on B. Margin ties use lexical assignment order and the earliest
adverse round. These 69 pairs reuse the original 18 Standard and 69 Once prefixes.
"""


def files(cases, decisions, summary, work, hashes):
    tracks = {
        name: study.aggregate({p: c for p, c in cases.items() if p[0] == name})
        for name in sorted({p[0] for p in cases})
    }
    for key in study.SETS:
        for rule in study.FIXED:
            total = sum(t["margins"][key][rule]["total"] for t in tracks.values())
            require(total == summary["margins"][key][rule]["total"], "track total")
    body = tables(summary, tracks)
    outputs = export(cases, decisions)
    outputs[DATA / "streams-summary.json"] = json_text(
        dict(
            results=summary,
            tracks=tracks,
            acquisition=work,
            inputs=hashes,
        )
    )
    outputs[DOC / "fast/streams-report.md"] = markdown(summary, work, body)
    for name, rows in body.items():
        cols = len(HEAD[name])
        left = 3 if name == "streams-margin" else 1
        outputs[TEX / (name + ".tex")] = tex_table("l" * left + "r" * (cols - left), HEAD[name], rows, small=True)
    return outputs


def verify(write=False):
    work = audit.verify()
    cases, decisions, summary = study.compute(work)
    hashes = {name: sha(DATA / name) for name in ("play/results.json", "streams/results.json", "decisions.json")}
    emit(files(cases, decisions, summary, work, hashes), write)
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    data = verify(args.write)
    print(json_text(data["stability"]))
    print(json_text(data["margins"]))
