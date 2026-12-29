"""Compare seven historical release conditions against saved feasible laps using reduced data only."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "results/research"
OUT = SOURCE / "acg-followup/incumbent/summary.json"
REPORT = ROOT / "docs/research/acg-followup/incumbent/report.md"
PLAN = (
    "# Does another search beat a known successful lap?\n"
    "\n"
    "## Exploratory plan\n"
    "\n"
    "Recorded locally on 28 December 2026 before computing these comparisons. The historical "
    "completion results and the selection of 122 pairs were already known. This is a retrospective "
    "analysis of existing observations.\n"
    "\n"
    "* Keep both receiving directions in all 122 pairs. Count the seven original search conditions "
    "separately, excluding replay controls. For each condition compare each verified finish with the "
    "receiver’s saved lap, counting strictly faster finishes, ties, slower finishes and failures. "
    "Keep failures in every denominator. Credit only positive gains in milliseconds when the original"
    " lap can be kept. Separate ties reproducing the same recorded inputs from other ties.\n"
    "* The receiver’s saved lap agrees through the cut. After a fixed window it remains available "
    "only if the window matches the saved inputs. Distinguish a comparison made at the cut from a "
    "fallback at handoff. Also compare against the fastest of the starting lap and both saved laps if"
    " free to restart. Count each pair once when combining both receiving directions.\n"
    "* Show the best observed outcome among the same seven searches for each receiver, and across "
    "both receivers for each pair. These are retrospective limits for the observed searches. They do "
    "not describe a deployable selection rule. Keep any editing comparisons separate.\n"
    "* Reconcile receiver identities, recorded finishes, cut and playback hashes across reduced "
    "files. Report reference, playback and search work, including failures. Keep the cost of "
    "obtaining the original pairs separate where the reduced records support it. Describe omitted "
    "work and avoid claims of equal-cost performance.\n"
)
DIGESTS = {
    "acg-extension/development.json": "13e862f7c9b5b8a5f2f1b0fbd8b00f40f5c18748fcb90c22f6f8ee356f9361ce",
    "acg-dec24/swap-desert-1.json": "53adf5785c98e7401e22cc27403a451addcdd2fdf8820f549cb4140e507824f2",
    "acg-dec24/swap-summer-5.json": "d970b1e7c99155d8b2188a1517083db2e4f38882932a4abf006eceb2d661fa25",
    "acg-dec24/swap-summer-7.json": "10675bdbf7cfea581d200bba9ed4912396822e7b0efafcaa3aa544a557566e0c",
    "acg-dec24/swap-winter-3.json": "987759b14134c19a5128c1735459924583ff21c8816d65b7b94f1bb85956b330",
    "acg-dec24/swap-winter-5.json": "4dc4e079208d8e8d34e585f11f84f629d6ce32a534f918d0f9f463224ee53311",
    "acg-exchange/late-desert-1.json": "292d210cbba8143ec520b77c5c89c332e860e4b3cfb0eeebdd6dc8dd5f3a904d",
    "acg-exchange/late-summer-5.json": "e9be40cf09117438d9fe4be27eb476ecad83881eaf7faea6c982666164b24064",
    "acg-exchange/late-summer-7.json": "00bbe8b9df98ac2b9d2b89818c4f685ca9b0f9040da2cedbfb4aed796dc41474",
    "acg-exchange/late-winter-3.json": "f65b1bc61713c857f19d73d1be11a533657f2e2897a1f15428028820c97b8f03",
    "acg-exchange/late-winter-5.json": "ea38807544d42a5b1f99616609c79271ff11174051d60ef2be0dfc1dfa04cd8b",
    "acg-exchange/release.json": "55e96c7432a82038f25a91cdc8bd1e2b5c036d66b8ce6802cb6979e758f3946e",
    "acg-exchange/immediate.json": "be557b6ba2c7f2de129ec499a92f846a94448c1801864733693f4ed51863fe91",
    "acg-exchange/editable.json": "91f979b1b272ec9cae2b6ac7c941cc5e389161f4f72c45570f982671687a63bc",
    "acg-exchange/clock.json": "efd3d3ecb29a58feb2782fc868a595fe7b8307ebaf7f08b442f7672be5d85ec9",
}
TRACKS = ("desert-1", "summer-5", "summer-7", "winter-3", "winter-5")
ARMS = ("standard", "once")
CELLS = {
    "immediate": (0, "immediate"),
    "own_1": (1000, "own"),
    "borrowed_1": (1000, "exchange"),
    "own_3": (3000, "own"),
    "borrowed_3": (3000, "exchange"),
    "own_8": (8000, "own"),
    "borrowed_8": (8000, "exchange"),
}
EDITED = ("immediate", "borrowed_3")
EMPTY = hashlib.sha256(b"").hexdigest()


def require(test, message):
    if not test:
        raise ValueError(message)


def read(name):
    raw = (SOURCE / name).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == DIGESTS[name], f"Changed ledger {name}")
    return json.loads(raw)


def index(rows, fields):
    result = {tuple(r[k] for k in fields): r for r in rows}
    require(len(result) == len(rows), f"Duplicate keys for {fields}")
    return result


def check_finish(row):
    success = row["finish_ms"] is not None
    require(success == (row["verified"] is True) == (row["input_sha256"] is not None), "Unverified finish")
    if success:
        require(len(bytes.fromhex(row["input_sha256"])) == 32, "Invalid input digest")
        require(0 < row["finish_ms"] <= row["base_ms"] + 300, "Invalid finish time")
    return success


def matches_source(row, stop):
    return row["first_changed"] == -1 or row["first_changed"] >= stop


def originals():
    """Link split-pool decisions, executed cut hashes, saved finishes and replayed controls."""
    development = "acg-extension/development.json"
    rows = [r for r in read(development)["rows"] if r["scheme"] in ARMS]
    arms = index(rows, ("track", "seed", "worker", "scheme"))
    require(set(arms) == set(product(TRACKS, range(7, 12), range(8), ARMS)), "Generation grid")
    cases, sources = {}, {}
    for track in TRACKS:
        archive = f"acg-dec24/swap-{track}.json"
        swap = read(archive)
        replay = read(f"acg-exchange/late-{track}.json")
        require(swap["name"] == replay["name"] == track and swap["T"] == replay["T"], "Track or T differs")
        require(
            replay["archive"] == DIGESTS[archive] and replay["developmentHash"] == DIGESTS[development],
            "Late-replay inputs",
        )
        swaps = index(swap["cases"], ("seed", "worker"))
        late = index(replay["results"], ("seed", "worker"))
        require(set(swaps) == set(product(range(7, 12), range(8))), "Original swap schedule")
        for job, s in swaps.items():
            pair = track, *job
            b, base = s["b"], swap["T"]
            require(
                b in (1000, 2000) and s["base"]["self"] == base and len(set(s["prefix"])) == 2, "Cut or source replay"
            )
            a, z = (arms[*pair, arm] for arm in ARMS)
            require(a["prefix_sha256"] == z["prefix_sha256"], "Pre-split candidate pool digests differ")
            for arm in ARMS:
                r = arms[*pair, arm]
                require(r["base_ms"] == base and r["first_split"] + 1000 == b, "Generation labels")
                require(check_finish(r) == (s[arm] is not None), "Generation vs swap status")
                if s[arm] is not None:
                    require(s[arm]["self"] == r["finish_ms"] and r["finish_ms"] > b + 8000, "Saved time")
            require((job in late) == all(s[arm] is not None for arm in ARMS), "Double-finish selection")
            if job not in late:
                continue
            saved = late[job]
            stage = saved["stages"][0]
            require(stage["cut"] == saved["b"] == b and len(stage["trials"]) == 4, "Replay cut")
            replayed = index(stage["trials"], ("receiver", "donor"))
            for i, arm in enumerate(ARMS):
                key = *pair, arm
                r = arms[key]
                own = replayed[arm, arm]
                require(own["finish"] == r["finish_ms"] and own["digest"] == r["input_sha256"], "Own replay")
                require(own["change"] is None and s[arm]["cross"] is None, "Whole replay evidence")
                require(replayed[ARMS[1 - i], arm]["finish"] is None, "Whole cross replay")
                prefix = s["prefix"][i]
                require(matches_source(r, b) == (arm == "standard"), "Unexpected source prefix")
                locks = {int(h) * 1000: value for h, value in saved["locks"][i].items()}
                require(set(locks) == {1000, 3000, 8000}, "Missing playback hashes")
                locks[0] = EMPTY
                for h, lock in locks.items():
                    if matches_source(r, b + h):
                        require(
                            sources.setdefault((track, b, h), (prefix, lock)) == (prefix, lock),
                            "Inconsistent observed source controls",
                        )
                cases[key] = dict(own=r, other=arms[*pair, ARMS[1 - i]], prefix=prefix, locks=locks, b=b)
    require(Counter(k[0] for k in cases) == dict(zip(TRACKS, (60, 76, 48, 46, 14), strict=True)), "Selected panel")
    return rows, cases, sources


def check_path(r):
    stop = r["b"] + r["h"]
    end, limit, path = r["end_frame"], r["base_ms"] + 300, r["path"]
    require(r["b"] <= r["prefix_ticks"] <= stop < limit, "Playback interval")
    require((r["terminal"] == "deadline") == (not path) == (r["release"] is None), "Handoff status")
    require((r["terminal"] == "finish") == check_finish(r), "Terminal status")
    ticks = r["base_ms"] + r["prefix_ticks"]
    if not path:
        require(end == r["prefix_ticks"], "Playback exit")
    else:
        require(r["prefix_ticks"] == stop and path[-1]["a"] <= end <= path[-1]["a"] + 1000, "Final decision")
        expected = "no_candidate" if path[-1]["index"] == -1 else "finish" if r["finish_ms"] else "limit"
        require(
            r["terminal"] == expected
            and end == (path[-1]["a"] if expected == "no_candidate" else r["finish_ms"] or limit),
            "Wrong finish, limit or empty pool",
        )
    for i, d in enumerate(path):
        a = stop + i * 1000
        commit = min(1000, end - a)
        require(d["a"] == a < limit and -1 <= d["index"] <= 128 and (d["index"] < 0) == (a == end), "Pool")
        require(129 <= d["steps"] - commit <= 129 * min(4000, limit - a), "Candidate step count")
        ticks += d["steps"]
    require(ticks == r["ticks"], "Total steps")


def searches(cases, sources):
    """Audit all seven conditions, the ten excluded replays and two supplementary editing policies."""
    by_cell = {name: {} for name in CELLS}
    edits = {policy: {name: {} for name in EDITED} for policy in ("partner", "clock")}
    controls, draws, templates = {}, {}, {}
    for name in ("release", "immediate", "editable", "clock"):
        ledger = read("acg-exchange/" + name + ".json")
        for file, digest in DIGESTS.items():
            if file.startswith(("acg-extension/", "acg-dec24/")) or (
                name == "clock" and file.split("/")[-1] in ("release.json", "immediate.json", "editable.json")
            ):
                require(ledger["hashes"]["results/research/" + file] == digest, "Acquisition digest")
        require(ledger["verified"] == sum(r["verified"] is True for r in ledger["rows"]), "Verification count")
        for r in ledger["rows"]:
            key = tuple(r[k] for k in ("track", "seed", "worker", "receiver"))
            track, seed, worker, arm = key
            c = cases[key]
            b, h = c["b"], r["h"]
            other = (*key[:3], ARMS[1 - ARMS.index(arm)])
            cell = next(k for k, v in CELLS.items() if v == (h, r["mode"]))
            donor = cases[other] if r["mode"] == "exchange" else c
            require(
                r["b"] == b and r["base_ms"] == c["own"]["base_ms"] and r["prefix_sha256"] == c["prefix"],
                "Wrong starting case",
            )
            require(r["lock_sha256"] == donor["locks"][h], "Wrong scheduled playback")
            check_path(r)
            if r["control"]:
                o = c["own"]
                require(name == "release" and key not in controls and cell == "immediate", "Replay control")
                require(
                    r["stream"] == o["stream"]
                    and r["finish_ms"] == o["finish_ms"]
                    and r["input_sha256"] == o["input_sha256"],
                    "Control replay differs",
                )
                controls[key] = r
                continue
            require(r["stream"] == 280000000 + 100000 * TRACKS.index(track) + 1000 * seed + worker, "Search stream")
            for tick, n in [(b + h, r["draws"]), *((d["a"] + 1000, d["draws"]) for d in r["path"])]:
                require(draws.setdefault((*key[:3], tick), n) == n, "Common decision draw count")
            target = by_cell
            if name != "release":
                require(name == "clock" or cell == ("immediate" if name == "immediate" else "borrowed_3"), "Edit cell")
                target = edits["clock" if name == "clock" else "partner"]
                base = by_cell[cell][key]
                require(r["donor_sha256"] == c["other"]["input_sha256"], "Edit donor identity")
                require(
                    all(r[k] == base[k] for k in ("release", "draws", "prefix_ticks", "lock_sha256")), "Edit handoff"
                )
                if name == "clock":
                    require(
                        templates.setdefault(track, r["template_sha256"]) == r["template_sha256"], "Source identity"
                    )
            require(key not in target[cell], "Duplicate condition")
            target[cell][key] = r
    for table in (by_cell, *edits.values()):
        require(all(set(rows) == set(cases) for rows in table.values()), "Incomplete grid")
    require(
        set(controls) == {(*min(k[:3] for k in cases if k[0] == t), a) for t in TRACKS for a in ARMS},
        "Unexpected control subset",
    )
    for key, c in cases.items():
        o = c["own"]
        if matches_source(o, o["base_ms"]):
            require(templates[key[0]] == o["input_sha256"] and o["finish_ms"] == o["base_ms"], "Source digest")
        c["start_locks"] = {h: sources[key[0], c["b"], h] for h in c["locks"]}
        for seconds in (1, 3, 8):
            a, z = (by_cell[f"{mode}_{seconds}"][key] for mode in ("own", "borrowed"))
            if a["lock_sha256"] == z["lock_sha256"]:
                require(all(a[k] == z[k] for k in ("path", "finish_ms", "input_sha256", "ticks")), "Same lock diverged")
    return by_cell, edits, list(controls.values())


def best(times):
    return min((t for t in times if t is not None), default=None)


def gain(reference, finish):
    return max(0, reference - finish) if finish is not None else 0


def compare(outputs, references):
    """Classify the attempted output even when an older lap would be kept instead."""
    require(outputs.keys() == references.keys(), "Outcome and baseline grids differ")
    gains = [gain(references[k], t) for k, t in outputs.items()]
    return dict(
        n=len(outputs),
        faster=sum(v > 0 for v in gains),
        ties=sum(t == references[k] for k, t in outputs.items()),
        slower=sum(t is not None and t > references[k] for k, t in outputs.items()),
        failed=sum(t is None for t in outputs.values()),
        retained_ms=sum(gains),
        mean_retained_ms=round(sum(gains) / len(outputs), 6) if outputs else None,
        max_retained_ms=max(gains, default=None),
    )


def work(rows):
    """Separate rollouts from actual commitments. The 129 proposals are slots, not unique inputs."""
    setup = sum(r["base_ms"] for r in rows)
    playback = sum(r["prefix_ticks"] for r in rows)
    commits = sum(r["end_frame"] - r["prefix_ticks"] for r in rows)
    search = sum(d["steps"] for r in rows for d in r["path"])
    total = setup + playback + search
    require(total == sum(r["ticks"] for r in rows), "Work components")
    return dict(
        attempts=len(rows),
        candidate_slots=129 * sum(len(r["path"]) for r in rows),
        reference=setup,
        playback=playback,
        rollouts=search - commits,
        commitments=commits,
        search=search,
        total=total,
        verification_replays_outside_total=2 * sum(r["finish_ms"] or 0 for r in rows),
    )


def compatible(r, c):
    """Among the pair's three prior full tapes, which still agree after the exact playback?"""
    if not r["path"]:
        return None
    h, lock = r["h"], r["lock_sha256"]
    values = []
    if c["locks"][h] == lock:
        values.append(c["own"]["finish_ms"])
    if c["start_locks"][h] == (c["prefix"], lock):
        values.append(r["base_ms"])
    return best(values)


def collapse(outputs):
    pairs = defaultdict(list)
    for key, time in outputs.items():
        pairs[key[:3]].append(time)
    require(all(len(v) == 2 for v in pairs.values()), "Missing receiver")
    return {p: best(v) for p, v in pairs.items()}


def compare_cells(cells, baselines):
    """One result per receiver or pair, charging every search in the requested subset."""
    first = cells[0]
    output = {k: best(cell[k]["finish_ms"] for cell in cells) for k in first}
    pair = collapse(output)
    return dict(
        own=compare(output, baselines["own"]),
        at_cut=compare(output, baselines["at_cut"]),
        free_receiver=compare(output, baselines["free"]),
        free_pair=compare(pair, collapse(baselines["free"])),
        layout=compare(output, baselines["layout"]),
        work=work([r for c in cells for r in c.values()]),
    )


def condition(cell, cases, baselines):
    data = compare_cells([cell], baselines)
    data["own"]["ties_identical_input"] = sum(
        r["input_sha256"] == cases[k]["own"]["input_sha256"] for k, r in cell.items()
    )
    for k, r in cell.items():
        if r["input_sha256"] == cases[k]["own"]["input_sha256"]:
            require(r["finish_ms"] == baselines["own"][k], "Same input with different finish")
    available = {k: t for k, r in cell.items() if (t := compatible(r, cases[k])) is not None}
    data["at_handoff"] = compare({k: cell[k]["finish_ms"] for k in available}, available)
    data["matches_own_window"] = sum(r["lock_sha256"] == cases[k]["locks"][r["h"]] for k, r in cell.items())
    data["pre_handoff_exits"] = sum(not r["path"] for r in cell.values())
    data["no_compatible_lap_at_handoff"] = len(cell) - data["pre_handoff_exits"] - len(available)
    return data


def paired(left, right, reference):
    """Overlap of positive gains and incremental value of adding a second set of search outcomes."""
    require(left.keys() == right.keys() == reference.keys(), "Different paired denominators")
    gains = [(gain(reference[k], left[k]), gain(reference[k], right[k])) for k in left]
    return dict(
        both=sum(x > 0 and y > 0 for x, y in gains),
        left_only=sum(x > 0 and y == 0 for x, y in gains),
        right_only=sum(y > 0 and x == 0 for x, y in gains),
        neither=sum(x == y == 0 for x, y in gains),
        left_larger=sum(x > y for x, y in gains),
        right_larger=sum(y > x for x, y in gains),
        extra_ms_adding_right=sum(max(0, y - x) for x, y in gains),
    )


def calculate():
    original, cases, sources = originals()
    table, edits, controls = searches(cases, sources)
    own = {k: c["own"]["finish_ms"] for k, c in cases.items()}
    at_cut = {
        k: min(own[k], c["own"]["base_ms"]) if matches_source(c["own"], c["b"]) else own[k] for k, c in cases.items()
    }
    free = {k: min(own[k], c["other"]["finish_ms"], c["own"]["base_ms"]) for k, c in cases.items()}
    layout = {t: min(free[k] for k in cases if k[0] == t) for t in TRACKS}
    baselines = dict(own=own, at_cut=at_cut, free=free, layout={k: layout[k[0]] for k in cases})
    pairs = collapse(free)
    all_rows = [r for cell in table.values() for r in cell.values()]
    development = {}
    for label, rows in (("all_200_pairs", original), ("selected_122_pairs", [c["own"] for c in cases.values()])):
        total = sum(r["ticks"] for r in rows)
        ref = sum(r["base_ms"] for r in rows)
        development[label] = dict(
            attempts=len(rows),
            reference=ref,
            search=total - ref,
            total=total,
            verification_replays_outside_total=2 * sum(r["finish_ms"] or 0 for r in rows),
        )
    summary = dict(
        exploratory=True,
        input_sha256=DIGESTS,
        analysis_plan_sha256=hashlib.sha256(PLAN.encode()).hexdigest(),
        pairs=len(pairs),
        receivers=len(cases),
        distinct_track_prefixes=len({(k[0], c["prefix"]) for k, c in cases.items()}),
        saved_vs_start=compare(own, {k: c["own"]["base_ms"] for k, c in cases.items()}),
        pair_prior_beats_start=sum(t < cases[*p, "standard"]["own"]["base_ms"] for p, t in pairs.items()),
        generation_work=development,
        excluded_control_work=work(controls),
        conditions={name: condition(cell, cases, baselines) for name, cell in table.items()},
    )
    subset = dict(
        without_borrowing=[c for name, c in table.items() if not name.startswith("borrowed")],
        borrowing=[c for name, c in table.items() if name.startswith("borrowed")],
        all_seven=list(table.values()),
    )
    summary["envelopes"] = {name: compare_cells(cells, baselines) for name, cells in subset.items()}

    def pair_best(cells):
        return collapse({k: best(cell[k]["finish_ms"] for cell in cells) for k in cases})

    all_best = pair_best(subset["all_seven"])
    left, right = pair_best(subset["without_borrowing"]), pair_best(subset["borrowing"])
    summary["free_pairs_nonborrowed_vs_borrowed"] = paired(left, right, pairs)
    summary["free_pairs_own_vs_borrowed"] = {
        h: paired(pair_best([table[f"own_{h}"]]), pair_best([table[f"borrowed_{h}"]]), pairs) for h in ("1", "3", "8")
    }
    tracks = {}
    for track in TRACKS:
        previous = {k: t for k, t in pairs.items() if k[0] == track}
        current = {k: all_best[k] for k in previous}
        attempts = [r for r in all_rows if r["track"] == track]
        wins = [r for r in attempts if gain(layout[track], r["finish_ms"])]
        candidates = [r["finish_ms"] for r in attempts]
        tracks[track] = dict(
            pair=compare(current, previous),
            layout_prior_ms=layout[track],
            layout_best_new_ms=best(candidates),
            layout_gain_ms=gain(layout[track], best(candidates)),
            attempts=len(attempts),
            faster_attempts=len(wins),
            fastest_improvements=[
                dict(receiver=r["receiver"], mode=r["mode"], h=r["h"])
                for r in wins
                if r["finish_ms"] == best(candidates)
            ],
            winning_conditions=dict(
                Counter(next(n for n, cell in CELLS.items() if cell == (r["h"], r["mode"])) for r in wins)
            ),
        )
    summary["tracks"] = tracks
    supplement = {}
    for name in EDITED:
        clock, partner = edits["clock"][name], edits["partner"][name]
        supplement[name] = dict(
            clock=condition(clock, cases, baselines),
            partner=condition(partner, cases, baselines),
            clock_vs_partner=paired(
                {k: r["finish_ms"] for k, r in clock.items()}, {k: r["finish_ms"] for k, r in partner.items()}, free
            ),
        )
    summary["editing_supplement"] = supplement
    require(summary["envelopes"]["all_seven"]["work"]["attempts"] == 1708, "Search denominator")
    return summary


def render(data):
    conditions = data["conditions"]
    results, availability, tracks, portfolios, editing = [], [], [], [], []
    for name, c in conditions.items():
        label = name.replace("_", " ").capitalize() + (" s" if name != "immediate" else "")
        own, hand = c["own"], c["at_handoff"]
        rx, pair = c["free_receiver"], c["free_pair"]
        results.append(
            f"| {label} | {own['faster']} | {own['ties']} ({own['ties_identical_input']}) |"
            f" {own['slower']} | {own['failed']} | {own['retained_ms']:,} |"
            f" {own['mean_retained_ms']:.2f} | {c['work']['search'] / 1e9:.3f} |"
        )
        compatible_result = f"{hand['faster']}/{hand['n']}" if hand["n"] else "No match"
        availability.append(
            f"| {label} | {c['at_cut']['faster']} | {compatible_result} |"
            f" {rx['faster']} | {rx['retained_ms']} | {pair['faster']} | {pair['retained_ms']} |"
        )
    for name, t in data["tracks"].items():
        tracks.append(
            f"| {name.replace('-', ' ').title()} | {t['pair']['faster']}/{t['pair']['n']} |"
            f" {t['layout_prior_ms']:,} | {t['layout_best_new_ms']:,} |"
            f" {t['faster_attempts']}/{t['attempts']} | {t['layout_gain_ms']} |"
        )
    for name, group in data["envelopes"].items():
        label = {"without_borrowing": "Immediate and own", "borrowing": "Borrowed", "all_seven": "All seven"}[name]
        portfolios.append(
            f"| {label} | {group['work']['attempts']:,} | {group['own']['faster']} |"
            f" {group['at_cut']['faster']} | {group['free_receiver']['faster']} |"
            f" {group['free_pair']['faster']} | {group['free_pair']['retained_ms']} |"
            f" {group['work']['total'] / 1e9:.3f} |"
        )
    for label, detail in data["editing_supplement"].items():
        names = "Immediate" if label == "immediate" else "Borrowed 3 s"
        for policy in ("clock", "partner"):
            c = detail[policy]
            editing.append(
                f"| {names} | {policy.title()} | {c['own']['faster']} | {c['free_receiver']['faster']} |"
                f" {c['free_receiver']['retained_ms']} | {c['work']['search'] / 1e9:.3f} |"
            )
    saved = data["saved_vs_start"]
    group = data["envelopes"]["all_seven"]
    pair = group["free_pair"]
    step = group["work"]
    overlap = data["free_pairs_nonborrowed_vs_borrowed"]
    generation = data["generation_work"]
    nl = chr(10)
    return (
        PLAN
        + f"""
## What did a single pass improve?

After eight seconds of own playback, {data["receivers"] - conditions["own_8"]["own"]["failed"]} searches
finished. Only {conditions["own_8"]["own"]["faster"]} beat the receiver's saved lap and
{conditions["own_8"]["free_receiver"]["faster"]} beat the fastest of the three earlier laps available
if restarting. With eight borrowed seconds the corresponding counts were
{data["receivers"] - conditions["borrowed_8"]["own"]["failed"]}, {conditions["borrowed_8"]["own"]["faster"]}
and {conditions["borrowed_8"]["free_receiver"]["faster"]}.

The receiver already had a verified finish with the correct opening controls up to cut b. Each row includes
all {data["receivers"]} receiving cases. A faster new finish earns the difference in milliseconds. A tie, slower
finish or failure earns zero because a researcher could keep the saved lap before choosing a new branch.
Figures in parentheses count ties with identical recorded inputs. Search work includes failed attempts.

| Condition | Faster | Ties (same input) | Slower | Failed | Total ms | Mean ms | Search steps (billions) |
|---|---:|---:|---:|---:|---:|---:|---:|
{nl.join(results)}

The saved receiver lap beat the starting time T in {saved["faster"]} cases, tied it in {saved["ties"]} and was
slower in {saved["slower"]}. Beating that lap can have little value if the starting lap is still available.

## Which earlier laps can the researcher keep?

At the cut, compare against the fastest prior lap with the same executed prefix among the starting lap and
the pair's two verified laps. All 122 Standard prefixes matched the starting lap. None of the Once prefixes
did. The partner's opening always differed. At handoff require a match through the entire playback window
as well. The handoff column gives wins out of cases with a matching earlier lap at a reached handoff.
The other columns include all cases, including exits before handoff.

If a restart is allowed, the benchmark is the fastest of T, Standard and Once. The receiver columns count
one new search per receiver. The pair columns keep the better new result across both receivers and count
each pair's gain once. Both use the same three prior laps for that pair.

| Condition | Cut / 244 | Handoff / available | Restart / 244 | Receiver ms | Restart / 122 | Pair ms |
|---|---:|---:|---:|---:|---:|---:|
{nl.join(availability)}

After eight own seconds, some receivers lost the option to keep a faster starting lap. This weaker
benchmark explains the higher count of improvements at handoff than at the cut.
After one borrowed second, {conditions["borrowed_1"]["matches_own_window"]} cases still match the receiver's
own lap and one more matches only the starting lap. After three or eight borrowed seconds, no earlier lap
from the pair or starting lap matches the entire applied prefix at a reached handoff. The eight-second
condition also includes {conditions["borrowed_8"]["pre_handoff_exits"]} exits before handoff. Keeping an old
lap in these comparisons requires preserving an earlier branch or restarting.

## What if all recorded outcomes were available?

Each receiver contributes four searches without borrowing and three with borrowing. Each pair contributes
twice as many. These retrospective maxima use observed outcomes to choose among the searches. A single
new pass cannot assume access to this choice.

| Searches | Attempts | Beat own / 244 | Cut / 244 | Restart / 244 | Restart / 122 | Pair ms | Total steps (billions) |
|---|---:|---:|---:|---:|---:|---:|---:|
{nl.join(portfolios)}

Both sets beat the pair benchmark in {overlap["both"]} pairs. Only the immediate or own set did so in
{overlap["left_only"]}, only the borrowed set in {overlap["right_only"]}, and neither in {overlap["neither"]}.
Adding every borrowed outcome increased the retained total by {overlap["extra_ms_adding_right"]} ms across
122 pairs. With all searches available the mean gain was {pair["mean_retained_ms"]:.3f} ms per pair, including
zeros. The search sets cost different amounts. This comparison cannot establish an equal-cost advantage.

### Sensitivity to keeping earlier laps across a whole layout

As an additional exploratory check, pool T and the saved laps from all selected pairs on each layout.
Compare this single prior minimum with all original release attempts on that layout. The first numeric
column still uses the pair-specific benchmark for contrast. All times are milliseconds.

| Layout | Pair wins | Prior minimum | Best new time | Attempts beating prior minimum | Layout gain |
|---|---:|---:|---:|---:|---:|
{nl.join(tracks)}

Only Summer 5 improved its prior minimum. Its fastest new lap followed three borrowed seconds.
This inventory covers the selected panel only. It supplies no evidence of a game record.
The {data["receivers"]} receiving cases contain {data["distinct_track_prefixes"]} distinct layout and prefix
combinations, and reuse both the starting laps and streams within pairs. Treat all counts as descriptive.

## Separate editing controls

For 64 of 128 edited proposals, Clock uses starting-lap controls at the current tick and Partner uses the
other solution at that tick. Both retain the aligned proposal and 64 ordinary edits. Each row uses all
244 matched receivers. None of these searches enters the seven-condition comparisons above.

| Playback | Edit template | Beat own | Beat restart benchmark | Total restart ms saved | Search steps (billions) |
|---|---|---:|---:|---:|---:|
{nl.join(editing)}

At each duration the receivers beating the restart benchmark under Clock and Partner were disjoint.
The small numbers and repeated cases limit any comparison between editing strategies.

## Cost and checks

The seven conditions used {step["total"]:,} simulation steps including {step["reference"]:,} to construct
starting-lap references and {step["playback"]:,} to replay fixed controls from tick zero. The search part
consisted of {step["rollouts"]:,} candidate rollout steps and {step["commitments"]:,} commitment steps.
There were {step["candidate_slots"]:,} candidate slots, including repetitions. The acquisition check and
fresh verification imply another {step["verification_replays_outside_total"]:,} explicit replay steps,
counting two full replays of each successful output. Opaque game verifier work, loading, hashing and
nonphysics costs are excluded. A lower step count can reflect earlier failure.

The original 400 Standard and Once generation passes for 200 candidate pairs cost
{generation["all_200_pairs"]["total"]:,} metered steps, including reference construction and unsuccessful
attempts. The 244 generation passes retained after selection account for
{generation["selected_122_pairs"]["total"]:,} of these. This shared prior work is counted separately.
Other development arms, qualification replays, ten excluded historical controls and editing comparisons
are outside the seven-condition totals.

Run `python3 tools/acg_incumbent_audit.py` to check both outputs or add `--write` to regenerate them.
The [summary](../../../../results/research/acg-followup/incumbent/summary.json) gives all input hashes and
work components. The [checker](../../../../tools/acg_incumbent_audit.py) matches generation, swap and replay
records by layout, seed, worker and direction. It verifies saved times, input digests, original cut hashes,
scheduled window hashes and draw counts. To identify a starting-lap window it uses a saved lap whose first
control difference comes after the window or never occurs, then compares the window digests. The checker
uses reduced evidence only. It cannot independently replay the physics or authenticate the raw controls.
"""
    )


def verify(write=False):
    """Recompute and verify both artifacts, returning the full numerical summary."""
    result = calculate()
    outputs = {OUT: json.dumps(result, indent=2, allow_nan=False) + "\n", REPORT: render(result)}
    for path, content in outputs.items():
        encoded = content.encode("utf-8")
        if write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(encoded)
        require(path.is_file() and path.read_bytes() == encoded, f"Missing or stale {path.name}")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="regenerate the report and summary")
    mode.add_argument("--check", action="store_true", help="check both outputs (default)")
    summary = verify(parser.parse_args().write)
    print("Checked", summary["pairs"], "pairs and", summary["envelopes"]["all_seven"]["work"]["attempts"], "searches.")
