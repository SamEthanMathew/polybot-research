"""An offline editing comparison with an immutable verified incumbent at the disputed cut."""

from __future__ import annotations

import argparse
from collections import Counter
from itertools import product

import acg_incumbent_audit as earlier
import acg_incumbent_choices as predictions
from acg_layout_audit import TRACKS
from acg_report_io import DOC, TEX, csv_text, emit, json_text, label, md_table, name, require, tex_table

TARGET = predictions.FOLDER
RULES = {"now": "Now", "own": "Own", "exchange": "Borrow", "solo": "Own probe", "both": "Two probes"}
BUDGET = 26_500_000
NAMES = {"old": "Five", "new": "Nine"}


def outcome(x, added):
    """Charge one attempted pass. Keep every failure in the denominator."""
    raw = x["finish_ms"]
    check = x["base_ms"] + 3 * raw if raw else 0
    require((raw is not None) == bool(x["verified"]) == (x["terminal"] == "finish"), "unverified time")
    require((raw is not None) == bool(x["input_sha256"]), "missing control hash")
    return dict(finish=raw, work=x["ticks"] + added + check, check=check, digest=x["input_sha256"])


def prior():
    gen, cases, sources = earlier.originals()
    table, _, _ = earlier.searches(cases, sources)
    data = []
    for k, c in cases.items():
        a, b = c["own"], c["other"]
        T, F, G = a["base_ms"], a["finish_ms"], b["finish_ms"]
        inc = min(T, F) if earlier.matches_source(a, c["b"]) else F
        for h in predictions.DURATIONS:
            rows = dict(
                now=table["immediate"][k], own=table[f"own_{h // 1000}"][k], exchange=table[f"borrowed_{h // 1000}"][k]
            )
            require(len({r["stream"] for r in rows.values()}) == 1, "mismatched stream")
            require(all(r["prefix_sha256"] == c["prefix"] for r in rows.values()), "historical prefix")
            opts = {j: outcome(r, F + G) for j, r in rows.items()}
            own, partner = rows["own"], rows["exchange"]

            def value(x):
                if not x["path"]:
                    require(x["terminal"] == "deadline", "inspect historical playback finish")
                    return None
                return x["base_ms"] + x["release"]["value"]

            p, q = value(own), value(partner)
            policy = dict(
                own_estimate=p,
                exchange_estimate=q,
                own_probe_steps=own["prefix_ticks"],
                exchange_probe_steps=partner["prefix_ticks"],
                **predictions.choose(inc, p, q),
            )
            data.append(trial("old", k, h, T, F, G, inc, opts, policy))
    return data, sum(s["ticks"] for s in gen)


def additional():
    decisions = predictions.confirm()
    gen = predictions.ledger("generation")
    now = predictions.ledger("immediate")
    locked = predictions.ledger("recovery")
    data = []
    for p in decisions["rows"]:
        t, r, a, h = p["key"]
        k = t, r, a
        row = now[*k, "immediate", 0, "source"]["row"]
        rows = {"now": row, **{mode: locked[*k, mode, h, "source"]["row"] for mode in predictions.MODES}}
        require(len({v["stream"] for v in rows.values()}) == 1, "stream mismatch")
        require(len({v["prefix_sha256"] for v in rows.values()}) == 1, "prefix mismatch")
        require(len({v["reference_ticks"] for v in rows.values()}) == 1, "traces mismatch")
        T, F = row["base_ms"], gen[t, r, a]["row"]["finish_ms"]
        G = gen[t, r, "once" if a == "standard" else "standard"]["row"]["finish_ms"]
        require(row["reference_ticks"] == T + F + G, "incorrect setup")
        require(F == p["receiver_ms"], "wrong saved lap")
        for key in predictions.MODES:
            require(predictions.estimate(rows[key]) == p[key + "_estimate"], "probe prediction changed")
            require(rows[key]["handoff"]["frame"] == p[key + "_probe_steps"], "probe cost changed")
        data.append(trial("new", k, h, T, F, G, p["incumbent_ms"], {j: outcome(x, 0) for j, x in rows.items()}, p))
    require(len(locked) == len(data) * 6 == len(now) * 12, "incomplete assigned outcomes")
    return data, sum(x["row"]["ticks"] for x in gen.values())


def trial(panel, k, h, T, F, G, inc, opts, p):
    free = min(T, F, G)
    require(free <= inc <= F <= T + 300 <= 50100, "inconsistent incumbents")
    out = dict(
        panel=panel,
        track=k[0],
        label="-".join(str(v) for v in k[1:-1]),
        receiver=k[-1],
        h=h,
        T=T,
        receiver_ms=F,
        other_ms=G,
        incumbent_ms=inc,
        restart_ms=free,
    )
    for col in ("own_estimate", "exchange_estimate", "own_probe_steps", "exchange_probe_steps"):
        out[col] = p[col]
    for rule in RULES:
        option = p[rule] if rule in ("solo", "both") else rule
        branch = opts[option]
        amount = 0
        if rule in ("solo", "both"):
            amount += p["own_probe_steps"]
        if rule == "both":
            amount += p["exchange_probe_steps"]
        cost = branch["work"] + amount
        require(0 < cost <= BUDGET, "decision exceeded common ceiling")
        raw = branch["finish"]
        gain = max(0, inc - (raw or inc))
        unrestricted = max(0, free - (raw or free))
        record = dict(
            choice=option,
            finish=raw,
            retained=inc - gain,
            gain=gain,
            free_gain=unrestricted,
            steps=cost,
            probes=amount,
            checks=branch["check"],
            attempt_sha256=branch["digest"],
        )
        out.update({rule + "_" + key: value for key, value in record.items()})
    out["ceiling"] = max(out[k + "_gain"] for k in ("now", "own", "exchange"))
    require(out["both_choice"] in {"exchange", out["solo_choice"]}, "rule changed without donor")
    return out


def policy_results(data, key):
    values = [u[key + "_gain"] for u in data]
    deltas = [v - x["now_gain"] for x, v in zip(data, values, strict=True)]
    opts = Counter(x[key + "_choice"] for x in data)
    require(sum(opts.values()) == len(data) and set(opts) <= {"now", "own", "exchange"}, "unknown branch")
    total = sum(values)
    return dict(
        n=len(data),
        now=opts["now"],
        own=opts["own"],
        borrowed=opts["exchange"],
        attempted_finishes=sum(x[key + "_finish"] is not None for x in data),
        improvements=sum(v > 0 for v in values),
        gain=total,
        max_gain=max(values, default=None),
        mean_gain=total / len(data) if data else None,
        restart_improvements=sum(x[key + "_free_gain"] > 0 for x in data),
        restart_gain=sum(x[key + "_free_gain"] for x in data),
        better=sum(v > 0 for v in deltas),
        equal=deltas.count(0),
        worse=sum(v < 0 for v in deltas),
        delta=sum(deltas),
        largest_change=max(deltas, default=None),
        smallest_change=min(deltas, default=None),
        steps=sum(x[key + "_steps"] for x in data),
        max_steps=max((x[key + "_steps"] for x in data), default=None),
        probes=sum(x[key + "_probes"] for x in data),
        checks=sum(x[key + "_checks"] for x in data),
    )


def compare(data):
    policies = {k: policy_results(data, k) for k in RULES}
    both, solo = policies["both"], policies["solo"]
    diff = [x["both_gain"] - x["solo_gain"] for x in data]
    require(sum(diff) == both["gain"] - solo["gain"], "increment from donor")
    require(all(x["both_choice"] == "exchange" or v == 0 for x, v in zip(data, diff, strict=True)), "unexpected change")
    return dict(
        n=len(data),
        controls=policies,
        donor_delta=sum(diff),
        donor_better=sum(v > 0 for v in diff),
        donor_worse=sum(v < 0 for v in diff),
        donor_equal=diff.count(0),
        retained_incumbent_gain=0,
        hindsight_gain=sum(x["ceiling"] for x in data),
        hindsight_wins=sum(x["ceiling"] > 0 for x in data),
    )


def summarize(study, tracks):
    data, gen = study
    n = len(data) // 2
    require(len(set((x["track"], x["label"], x["receiver"], x["h"]) for x in data)) == 2 * n, "duplicate attempt")
    total = {}
    by_track = {}
    for h in predictions.DURATIONS:
        part = [x for x in data if x["h"] == h]
        require(len(part) == n, "wrong number of receivers")
        total[str(h)] = compare(part)
        details = {t: compare([x for x in part if x["track"] == t]) for t in tracks}
        by_track[str(h)] = details
        for policy in RULES:
            require(
                sum(r["controls"][policy]["gain"] for r in details.values())
                == total[str(h)]["controls"][policy]["gain"],
                "track partition",
            )
    return dict(n=n, generation_ticks=gen, totals=total, tracks=by_track)


def tables(stats):
    main, probes, group = [], [], []
    for panel, h in product(NAMES, ("3000", "8000")):
        c = stats[panel]["totals"][h]
        for rule in RULES:
            s = c["controls"][rule]
            main.append(
                [
                    NAMES[panel],
                    h[0],
                    RULES[rule],
                    s["attempted_finishes"],
                    s["improvements"],
                    f"{s['gain']:,}",
                    s["max_gain"] if s["n"] else "---",
                    s["restart_improvements"],
                    s["restart_gain"],
                    f"{s['steps'] / 1e6:,.1f}",
                ]
            )
        for rule in ("solo", "both"):
            s = c["controls"][rule]
            probes.append(
                [
                    NAMES[panel],
                    h[0],
                    RULES[rule],
                    s["now"],
                    s["own"],
                    s["borrowed"],
                    s["better"],
                    s["equal"],
                    s["worse"],
                    s["delta"],
                ]
            )
        for t, block in stats[panel]["tracks"][h].items():
            s = block["controls"]
            group.append(
                [
                    NAMES[panel],
                    h[0],
                    label(t),
                    block["n"],
                    *[s[k]["gain"] for k in RULES],
                    s["both"]["delta"],
                    block["donor_delta"],
                    block["hindsight_gain"],
                ]
            )
    return {
        "edit-rules": (
            "lllrrrrrrr",
            ["Set", "s", "Rule", "Fin", "Win", "Gain", "Max", "Best", "ms", "Cost"],
            main,
        ),
        "edit-probes": (
            "lllrrrrrrr",
            ["Set", "s", "Rule", "Now", "Own", "Borrow", "Better", "Tie", "Worse", "Change"],
            probes,
        ),
        "edit-tracks": (
            "lllrrrrrrrrr",
            ["Set", "s", "Track", "N", "Now", "Own", "Borr.", "One", "Two", "vs Now", "vs One", "Any"],
            group,
        ),
    }


def report(stats):
    x = stats["new"]["totals"]["3000"]
    y = x["controls"]["both"]
    rows = []
    for panel, h in product(NAMES, ("3000", "8000")):
        c = stats[panel]["totals"][h]
        for rule in RULES:
            s = c["controls"][rule]
            rows.append(
                [
                    NAMES[panel],
                    h[0],
                    RULES[rule],
                    s["n"],
                    s["attempted_finishes"],
                    s["improvements"],
                    s["gain"],
                    s["delta"],
                    s["restart_gain"],
                    f"{s['steps']:,}",
                ]
            )
        rows.append(
            [NAMES[panel], h[0], "Hindsight", c["n"], "—", c["hindsight_wins"], c["hindsight_gain"], "—", "—", "—"]
        )
    groups = md_table(["Layouts", "s", "Rule", "N", "Fin", "Win", "Gain", "vs Now", "Restart", "Steps"], rows, 3)
    detail = []
    for panel, h in product(NAMES, ("3000", "8000")):
        for t, c in stats[panel]["tracks"][h].items():
            s = c["controls"]["both"]
            detail.append(
                [
                    name(t),
                    h[0],
                    s["n"],
                    s["now"],
                    s["own"],
                    s["borrowed"],
                    s["better"],
                    s["equal"],
                    s["worse"],
                    s["delta"],
                    c["donor_delta"],
                ]
            )
    tracks = md_table(
        ["Layout", "s", "N", "Now", "Own", "Borrow", "Better", "Equal", "Worse", "vs Now", "vs one"], detail, 1
    )
    return f"""# Editing one lap while keeping the previous solution

[Plan](incumbent-plan.md) · [Predictions](../../../../results/research/acg-followup/layouts/incumbent-policy.json)
· [Outcomes](../../../../results/research/acg-followup/layouts/incumbent-attempts.csv)

## Three-second result on the additional panel

Across {x["n"]} receiving cases the rule that tests both windows changed total improvement by {y["delta"]:+,} ms
versus immediate replanning. Per receiver the retained time was better on {y["better"]}, unchanged on {y["equal"]}
and worse on {y["worse"]}. Using the borrowed probe changed {y["borrowed"]} choices and total improvement by
{x["donor_delta"]:+,} ms versus testing only the receiver's own window. These comparisons were fixed before
observing the new outcomes. The original five tracks informed the design.

## Which edit was attempted?

At the split retain the best known finish compatible with the existing prefix. A failed or slower edit cannot hurt
that time. Each rule can try one pass. Now, Own and Borrow simply try the named pass. Own probe can switch from
immediate replanning to playing the own controls first if their estimated time beats the saved lap. Two probes
tests that window and its partner, choosing the lowest estimate below the incumbent or using Now if neither
qualifies. Own wins ties between windows. The probe scores are computed before the search. Hindsight credits the
best improvement from the three attempts, which the one-pass rule cannot observe.

Fin counts raw finishes and Win counts improvements. Gain sums saved milliseconds, with a zero for every failed or
non-improving attempt. The next column subtracts Now's gain. Restart credits only improvements over all three
prior laps. The same Now attempts appear for both durations. Five and Nine name the attempted layout sets,
including any tracks with no qualifying pair. Keep the results for these sets separate.

{groups}

The standardised ceiling is {BUDGET:,} simulator steps per decision. Steps include three trace lengths and a
direct-check charge of T + 3F on a finish, plus fresh playback from zero for each probe. This accounts for work
even when a probe leads to no change of plan. It excludes opaque checks, trace acquisition, process overhead and
untried options. The earlier generation trials used {stats["old"]["generation_ticks"]:,} steps across 400 passes,
the additional generation trials {stats["new"]["generation_ticks"]:,} across 144. Deployment assumes these
solutions already exist. The two conditional rules use independent lookups in the sealed records. The work needed
to measure all possible outcomes is larger.

## Per-layout comparison of the two-probe rule

The three choice columns partition N, as do the three comparisons with immediate replanning after retention. The
final columns compare total retained milliseconds gained with Now and the Own-only rule. A zero for N means no
assigned receivers on that track.

{tracks}

The labels and source laps are reused. Both receiving directions in a pair are dependent. A decision made at the
split can retain an earlier solution. After executing different controls, the same solution may cease to be
available. These results concern offline editing with a common ceiling and unequal realised work.
"""


def verify(write=False):
    old, new = prior(), additional()
    stats = dict(old=summarize(old, earlier.TRACKS), new=summarize(new, TRACKS))
    require(stats["old"]["n"] == 244, "original case count")
    outputs = {
        TARGET / "incumbent-summary.json": json_text(stats),
        TARGET / "incumbent-attempts.csv": csv_text(old[0] + new[0]),
        DOC / "layouts/incumbent-report.md": report(stats),
    }
    for key, body in tables(stats).items():
        outputs[TEX / (key + ".tex")] = tex_table(*body, True)
    emit(outputs, write)
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    stats = verify(args.write)
    print(stats["new"]["totals"]["3000"]["controls"]["both"])
