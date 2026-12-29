"""Recompute the prospective sharing results, retention comparisons and exact coin expectation."""

import argparse
from collections import Counter
from fractions import Fraction
from statistics import median

import acg_ending_report as endings
import acg_fast_audit as check
import acg_sharing as s
from acg_report_io import DOC, OUT, ROOT, TEX, csv_text, emit, json_text, label, md_table, read, require, sha, tex_table
from acg_sharing_weights import joint_feasibility, weighted

FOLDER = OUT / "fast"
TRACKS = tuple(sorted(check.REFERENCES))
ORIGINAL = ("desert-1", "summer-5", "summer-7", "winter-3", "winter-5")
SETS = {"Five": ORIGINAL, "Nine": tuple(t for t in TRACKS if t not in ORIGINAL), "All": TRACKS}
HEADERS = {
    "fast-selection": ("Track", "T", "Gap", "A", "B", "Both", "Kept", "Near", "A cuts", "B cuts", "Own", "Cross"),
    "fast-tracks": ("Track", "N", "OO", "OB", "BO", "BB", "Free", "Both", "First", "Last", "Fast", "Probe"),
    "fast-results": ("Set", "Pairs", "Free", "Both", "First", "Last", "Last wins", "Tie", "First wins", "Low", "High"),
    "fast-cost": ("Rule", "Fin", "Better", "Equal", "Slower", "Fail", "Gain", "Search", "Test", "Check", "Total"),
    "fast-weights": ("Set", "Unit", "Last vs First", "Coin vs First", "Probe vs Fast", "Probe vs Own"),
}


def index(data):
    jobs = data["jobs"]
    entries = {tuple(v["job"]): v for v in jobs}
    require(
        data["completed"] and len(jobs) == len(entries) and all(v["status"] == "completed" for v in jobs),
        "incomplete job coverage",
    )
    return entries


def selection(p, q, arms):
    t = q["base_ms"]
    time_a, time_b = (arms[*p, a]["row"]["finish_ms"] for a in s.RECEIVERS)
    geometry = q["geometry"]
    ok = q["eligible"]
    require(ok == bool(geometry) and ok == (len(q["full"]) == 4), "ambiguous eligibility")
    same, swapped = [], []
    for e in q["full"]:
        row = e["row"]
        (same if row["receiver"] == row["donor"] else swapped).append(int(row["finish_ms"] is not None))
    phases = check.REFERENCES[p[0]]
    require(t == phases[0], "wrong starting reference")
    return dict(
        track=p[0],
        replicate=p[1],
        starting=t,
        prior_start=phases[1],
        cut=q["b"],
        a_ms=time_a,
        b_ms=time_b,
        both=int(bool(time_a and time_b)),
        eligible=int(ok),
        reasons=" ".join(q["exclusion_reasons"]),
        distance_m=geometry["distance_m"] if ok else None,
        heading_deg=geometry["heading_deg"] if ok else None,
        nearby=int(geometry["distance_m"] <= 2 and geometry["heading_deg"] <= 30) if ok else None,
        prefix_a=geometry["cut"]["standard"]["prefix_sha256"] if ok else None,
        prefix_b=geometry["cut"]["once"]["prefix_sha256"] if ok else None,
        own_whole=sum(same) if ok else None,
        cross_whole=sum(swapped) if ok else None,
    )


def characterize(items):
    accepted = [v for v in items if v["eligible"]]
    return dict(
        attempts=len(items),
        a=sum(v["a_ms"] is not None for v in items),
        b=sum(v["b_ms"] is not None for v in items),
        both=sum(v["both"] for v in items),
        eligible=len(accepted),
        nearby=sum(v["nearby"] for v in accepted),
        prefixes_a=len({(v["track"], v["cut"], v["prefix_a"]) for v in accepted}),
        prefixes_b=len({(v["track"], v["cut"], v["prefix_b"]) for v in accepted}),
        own=sum(v["own_whole"] for v in accepted),
        cross=sum(v["cross_whole"] for v in accepted),
        distance_cm=100 * median(v["distance_m"] for v in accepted) if accepted else None,
        heading_deg=median(v["heading_deg"] for v in accepted) if accepted else None,
        reasons=dict(Counter(reason for x in items for reason in x["reasons"].split())),
        cuts=dict(Counter(str(v["cut"]) for v in accepted)),
    )


def matrix(p, sample, records):
    """Use absolute suppliers. In particular OB for opening B is BA, and BO for B is AB."""
    change = tuple(records[*p, "standard", "OO"]["row"]["between_tape_changes"])
    outcome = []
    for i, a in enumerate(s.RECEIVERS):
        attempts = []
        for order in s.ORDERS:
            row = records[*p, a, order]["row"]
            require(tuple(row["between_tape_changes"]) == change and row["b"] == sample["cut"], "mismatched pair")
            attempts.append(s.Trial(row["finish_ms"], row["ticks"]))
        outcome.append(tuple(attempts[::-1] if i else attempts))
    original = tuple(tuple(r[j].finish is not None for j in (0, 3)) for r in outcome)
    return s.Pair(
        sample["starting"], (sample["a_ms"], sample["b_ms"]), change, tuple(outcome), {(8000, "source"): original}
    )


def score(pair, metadata, decision, tests):
    metrics = s.analyse(pair)
    # Supply the actual comparison tuples, including stops, for the tie check.
    ranks = []
    for x in tests:
        hand = x["handoff"]
        if hand["finished_during_playback"]:
            ranks.append((0, hand["frame"]))
        elif hand["early"]:
            ranks.append((2, 0))
        else:
            ranks.append((1, x["choice"]["scores"]["source"]["value"]))
    info = dict(
        starting=pair.base,
        saved_A=pair.saved[0],
        saved_B=pair.saved[1],
        cut=metadata["cut"],
        borrow_A=ranks[0],
        borrow_B=ranks[1],
        **decision,
    )
    values = endings.decide(pair, metrics, info)
    require(bool(values["score_tie"]) == decision["tie"], "score tie")
    require(
        values["probe"] == (decision["fast"] if decision["tie"] else "AB"[int(ranks[0] < ranks[1])]),
        "borrower assignment reversed",
    )
    # Replace the retrospective logical allowance by the actual two measured probes,
    # charging each of the three traces and only playback to the observed endpoint.
    values["probe_last"]["probes"] = sum(x["ticks"] for x in tests)
    values["playback"] = sum(x["handoff"]["frame"] for x in tests)
    require(
        values["probe_last"]["probes"] == sum(x["reference_ticks"] for x in tests) + values["playback"],
        "unaccounted probe work",
    )
    for key, j, k in (("late", 1, 2), ("early", 2, 1), ("exchange", 3, 0)):
        values[key] = sum(t.finish is not None for t in (pair.matrix[0][j], pair.matrix[1][k]))
    return metrics, values


def differences(rows, openings):
    """Outcomes per two openings in each pair. Regions with zero pairs have no rate."""
    deltas = {
        p: (
            r["last"] - r["first"],
            r["probe_last"]["finishes"] - r["fast_last"]["finishes"],
            r["probe_last"]["finishes"] - r["own"]["finishes"],
        )
        for p, r in rows.items()
    }
    result = {}
    for key, weights in (
        ("pair", {p: p for p in rows}),
        ("track", {p: p[0] for p in rows}),
        ("prefix", {p: openings[p] for p in rows}),
    ):
        result[key] = dict(
            zip(("last_first", "probe_fast", "probe_own"), map(str, weighted(deltas, weights)), strict=True)
        )
    return result


def details(measures, rows, prefixes):
    require(rows.keys() == measures.keys(), "different pairs")
    if not rows:
        return {}
    d = endings.summarize(rows, prefixes)
    f = {k: sum(r[k] for r in measures.values()) for k in s.POSITIONS}
    d.update(
        ceilings=f,
        joint=joint_feasibility(measures),
        loss_types=s.distributions(measures.values()),
        last_wins=sum(v["last"] > v["first"] for v in rows.values()),
        first_wins=sum(v["last"] < v["first"] for v in rows.values()),
        equal=sum(v["last"] == v["first"] for v in rows.values()),
        playback=sum(v["playback"] for v in rows.values()),
        signed_pp=differences(rows, prefixes),
        **{k: sum(v[k] for v in rows.values()) for k in ("late", "early", "exchange")},
    )
    require(d["last_wins"] - d["first_wins"] == f["last"] - f["first"], "difference in maxima")
    require(2 * Fraction(d["coin"]) == d["own"]["finishes"] + d["late"], "late borrowing identity")
    require(
        all(d["signed_pp"][k]["probe_fast"] == d["probe_minus_pp"][k]["fast"] for k in d["signed_pp"]),
        "different probe contrast",
    )
    d["totals"] = dict(
        n=d["n"],
        pairs=len(rows),
        own=d["own"]["finishes"],
        late=d["late"],
        early=d["early"],
        exchange=d["exchange"],
        free=f["none"],
        both=f["both"],
        first=f["first"],
        last=f["last"],
        low=d["low"],
        high=d["high"],
        fast=d["fast_last"]["finishes"],
        probe=d["probe_last"]["finishes"],
        a_last=d["a_last"]["finishes"],
        b_last=d["b_last"]["finishes"],
    )
    return d


def cost(d):
    return d["steps"] + d["probes"] + d["replay"]


def cross_check(summary, independent):
    d = summary["All"]["performance"]
    require(d["totals"] == independent["totals"], "different primary counts")
    for track in TRACKS:
        a = summary[track]["performance"]
        b = independent["by_track"][track]
        require(a.get("totals", dict(n=0, pairs=0)) == b, "disagreement on " + track)
    for key in ("last_first", "probe_fast"):
        for unit in ("pair", "track", "prefix"):
            effect = Fraction(d["signed_pp"][unit][key])
            field = {"pair": "pairs_pp", "track": "tracks_pp", "prefix": "prefixes_pp"}[unit]
            require(abs(float(effect) - independent["comparisons"][key][field]) < 1e-10, "weights")
    coef = independent["coin"]["coefficients"]
    dist = d["coin_detail"]
    require(str(independent["coin"]["denominator"]) == dist["paths"], "coin denominator")
    require({str(i): str(n) for i, n in enumerate(coef) if n} == dist["mass"], "coin distribution")
    for key, raw in (("own", "own"), ("fast_last", "fast"), ("probe_last", "probe")):
        require(cost(d[key]) == independent["work"][raw + "_charged"], "different policy charges")
    for field, general in (("none", "two"), ("first", "first"), ("last", "last"), ("both", "both")):
        k = ("free" if field == "none" else field) + "_two"
        require(d["joint"][general] == independent["context"].get(k, 0), "joint success")


def calculate(generated, qualified, tested, attempted, decisions):
    """Calculation from reduced records only. All generation attempts stay in the selection ledger."""
    a, q, tests, runs = map(index, (generated, qualified, tested, attempted))
    selection_rows = {key: selection(key, v["qualification"], a) for key, v in q.items()}
    selected = [p for p, v in selection_rows.items() if v["eligible"]]
    donors = {tuple(c["pair"]): c for c in decisions["choices"]}
    require(selected and selected == list(donors), "wrong order or selection in the frozen decisions")
    require(len(q) == 112 and len(a) == 224 and len(runs) == 8 * len(selected) == 4 * len(tests), "incomplete panel")
    prefix, measures, evaluated, cases = {}, {}, {}, []
    event_counts = Counter()
    identical = Counter()
    for p in selected:
        meta = selection_rows[p]
        prefix[p] = (p[0], meta["cut"], meta["prefix_a"])
        pair = matrix(p, meta, runs)
        obs = [tests[*p, r]["row"] for r in s.RECEIVERS]
        for i, r in enumerate(s.RECEIVERS):
            expected = runs[*p, r, "OB"]["row"]
            for k in ("handoff", "choice", "stream", "b", "receiver"):
                require(obs[i][k] == expected[k], "different handoff or starting score")
            event_counts.update([expected["terminal"]])
        m, scorecard = score(pair, meta, donors[p], obs)
        measures[p], evaluated[p] = m, scorecard
        identical["first"] += int(pair.changes[0] == 0)
        identical["last"] += int(pair.changes[1] == 0)
        row = dict(
            track=p[0],
            replicate=p[1],
            cut=meta["cut"],
            generation=q[p]["qualification"]["stream"],
            recovery=obs[0]["stream"],
            a_ms=pair.saved[0],
            b_ms=pair.saved[1],
            first_differences=pair.changes[0],
            last_differences=pair.changes[1],
            **{
                receiver + "_" + code + "_ms": trial.finish
                for receiver, trials in zip("AB", pair.matrix, strict=True)
                for code, trial in zip(s.BLOCKS, trials, strict=True)
            },
            free=m["none"],
            both=m["both"],
            **{k: v for k, v in scorecard.items() if k not in endings.RULES},
            **{rule + "_" + k: v for rule in endings.RULES for k, v in scorecard[rule].items()},
            **endings.comparisons(scorecard),
        )
        cases.append(row)
    summary = {}
    for tag, tracks in [(t, (t,)) for t in TRACKS] + list(SETS.items()):
        rows = {p: evaluated[p] for p in selected if p[0] in tracks}
        summary[tag] = dict(
            selection=characterize([v for p, v in selection_rows.items() if p[0] in tracks]),
            performance=details({p: measures[p] for p in rows}, rows, prefix),
        )
    summary["identical_blocks"] = dict(identical)
    summary["late_terminal"] = dict(event_counts)
    return summary, list(selection_rows.values()), cases


def format_rate(x):
    # Keep signs in prose. A TeX minus is formatted in make_tables.
    return f"{float(Fraction(x)):+.2f}"


def make_tables(summary):
    rows = {k: [] for k in HEADERS}
    for t in (*TRACKS, *SETS):
        short = label(t) if t in TRACKS else t
        flow, d = summary[t]["selection"], summary[t]["performance"]
        times = check.REFERENCES.get(t)
        start = (times[0], times[1] - times[0]) if times else ("--", "--")
        rows["fast-selection"].append(
            (
                short,
                *start,
                *(
                    flow[k]
                    for k in ("a", "b", "both", "eligible", "nearby", "prefixes_a", "prefixes_b", "own", "cross")
                ),
            )
        )
        if not d:
            rows["fast-tracks"].append((short, 0, *(("--",) * 10)))
            continue
        counts = d["totals"]
        rows["fast-tracks"].append(
            (
                short,
                *(
                    counts[k]
                    for k in ("n", "own", "late", "early", "exchange", "free", "both", "first", "last", "fast", "probe")
                ),
            )
        )
        if t in SETS:
            rows["fast-results"].append(
                (
                    t,
                    d["totals"]["pairs"],
                    *(d["joint"][k] for k in ("two", "both", "first", "last")),
                    d["last_wins"],
                    d["equal"],
                    d["first_wins"],
                    d["low"],
                    d["high"],
                )
            )
            for unit in ("pair", "track", "prefix"):
                w = d["signed_pp"][unit]
                eff = (w["last_first"], d["coin_detail"]["minus_first_pp"][unit], w["probe_fast"], w["probe_own"])
                rows["fast-weights"].append((t, unit.capitalize(), *map(format_rate, eff)))
    all_data = summary["All"]["performance"]
    for key, rule in zip(endings.RULES, endings.TITLES, strict=True):
        d = all_data[key]
        rows["fast-cost"].append(
            (
                rule,
                *(d[k] for k in ("finishes", "better", "tied", "slower", "failed", "gain_ms")),
                *(f"{n / 1e6:.2f}" for n in (d["steps"], d["probes"], d["replay"], cost(d))),
            )
        )
    return rows


def accounting(data):
    record = {}
    for name, doc in data.items():
        jobs = doc["jobs"]
        if name == "qualification":
            attempts = [v for e in jobs for v in e["qualification"]["full"]]
            ticks = sum(e["qualification"]["ticks"] for e in jobs)
        else:
            attempts = [] if name == "probes" else jobs
            ticks = sum(e["row"]["ticks"] for e in jobs)
        successes = [v for v in attempts if v["row"]["finish_ms"] is not None]
        replay = sum(v["row"]["finish_ms"] + v["verification"]["verification_replay_ticks"] for v in successes)
        strict = sum(bool(v["verification"]["strict_violations"]) for v in successes)
        limit = doc["parameters"]["total_reserve"]
        require(ticks + replay <= limit, "stage work exceeded reserve")
        record[name] = dict(
            jobs=len(jobs),
            attempts=len(attempts),
            finishes=len(successes),
            strict=strict,
            ticks=ticks,
            replay=replay,
            charged=ticks + replay,
            reserve=limit,
            opaque_calls=2 * len(successes),
        )
    return record


def common_tracks(summary, previous):
    """Equal layout weights on the same represented tracks, with separate cohorts."""
    result = {}

    def average(records):
        def row(r):
            return (
                r["last"] - r["first"],
                Fraction(r["coin"]) - r["first"],
                r["probe_last"]["finishes"] - r["fast_last"]["finishes"],
                r["probe_last"]["finishes"] - r["own"]["finishes"],
            )

        vals = [tuple(100 * Fraction(x, r["n"]) for x in row(r)) for r in records]
        effects = [str(sum(col) / len(vals)) for col in zip(*vals, strict=True)]
        return dict(pairs=sum(r["n"] for r in records) // 2, effects=effects)

    for group in ("Five", "Nine"):
        earlier = previous[group]["source"]["tracks"]
        require(set(earlier) == set(SETS[group]), "earlier coverage")
        selected = [track for track in SETS[group] if summary[track]["performance"]]
        if not selected:
            result[group] = dict(tracks=[])
            continue
        old = average([earlier[t] for t in selected])
        new = average([summary[t]["performance"] for t in selected])
        pool = summary[group]["performance"]
        w = pool["signed_pp"]["track"]
        require(
            new["effects"]
            == [w["last_first"], pool["coin_detail"]["minus_first_pp"]["track"], w["probe_fast"], w["probe_own"]],
            "track-weight calculation differs",
        )
        result[group] = dict(tracks=selected, earlier=old, faster=new)
    return result


def coverage_table(summary):
    rows = []
    for group, data in summary.items():
        for sample in ("earlier", "faster"):
            n = len(data["tracks"])
            if n:
                v = data[sample]
                rows.append([group, sample, n, v["pairs"], *map(format_rate, v["effects"])])
            else:
                rows.append([group, sample, 0, 0, "--", "--", "--", "--"])
    return md_table(("Set", "Version", "Tracks", "Pairs", *HEADERS["fast-weights"][2:]), rows, 2)


def markdown(summary, work, rows, coverage=None):
    flow, d = summary["All"]["selection"], summary["All"]["performance"]
    c, v = d["totals"], d["comparisons"]
    tables = {k: md_table(HEADERS[k], t, 2 if k == "fast-weights" else 1) for k, t in rows.items()}
    steps = ["jobs", "attempts", "finishes", "strict", "ticks", "replay", "charged", "reserve"]
    work_table = md_table(("Phase", *steps), [(name, *(item[k] for k in steps)) for name, item in work.items()])
    coin = d["coin_detail"]
    matched = ""
    if coverage is not None:
        matched = (
            "## Same layouts in both versions\n\n"
            "This [supplementary comparison](coverage-note.md) followed generation, before probes and play. "
            "Give equal weight to every track represented in both samples. The pairs and starting laps differ. "
            "These are differences in percentage points within each version.\n\n" + coverage_table(coverage) + "\n"
        )
    return f"""# Sharing decisions on fresh searches from the fastest archived laps

The [local protocol](protocol.md) fixed the outcomes to count, all 112 pair attempts and the estimation rules
before these generation runs. Both earlier starting-guide comparisons were already known. Each layout was in one
earlier panel. We used its fastest available recording this time. The reference, streams, prefixes, paired
solutions, deadlines and selection can all change together.

## Who qualified

A and B count finishes among eight starts per strategy per layout. Both requires two finishes. Kept also
requires eligibility, including the different prefixes, enough remaining controls and timely checkpoints. Near
uses the original 2 m and 30 degree criterion at the cut. A cuts and B cuts count distinct openings by track,
tick and inputs. T is this starting time and Gap is the earlier starting time minus T, both in ms. Own and Cross
play whole continuations through T + 2 s.

{tables["fast-selection"]}

We kept {flow["eligible"]} of {flow["attempts"]} attempts. Median separation among them was
{flow["distance_cm"]:.2f} cm and median heading difference was {flow["heading_deg"]:.3f} degrees. The first
blocks were identical in {summary["identical_blocks"]["first"]} pairs and the last in
{summary["identical_blocks"]["last"]}. All exclusions and their possibly overlapping reasons are in the
selection file.

## Primary comparison

Use the starting guide. N counts receiving cases. O keeps the corresponding block own and B borrows it in each
of the two positions. Free allows separate choices, Both requires a shared complete window, and First or Last
holds only that block common. Those columns maximise finishes within each pair with hindsight. Fast and Probe
start with each first block own, then impose one common ending without seeing search outcomes. Five and Nine
indicate the original panels of tracks, now under the new experimental conditions. Empty tracks remain visible
and contribute no rate.

{tables["fast-tracks"]}

In the next table **Free, Both, First and Last count pairs with two successful assignments**. Last wins
and First wins count the direction of any change in the maxima. Low and High count individual
finishes in the worst and best case when both first blocks must stay own and a single ending is shared.

{tables["fast-results"]}

With equal weight per pair the difference Last minus First was
{format_rate(d["signed_pp"]["pair"]["last_first"])} percentage points. There were
{d["loss_types"]["whole_only"]} pairs where the two single-block constraints could each preserve all successes
but a common window could not. These are exact counts within the tested menu and streams.

## Pre-search decisions

We recorded both handoffs and fixed the {c["pairs"]} choices before the first search in the four-assignment
grid. The score rule uses each borrower’s starting-lap score with exact ties going to Fast. The protocol defines
the order for stops. The records show {v["score_ties"]} tied probe comparisons. Probe chose a different ending
from Fast in {v["different"]} pairs, gained on {v["win"]}, tied on {v["tie"]} and lost on {v["loss"]}.
Against Own, Probe gained on {v["add"]} and lost on {v["drop"]} individual openings. For Fast those counts were
{v["fast_add"]} and {v["fast_drop"]}.

Always taking A's ending gave {c["a_last"]} finishes and always taking B's gave {c["b_last"]}. Independent fair
choices per pair give {float(Fraction(d["coin"])):g} expected finishes against {c["first"]} for First. They
exceed First on {100 * float(Fraction(coin["fraction_above_first"])):.4f}% of the equally likely decision vectors
and reach or exceed Probe on {100 * float(Fraction(coin["fraction_reaching_probe"])):.3f}%. These percentages
describe the spread of a random rule over fixed outcomes, with every track and pair kept as observed. They
cannot quantify sampling uncertainty about games.

{tables["fast-weights"]}

Each column gives the first named result minus the second in percentage points. Average within each unit, then
weight units equally. Prefix uses the track, cut and Standard opening digest.

## Cost and retention

{tables["fast-cost"]}

Fin counts successful attempts. Better, Equal, Slower and Fail partition all assigned cases by comparison with
the saved time on that opening. Gain is the total positive improvement in ms if the faster of the attempt and
the saved recording is retained. Each work column is in millions of steps, rounded separately. Search includes
reference traces, playback and replanning on both selected assignments. Test charges the two pre-search replays
including all three traces per probe. Playback alone cost {d["playback"]:,} steps. Check adds the explicit T +
3F steps per successful attempt at F. Work differs across rules. No cost of acquiring the saved solutions,
testing the alternatives or unmetered game verification is counted in these policy charges.

## Collection and verification

{work_table}

Jobs counts scheduled jobs. Each eligible qualification runs four whole continuations. Probes make measurements
with no new solution attempted. Strict counts successful recordings with a checkpoint crossing after its strict
bound. Ticks covers each phase's direct work, replay covers additional explicit checks of its finishes, charged
is the sum and reserve the conservative schedule bound. Each finish also has two unmetered verifier calls.
Separate rechecks in GJS and offline Chrome have their own ledger.

{matched}
The reduced records supply times, counts, identifiers and digests. They allow a second implementation to verify
the joins, arithmetic and costs. Replication of the game runs also requires the game, recordings and runtime.
"""


def generate():
    independent = check.verify()
    phases = {k: read(FOLDER / k / "results.json") for k in ("generation", "qualification", "probes", "play")}
    decision = read(FOLDER / "decisions.json")
    require(sha(ROOT / "tools/acg_fast_trials.py") == decision["program_sha256"], "wrong decision code")
    summary, samples, cases = calculate(*phases.values(), decision)
    cross_check(summary, independent)
    work = accounting(phases)
    require(summary["All"]["performance"]["probe_last"]["probes"] == work["probes"]["ticks"], "selection cost")
    note = sha(DOC / "fast/coverage-note.md")
    require(note == "ab41990472d1f910b031dbd409e9484611c7adc1422111b523496001725fd2ed", "coverage comparison changed")
    coverage = common_tracks(summary, read(OUT / "layouts/ending-summary.json"))
    data = dict(
        coverage_note_sha256=note,
        common_tracks=coverage,
        plan_sha256=decision["plan_sha256"],
        decisions_sha256=sha(FOLDER / "decisions.json"),
        panels=summary,
        work=work,
        verification=independent["stats"],
    )
    tables = make_tables(summary)
    d = summary["All"]["performance"]
    extra = endings.main_row("Fresh", d["ceilings"], d)
    files = {
        FOLDER / "summary.json": json_text(data),
        FOLDER / "selection.csv": csv_text(samples),
        FOLDER / "pairs.csv": csv_text(cases),
        DOC / "fast/report.md": markdown(summary, work, tables, coverage),
        TEX / "fast-main.tex": endings.main_table([extra]),
    }
    for k, head in HEADERS.items():
        body = tables[k]
        left = 2 if k == "fast-weights" else 1
        if k == "fast-weights":
            body = [(*r[:left], *(f"${x}$" for x in r[left:])) for r in body]
        files[TEX / (k + ".tex")] = tex_table("l" * left + "r" * (len(head) - left), head, body, small=True)
    return data, files


def verify(write=False):
    data, files = generate()
    emit(files, write)
    return data


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    result = verify(cli.parse_args().write)
    for name in SETS:
        a = result["panels"][name]
        print(name, a["selection"]["eligible"], a["performance"].get("totals", {}))
