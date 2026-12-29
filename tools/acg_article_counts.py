"""Calculate article and companion tables directly from the historical, reduced ledgers.

This check uses no local game information. It is deliberately independent of the
existing exchange table generator, which primarily reads precomputed summaries.
"""

import argparse
import csv
from collections import Counter
from itertools import product
from pathlib import Path
from statistics import mean, median

from acg_playback_transitions import TRACK_PAIRS
from acg_report_io import HISTORY, OUT, TEX, emit, json_text, read, require, sha, tex_table

EX = HISTORY.parent / "acg-extension"
ARMS = ("standard", "once")
KEY = ("track", "seed", "worker")
STAGES = ("opening", "last_8", "last_3", "last_1")
TAGS = [r"$b$", r"$T-8$\,s", r"$T-3$\,s", r"$T-1$\,s"]


def data(name, folder=HISTORY):
    with (folder / (name + ".csv")).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def index(rows, *fields):
    keys = {tuple(str(r[k]) for k in KEY + fields): r for r in rows}
    require(len(rows) == len(keys), "duplicate case in CSV")
    return keys


def table(labels, rows):
    return tex_table("l" + "r" * (len(labels) - 1), labels, rows, True)


def sumcol(rows, key):
    return sum(int(r[key]) for r in rows)


def wins(delta):
    return [sum(x > 0 for x in delta), delta.count(0), sum(x < 0 for x in delta)]


def opening(stats, output):
    cases = index(data("departure_cases"))
    candidates = index([r for r in read(EX / "development.json")["rows"] if r["scheme"] in ARMS], "scheme")
    used = data("opening_measures")
    eligible = index(used)
    boundary = index([r for r in data("paired_separation") if r["seconds"] == "0"], "donor")
    rows = []
    paired = set()
    for t, n in TRACK_PAIRS.items():
        ids = [k for k in cases if k[0] == t]
        require(len(ids) == 40, "generation denominator")
        T = int(cases[ids[0]]["T"])
        count = [0, 0]
        distances = []
        for k in ids:
            r = cases[k]
            require(int(r["T"]) == T and r["standard_choice"] == "0" and int(r["once_choice"]) > 0, "split")
            both = True
            for j, arm in enumerate(ARMS):
                other = candidates[*k, arm]
                finished = bool(r[arm + "_finish_ms"])
                require(finished == bool(other["verified"]) and T == other["base_ms"], "generator status")
                require(int(r["b"]) == other["first_split"] + 1000, "cut time")
                if finished:
                    require(int(r[arm + "_finish_ms"]) == other["finish_ms"], "verified time")
                count[j] += finished
                both &= finished
            require(both == (k in eligible), "different double finishes")
            if both:
                paired.add(k)
                require(
                    boundary[*k, "standard"]["separation_m"] == boundary[*k, "once"]["separation_m"], "cut position"
                )
                distances.append(float(boundary[*k, "standard"]["separation_m"]))
        require(len(distances) == n, "paired layout count")
        rows.append([t.title().replace("-", "~"), f"{T / 1000:.3f}", *count, n, f"{100 * median(distances):.2f}"])
    require(len(paired) == len(eligible) == 122 and len(cases) == 200, "unaccounted attempts")
    output["cohorts"] = table(["Track", "$T$ (s)", "Standard", "Once", "Both", "Dist. (cm)"], rows)
    exposure = Counter(tuple(bool(r[a + "_finish_ms"]) for a in ARMS) for r in cases.values())
    require(
        [exposure[k] for k in ((True, True), (True, False), (False, True), (False, False))] == [122, 56, 13, 9],
        "selection",
    )
    require(
        sum(r["b"] == "1000" for r in cases.values()) == 188 and sum(r["b"] == "1000" for r in used) == 119,
        "cut counts",
    )
    require(all(r["same_contacts"] == "1" and r["wheels_a"] == r["wheels_b"] == "4" for r in used), "wheel states")
    stats["opening_medians"] = {
        k: median(float(r[k]) for r in used)
        for k in ("speed_a", "speed_b", "speed_gap", "fd_gap", "changed_1", "changed_3", "changed_8")
    }
    stats["separation"] = {}
    checks = index(data("paired_separation"), "donor", "seconds")
    for h in (0, 1, 3, 5, 8):
        frames = [checks[*k, donor, str(h)] for k in paired for donor in ARMS]
        stats["separation"][str(h)] = dict(
            distance_m=median(float(r["separation_m"]) for r in frames),
            heading_deg=median(float(r["heading_deg"]) for r in frames),
            near=sumcol(frames, "close"),
        )
    require([r["near"] for r in stats["separation"].values()] == [244, 241, 216, 115, 26], "matched window counts")
    alternate = index(data("edited_cases"), "donor")
    double = {k[:3] for k in alternate}
    require(len(alternate) == 224 and len(double) == 112 and len(double & paired) == 104, "alternative pair overlap")
    require(all(r["self_ms"] and not r["cross_ms"] for r in alternate.values()), "edited outcomes")
    stats["edited"] = dict(
        median_cm=100 * median(float(r["distance_m"]) for r in alternate.values()),
        improved=sum(int(r["self_ms"]) < int(r["T"]) for r in alternate.values()),
        median_candidates=median(int(r["eligible"]) for r in cases.values()),
    )
    departures = []
    for arm in (*ARMS, "forced", "uniform"):
        gains = [int(r[arm + "_gain_ms"]) for r in cases.values()]
        diff = [int(r["once_gain_ms"]) - int(r[arm + "_gain_ms"]) for r in cases.values()]
        require(
            all(
                int(r[arm + "_gain_ms"]) == max(0, int(r["T"]) - int(r[arm + "_finish_ms"] or r["T"]))
                for r in cases.values()
            ),
            "incorrect gain",
        )
        departures.append(
            [
                arm.title(),
                sum(bool(r[arm + "_finish_ms"]) for r in cases.values()),
                sum(x > 0 for x in gains),
                sum(gains),
                f"{mean(gains):.2f}",
                "---" if arm == "once" else "/".join(map(str, wins(diff))),
            ]
        )
    output["departure"] = table(["Choice", "Finished", "Improved", "Total (ms)", "Mean (ms)", "Once W/T/L"], departures)
    return paired


def cuts(stats, output, paired):
    lookup = index(data("late_cases"), "stage", "receiver")
    controls = index(data("cut_controls"), "stage", "receiver")
    require(lookup.keys() == controls.keys() and len(lookup) == 976, "late cells")
    rows = []
    stats["cuts"] = {}
    for name, tag in zip(STAGES, TAGS, strict=True):
        ids = [(*k, name, a) for k in sorted(paired) for a in ARMS]
        group = [lookup[k] for k in ids]
        simple = [controls[k] for k in ids]
        require(
            all(
                x["same_checkpoint"] == x["changed"] == "1"
                and x["completed"] == y["exchange"]
                and x["cross_ms"] == y["exchange_ms"]
                and x["own_ms"] == y["own_ms"]
                for x, y in zip(group, simple, strict=True)
            ),
            "timing or control disagreement",
        )
        require(
            all(
                (float(r["distance_m"]) <= 2 and float(r["heading_deg"]) <= 30) == bool(int(r["close"])) for r in group
            ),
            "tolerances",
        )
        require(
            all(not r["cross_ms"] or int(r["own_ms"]) <= int(r["cross_ms"]) <= int(r["T"]) + 2000 for r in group),
            "time comparison",
        )
        require(sum(int(r["own_ms"]) < int(r["T"]) for r in group) == 22, "original improvements")
        sub = []
        for flag in ("1", "0"):
            g = [r for r in group if r["close"] == flag]
            sub.append(f"{sumcol(g, 'completed')}/{len(g)}" if g else "---")
        rows.append(
            [
                tag,
                f"{100 * median(float(r['distance_m']) for r in group):.2f}",
                sumcol(group, "completed"),
                *sub,
                sum(int(r["cross_gain_ms"]) > 0 for r in group),
                sumcol(simple, "hold"),
                sumcol(simple, "throttle"),
            ]
        )
        stats["cuts"][name] = dict(
            median_delay=median(int(r["first_change_ms"]) for r in group),
            left_ms=[min(int(r["left_ms"]) for r in group), max(int(r["left_ms"]) for r in group)],
            within_300=sum(bool(r["cross_ms"]) and int(r["cross_ms"]) <= int(r["T"]) + 300 for r in group),
            exchange_vs_hold=wins([int(r["exchange"]) - int(r["hold"]) for r in simple]),
            overlap=sum(r["exchange"] == "1" and "1" in (r["hold"], r["throttle"]) for r in simple),
        )
    output["late"] = table(["Cut", "Dist. (cm)", "Cross", "Near", "Outside", "Kept", "Hold", "Throttle"], rows)
    first = ("desert-1", "7", "0")

    def point(s):
        return [lookup[*first, s, a] for a in ARMS]

    require(
        [r["own_ms"] for r in point("opening")] == ["25161", "25216"]
        and all(r["first_change_ms"] == "1444" and not r["cross_ms"] for r in point("opening")),
        "intro opening",
    )
    require(
        round(100 * float(point("opening")[0]["distance_m"]), 2) == 1.08
        and round(float(point("last_1")[0]["distance_m"]), 2) == 5.63
        and [r["cross_ms"] for r in point("last_1") if r["cross_ms"]] == ["26340"],
        "intro later example",
    )


def outcomes(stats, output, paired):
    attempts = [r for r in read(HISTORY / "release.json")["rows"] if not r["control"]]
    lookup = index(attempts, "receiver", "h", "mode")
    rows = []
    require(
        len(lookup) == 1708 and sum(r["h"] == 0 and r["verified"] is True for r in attempts) == 212, "recovery series"
    )
    counts = read(OUT / "transitions/pairs.json")["overall"]
    for h in (1, 3, 8):
        cases = [
            (lookup[*k, a, str(1000 * h), "own"], lookup[*k, a, str(1000 * h), "exchange"])
            for k in sorted(paired)
            for a in ARMS
        ]
        freq = Counter((x["verified"] is True, y["verified"] is True) for x, y in cases)
        both, own, other, neither = cells = [freq[p] for p in [(1, 1), (1, 0), (0, 1), (0, 0)]]
        item = counts[str(h * 1000)]["same_receiver"]
        require([item[k] for k in ("both", "first_only", "second_only", "neither")] == cells, "paired release")
        improved = [
            sum(q[i]["finish_ms"] is not None and q[i]["finish_ms"] < q[i]["base_ms"] for q in cases) for i in (0, 1)
        ]
        rows.append([str(h) + r"\,s", *cells, "$" + f"{100 * (own - other) / 244:.1f}" + "$", *improved])
    output["release"] = table(
        ["$h$", "Both", "Own only", "Borrowed only", "Neither", "$D(h)$", "Own", "Borrowed"], rows
    )

    edited = index(data("timing_control"), "receiver", "seconds")
    choices = index(data("pool_choices"), "receiver", "seconds")
    require(len(edited) == 488 and edited.keys() == choices.keys(), "editing cells")
    stats["editing"] = {"decisions": sumcol(choices.values(), "decisions")}
    rows = []
    for h, caption in [("0", "At $b$"), ("3", r"After 3\,s")]:
        ids = [(*k, a, h) for k in sorted(paired) for a in ARMS]
        g = [edited[k] for k in ids]
        counts = Counter((int(r["clock"]), int(r["partner"])) for r in g)
        require(all(choices[k]["outside_both"] == edited[k]["outside_both"] for k in ids), "editing join")
        rows.append(
            [
                caption,
                sumcol(g, "base"),
                sumcol(g, "clock"),
                sumcol(g, "partner"),
                counts[1, 0],
                counts[0, 1],
                sum(choices[k]["first_both"] == "0" for k in ids),
                sum(int(choices[k]["outside_both"]) > 0 for k in ids),
            ]
        )
        delta = [int(r["partner_gain_ms"]) - int(r["clock_gain_ms"]) for r in g]
        stats["editing"][h] = dict(
            total_gain_change_ms=sum(delta),
            ties=delta.count(0),
            without_summer5=sum(d for d, r in zip(delta, g, strict=True) if r["track"] != "summer-5"),
        )
    output["editing"] = table(
        ["Release", "Base", "Clock", "Partner", "Clock only", "Partner only", "First", "Ever"], rows
    )


def exact_p(totals):
    exceed = sum(
        abs(sum(k * x for k, x in zip(sign, totals, strict=True))) >= abs(sum(totals))
        for sign in product((-1, 1), repeat=len(totals))
    )
    return exceed / 2 ** len(totals)


def score(stats):
    dev = data("development_pairs", EX)
    require(len(index(dev)) == 400 and all(r["split"] == "True" for r in dev), "score development")
    delta = [int(r["relaxed_gain_ms"]) - int(r["standard_gain_ms"]) for r in dev]
    stats["continuous"] = {a: sum(bool(r[a + "_finish_ms"]) for r in dev) for a in ("standard", "relaxed")}
    stats["continuous"]["win_tie_loss"] = wins(delta)
    transfer = data("transfer_pairs", EX)
    require(len({(r["track"], r["rep"]) for r in transfer}) == len(transfer) == 55, "score pairs")
    totals = Counter()
    gains = {a: [] for a in ("standard", "relaxed")}
    gaps = []
    for row in transfer:
        for a in gains:
            gain = int(row[a + "_gain_ms"])
            require(int(row["start_ms"]) - int(row[a + "_ms"]) == gain >= 0, "retained gain")
            gains[a].append(gain)
        delta = int(row["difference_ms"])
        require(delta == gains["relaxed"][-1] - gains["standard"][-1], "paired gain")
        gaps.append(delta)
        totals[row["track"]] += delta
    require(len(totals) == 11 and set(Counter(r["track"] for r in transfer).values()) == {5}, "unequal tracks")
    stats["score"] = dict(
        mean_ms=mean(gaps),
        median_ms=median(gaps),
        net_ms=sum(gaps),
        wins=wins(gaps),
        improved={a: sum(x > 0 for x in g) for a, g in gains.items()},
        means={a: mean(g) for a, g in gains.items()},
        track_totals=dict(totals),
        sign_flip=exact_p(list(totals.values())),
        omit_one={t: exact_p([n for name, n in totals.items() if t != name]) for t in totals},
    )


def verifier(stats):
    checks = data("runtime_cases") + data("runtime_additions")
    require(all((int(r["offset"]) == 0) == (r["accepted"] == "1") for r in checks), "game verifier responses")
    tas = Counter(int(r["offset"]) for r in checks if r["group"] == "tas")
    require(tas == {-1: 37, 0: 37, 1: 37}, "historical recording checks")
    observed = [r for r in checks if r["group"] != "tas"]
    require(all(r["offset"] == "0" for r in observed), "expected time tests")
    stats["runtime"] = dict(successes=len(observed), distinct=len({r["check"] for r in observed}))


def verify(write=False):
    stats, output = {}, {}
    paired = opening(stats, output)
    cuts(stats, output, paired)
    outcomes(stats, output, paired)
    score(stats)
    verifier(stats)
    result = {TEX / (name + ".tex"): body for name, body in output.items()}
    stats["analysis_sha256"] = sha(Path(__file__))
    result[OUT / "transitions/article-checks.json"] = json_text(stats)
    emit(result, write)
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    print(json_text(verify(parser.parse_args().write)))
