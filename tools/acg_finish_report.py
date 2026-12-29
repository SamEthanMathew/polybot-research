"""Account for all new timeouts and every outcome of the prospective playback-first rule."""

from __future__ import annotations

import argparse
from itertools import product

import acg_finish_checks as checks
import acg_layout_verifiers as runtimes
from acg_layout_audit import TRACKS
from acg_report_io import DOC, OUT, TEX, emit, json_text, label, md_table, name, read, require, tex_table

RULES = {
    "standard": "Standard",
    "aligned": "Aligned",
    "timely_standard": "Screen, Standard",
    "full": "Play first",
    "timely": "Screen, play first",
}
MODES = {"own": "Own", "exchange": "Borrowed"}


def outcome(row, rule):
    if rule in ("timely", "timely_standard") and not row["gate"]:
        return 0, None, "skipped"
    if rule in ("standard", "timely_standard"):
        arm = "standard"
    elif rule == "aligned" or row["aligned"]["endpoint"]["finished"]:
        arm = "aligned"
    else:
        arm = "extra"
    end = row[arm]["endpoint"]
    steps = row[arm]["ticks"] + (row["aligned"]["ticks"] if arm == "extra" else 0)
    return steps, end["frame"] if end["finished"] else None, arm


def rate(n, d):
    return 100 * n / d if d else None


def compare(data, rule, prior_ticks, setup):
    both = only = other = neither = sent = direct = extra = won = cost = spent = basecost = checks_needed = 0
    paired = []
    for row in data:
        steps, time, arm = outcome(row, rule)
        work, reference, _ = outcome(row, "standard")
        basecost += work
        sent += int(steps > 0)
        cost += steps
        spent += row["setup"] if steps else 0
        if time is not None:
            won += 1
            direct += int(arm == "aligned")
            extra += int(arm == "extra")
            checks_needed += row["T"] + time
        if time is not None and reference is not None:
            both += 1
            paired.append(time - reference)
        elif time is not None:
            only += 1
        elif reference is not None:
            other += 1
        else:
            neither += 1
    require(both + only + other + neither == len(data) and both + only == won, "unmatched finish")
    require(rule not in ("full", "timely") or won == direct + extra, "finish source")
    savings = basecost - cost
    return dict(
        n=len(data),
        eligible=sent,
        finished=won,
        direct=direct,
        extra=extra,
        both=both,
        only=only,
        standard_only=other,
        neither=neither,
        faster=sum(x < 0 for x in paired),
        tied=paired.count(0),
        slower=sum(x > 0 for x in paired),
        time_difference_ms=sum(paired),
        min_time_change=min(paired, default=None),
        max_time_change=max(paired, default=None),
        setup_on_admitted=spent,
        steps=cost,
        replay_success=checks_needed,
        steps_saved=savings,
        saved_pct=rate(savings, basecost),
        saved_with_common_setup=rate(savings, basecost + setup) if basecost else None,
        saved_with_prior=rate(savings, basecost + prior_ticks) if basecost else None,
    )


def block(original, results):
    jobs = [(k, r) for k, r in original.items() if r["terminal"] == "limit"]
    data = [results[k] for k, _ in jobs]

    def sums(col):
        return sum(r[col] for r in data)

    prior = sum(r["ticks"] for r in original.values())
    earlier_checks = sum(r["base_ms"] + 3 * r["finish_ms"] for r in original.values() if r["terminal"] == "finish")
    setup = sums("setup")
    records = [r[arm] for r in data for arm in checks.BRANCHES if r[arm] is not None]
    first = sum(r["terminal"] == "finish" for r in original.values())
    arms = {rule: compare(data, rule, prior, setup) for rule in RULES}
    full = arms["standard"]
    baseline = prior + earlier_checks + full["steps"] + full["replay_success"]
    for a in arms.values():
        a["cumulative"] = first + a["finished"]
        a["with_replays"] = prior + earlier_checks + a["steps"] + a["replay_success"]
        a["saved_with_prior_and_checks"] = rate(baseline - a["with_replays"], baseline) if data else None
    incomplete = 0
    late = 0
    for k, p in jobs:
        frames = results[k]["crossings"]
        limits = p["checkpoint_limits"]
        if len(frames) < len(limits):
            incomplete += 1
        elif any(f > d for f, d in zip(frames, limits, strict=True)):
            late += 1
    require(sums("gate") + incomplete + late == len(data), "screen partition")
    return dict(
        n=len(original),
        prior_steps=prior,
        prior_checks=earlier_checks,
        missing=incomplete,
        complete_late=late,
        last_deadline_after=sum(p["checkpoint_limits"][-1] > p["limit_ms"] for _, p in jobs),
        first=first,
        failed_earlier=len(original) - first - len(data),
        on_time=sums("gate"),
        timeouts=len(data),
        setup=setup,
        measured_steps=sums("ticks"),
        acquired_records=len(records),
        acquisition_verification=sum(r["verification"]["verification_steps"] for r in records),
        calls=sum(r["verification"]["verifier_calls"] for r in records),
        changed_full_hash_L=sum(results[k]["saved"]["state_sha256"] != p["cutoff"]["state_sha256"] for k, p in jobs),
        changed_full_hash_handoff=sum(
            results[k]["handoff"]["state_sha256"] != p["handoff"]["state_sha256"] for k, p in jobs
        ),
        aligned_in_first=sum(r["aligned"]["endpoint"]["finished"] and r["aligned"]["ticks"] <= 1000 for r in data),
        second=sum(len(r["standard"]["path"]) == 2 for r in data),
        second_wins=sum(len(r["standard"]["path"]) == 2 and r["standard"]["endpoint"]["finished"] for r in data),
        second_wins_edited=sum(
            len(r["standard"]["path"]) == 2
            and r["standard"]["endpoint"]["finished"]
            and r["standard"]["path"][1]["index"] != 0
            for r in data
        ),
        policies=arms,
    )


def aggregate(original, rows):
    def subset(test):
        return block({k: r for k, r in original.items() if test(k)}, rows)

    require(set(rows) == {k for k, r in original.items() if r["terminal"] == "limit"}, "lost timeout")
    whole = block(original, rows)
    by_track = {t: subset(lambda k, t=t: k[0] == t) for t in TRACKS}
    cells = {
        f"{h}_{mode}": subset(lambda k, h=h, mode=mode: k[3:5] == (mode, h)) for h, mode in product((3000, 8000), MODES)
    }
    require(all(r["n"] * 4 == whole["n"] for r in cells.values()), "unbalanced cohorts")
    for blocks in (by_track, cells):
        for key in (
            "n",
            "first",
            "prior_steps",
            "on_time",
            "timeouts",
            "calls",
            "acquisition_verification",
            "measured_steps",
        ):
            require(whole[key] == sum(b[key] for b in blocks.values()), "wrong aggregation")
        for rule in RULES:
            for metric in (
                "eligible",
                "finished",
                "steps",
                "steps_saved",
                "both",
                "only",
                "standard_only",
                "time_difference_ms",
            ):
                require(
                    whole["policies"][rule][metric] == sum(b["policies"][rule][metric] for b in blocks.values()),
                    "policy partition",
                )
    return dict(overall=whole, by_track=by_track, cells=cells)


def pct(value):
    return "---" if value is None else f"{value:.1f}"


def tables(stats):
    main = []
    for k, n in RULES.items():
        p = stats["overall"]["policies"][k]
        main.append(
            [
                n,
                p["eligible"],
                p["finished"],
                p["both"],
                p["only"],
                p["standard_only"],
                p["neither"],
                f"{p['steps']:,}",
                pct(p["saved_pct"]),
            ]
        )
    groups = []
    entries = [(label(t), stats["by_track"][t]) for t in TRACKS]
    entries.extend(
        (MODES[m] + " " + str(h // 1000), stats["cells"][f"{h}_{m}"]) for h, m in product((3000, 8000), MODES)
    )
    for title, r in [*entries, ("All", stats["overall"])]:
        q = r["policies"]["timely"]
        groups.append(
            [
                title,
                r["n"],
                r["first"],
                r["timeouts"],
                r["on_time"],
                r["policies"]["standard"]["finished"],
                q["direct"],
                q["extra"],
                q["only"],
                q["standard_only"],
                pct(q["saved_pct"]),
            ]
        )
    return {
        "finish-rules": (
            "lrrrrrrrr",
            ["Policy", "Tried", "Fin", "Both", "Only", "S only", "Neither", "Steps", "Saved"],
            main,
        ),
        "finish-groups": (
            "lrrrrrrrrrr",
            ["Group", "N", "Old", "Limit", "Test", "S", "Play", "Add", "Only", "S only", "Saved"],
            groups,
        ),
    }


def report(stats):
    y = stats["overall"]
    full = y["policies"]["standard"]
    rule = y["policies"]["timely"]
    late = y["policies"]["timely_standard"]
    rows = []
    for k, title in RULES.items():
        p = y["policies"][k]
        rows.append(
            [
                title,
                p["eligible"],
                p["finished"],
                p["faster"],
                p["tied"],
                p["slower"],
                p["time_difference_ms"],
                f"{p['steps']:,}",
                f"{p['replay_success']:,}",
            ]
        )
    work = md_table(["Policy", "Tried", "Finish", "Faster", "Same", "Slower", "Net ms", "Steps", "Check"], rows)
    lines = []
    for t, c in stats["by_track"].items():
        p = c["policies"]["timely"]
        lines.append(
            [
                name(t),
                c["n"],
                c["first"],
                c["timeouts"],
                p["eligible"],
                p["direct"],
                p["extra"],
                p["both"],
                p["only"],
                p["standard_only"],
                p["neither"],
                pct(p["saved_pct"]),
            ]
        )
    table = md_table(
        ["Layout", "N", "Old", "Limit", "Tried", "Play", "Extra", "Both", "Only", "S only", "Neither", "Saved %"], lines
    )
    tests = []
    for group, c in stats["verification"].items():
        for runtime in ("gjs", "browser"):
            tests.append(
                [
                    group,
                    runtime,
                    c["total"],
                    c["distinct"],
                    *c["responses"][runtime],
                    sum(v["backend"] == runtime for v in c["mismatches"]),
                ]
            )
    responses = md_table(["Study", "Worker", "Laps", "Distinct", "Accepted", "Early", "Late", "Differences"], tests, 2)
    return f"""# Playback before search on the additional layouts

[Local plan](finish-plan.md) · [State comparisons](finish-measurement.md) · [Numerical
summary](../../../../results/research/acg-followup/layouts/finish-summary.json)

The {y["n"]} starting-guide assignments yielded {y["first"]} original finishes and {y["failed_earlier"]} stops
before the original limit. We retained these results and compared extensions of the other {y["timeouts"]}
assignments with histories fixed through T + 300 ms. Unlike the earlier diagnostic, the original search here used
checkpoint cutoffs. Changing the final time at the outset could change these histories.

## Primary comparison

Standard from the limit finished {full["finished"]} more. The rule finished {rule["finished"]} more. On the same
timeouts {rule["both"]} finished both, {rule["only"]} only under the rule, {rule["standard_only"]} only under
Standard and {rule["neither"]} under neither. It saved {pct(rule["saved_pct"])}% of post-limit steps. This becomes
{pct(rule["saved_with_common_setup"])}% if both pay for reconstructing every history and
{pct(rule["saved_with_prior"])}% when including the preceding search instead. With preceding search and direct
checks on all accepted outcomes the saving is {pct(rule["saved_with_prior_and_checks"])}%. The latter charges
T + 3F for each pre-limit finish and T + F for each late finish. Within the same screen, savings are
{pct(rate(late["steps"] - rule["steps"], late["steps"]))}% of Standard's extension work. A dash indicates no
denominator.

The screen requires all checkpoints crossed within the strict two-second allowances by the old limit. Play first
tries continuous aligned playback for 1,700 ms. If it fails, start a new Standard decision at the old limit.
Commit its first action and, if unfinished, follow the reference with fresh alignment for the remaining 700 ms.
The rule applies this procedure after screening. Standard can instead search a second time. Aligned alone makes no
edits. Every method uses the original starting guide.

{work}

Time comparisons use joint finishes against Standard. Net ms is the sum of policy minus Standard times on these
assignments. Steps count continuation work and Check charges replay of source and output for an accepted finish,
excluding opaque verifier work. Original search used {y["prior_steps"]:,} steps. Reconstruction cost
{y["setup"]:,}. Measuring all policies used {y["measured_steps"]:,} steps including setup. Uninterrupted checks of
{y["acquired_records"]} paths used {y["acquisition_verification"]:,} further steps with {y["calls"]} calls to the
game verifier.

## Outcomes by layout

The screen admitted {y["on_time"]} histories. At the limit {y["missing"]} still lacked a checkpoint and
{y["complete_late"]} had completed every checkpoint but crossed at least one late. The last checkpoint deadline
fell after the limit for {y["last_deadline_after"]} timeouts. On seven of the nine layouts the earlier guard
can eliminate an attempt before the limit for missing this checkpoint. Admissions here are conditioned on
surviving those checks.

N includes all assigned cases. Old counts the original finishes, Limit the original timeouts. Play and Extra
partition the rule's newly verified finishes, first by aligned playback and then by the additional decision. The
four comparison columns contrast the rule with Standard on all timeouts.

{table}

While the prior solver built three traces, only the starting trace was needed after the limit. All input and
decoded state fields agreed at the handoff and cutoff except the object identifier, excluded from the state
comparison. Full allocation hashes differed on {y["changed_full_hash_handoff"]} handoffs and
{y["changed_full_hash_L"]} final-limit states. The full state is checked within the one-trace branches.

## Verification in two worker environments

Every successful immediate trial and every successful continuation branch from this additional study is sent at
its recorded time and one tick either side. Laps counts occurrences, including repeated successes. Distinct counts
unique triples of track, time and applied-input digest within the study. Accepted, Early and Late count positive
answers at the corresponding times. Differences are deviations from acceptance only at the claimed time. Neither
test runs the live game.

{responses}
"""


def verify(write=False):
    rows = checks.verify()
    parent = {tuple(x["job"]): x["row"] for x in read(checks.PARENT)["jobs"] if x["row"]["guide"] == "source"}
    data = aggregate(parent, rows)
    timing = read(OUT.parent / "acg-audit/replay.json")["tracks"]
    sources = {t: max(timing[t]["tas"], key=lambda x: x["frames"]) for t in TRACKS}
    delta = {t: r["crossings"][-1] + 1700 - r["frames"] for t, r in sources.items()}
    require({k: v for k, v in delta.items() if v >= -1} == {"desert-4": 87, "summer-6": 275}, "checkpoint timing")
    for key, row in parent.items():
        require(
            sources[key[0]]["frames"] == row["base_ms"]
            and row["checkpoint_limits"] == [q + 2000 for q in sources[key[0]]["crossings"]],
            "different guides",
        )
    data["last_checkpoint_minus_limit_ms"] = delta
    data["verification"] = {g: runtimes.verify(g) for g in runtimes.GROUPS}
    require(data["verification"]["finish"]["total"] == data["overall"]["calls"], "runtime coverage")
    outputs = {DOC / "layouts/finish-report.md": report(data), OUT / "layouts/finish-summary.json": json_text(data)}
    for k, b in tables(data).items():
        outputs[TEX / (k + ".tex")] = tex_table(*b, True)
    emit(outputs, write)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    result = verify(args.write)
    print(result["overall"]["policies"]["timely"])
