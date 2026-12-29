"""Verify the early/late substitution study from reduced records.

Run with --local for source and private-dispatch checks in the original
checkout. --progress checks completed private records without making a
scientific summary. No acquisition implementation or game engine is imported.
"""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from datetime import datetime
from itertools import product
import json
from pathlib import Path
from statistics import mean, median

if __package__:
    from . import acg_pruning_extended_audit as audit
else:
    import acg_pruning_extended_audit as audit

require, read, digest = audit.require, audit.read, audit.digest
OLD = audit.OLD
PLAN = audit.DOC / "placement/protocol.md"
PHASES = ("controls", "switches")
ORDERS = ("OO", "OB", "BO", "BB")
CAP = 24_000_000
MANIFESTS = {
    "controls": "e6cdf6cbe54d7f238973799e3ff705e7bf9ca599cc57cdd1f8b9dc410fb24d56",
    "switches": "f428c234595e515e73e0fb18fc2151aa288c5f05964a6055498e28a366ad7a54",
}
PARAMS = dict(max_workers=8, step_cap=CAP, original_sha256=audit.HISTORY["release.json"],
              plan_sha256="b8d6fd2ea4e5a48ea7c666cbc61f2e3efa081f090699f76f86c8ffe038b584c0")
CSV_HASHES = {
    "opening_measures.csv": "e6dc239f7a0754ab5082840db187f0df863759908129d9424ba3a79bc06ca970",
    "reference_locks.csv": "0344aa1b2accf46a00645e7909f6cdb87562cdaba6c3851805129188eebe4616",
}


def partner(receiver):
    return {"standard": "once", "once": "standard"}[receiver]


def source(receiver, letter):
    return receiver if letter == "O" else partner(receiver)


def archived_csv(name):
    path = OLD / name
    require(digest(path) == CSV_HASHES[name], "archived change or reference data differ")
    with path.open(newline="") as handle:
        for row in csv.DictReader(handle):
            yield (row["track"], int(row["seed"]), int(row["worker"])), row


def inputs():
    require(digest(PLAN) == PARAMS["plan_sha256"], "placement plan changed")
    require(digest(OLD / "release.json") == PARAMS["original_sha256"], "prior release ledger changed")
    old = {}
    for r in read(OLD / "release.json")["rows"]:
        if r["h"] != 8000:
            continue
        require(r["control"] is False and r["mode"] in ("own", "exchange"), "wrong historical condition")
        key = audit.base.key(r, 4) + ("OO" if r["mode"] == "own" else "BB",)
        require(key not in old, "duplicate historical receiver")
        audit.check_decisions(r, False)
        old[key] = r
    pairs = sorted({job[:3] for job in old})
    require(Counter(p[0] for p in pairs) == dict(zip(audit.base.TRACKS, (30, 38, 24, 23, 7))), "wrong panel")
    expected = {p + (r, a) for p, r, a in product(pairs, audit.ARMS, ("OO", "BB"))}
    require(set(old) == expected and len(old) == 488, "missing or unexpected historical row")
    changes, references = {}, {}
    for key, row in archived_csv("opening_measures.csv"):
        require(key not in changes, "duplicate historical change count")
        changes[key] = tuple(int(row[f"changed_{n}"]) for n in (1, 3, 8))
        require(int(row["b"]) == old[key + ("standard", "OO")]["b"], "historical cut differs")
    for key, row in archived_csv("reference_locks.csv"):
        if int(row["seconds"]) != 8:
            continue
        require(key not in references, "duplicate historical source comparison")
        references[key] = {arm: bool(int(row[f"{arm}_matches"])) for arm in audit.ARMS}
    require(set(changes) == set(references) == set(pairs), "historical source panel differs")
    for pair in pairs:
        for receiver in audit.ARMS:
            own, other = (old[pair + (receiver, a)] for a in ("OO", "BB"))
            require(own["prefix_sha256"] == other["prefix_sha256"], "historical receiver prefix differs")
            require(other["lock_sha256"] == old[pair + (partner(receiver), "OO")]["lock_sha256"],
                    "historical eight-second playback mismatch")
    first = [min(p for p in pairs if p[0] == track) for track in audit.base.TRACKS]
    # The longer starting laps go first in the switch schedule.
    by_duration = sorted(pairs, key=lambda p: (-audit.REFERENCE[p[0]][0], p))
    schedules = {
        "controls": [p + (r, a) for p, r, a in product(first, audit.ARMS, ("OO", "BB"))],
        "switches": [p + (r, a) for p, r, a in product(by_duration, audit.ARMS, ("BO", "OB"))],
    }
    return old, changes, references, schedules


def local_dispatch(schedules):
    files, phases, sealed = None, {}, []
    for phase, expected in schedules.items():
        folder = audit.RAW / "placement" / phase
        path = folder / "manifest.json"
        require(digest(path) == MANIFESTS[phase], "placement manifest digest differs")
        manifest = read(path)
        sealed.append(path.stat().st_mtime)
        require(manifest["study"] == "placement/" + phase and manifest["parameters"] == PARAMS, "private parameters")
        require([tuple(j) for j in manifest["schedule"]] == expected, "private schedule differs")
        if files is None:
            files = manifest["files"]
            require(len(files) == 222, "private input set differs")
            for source_path, expected_sha in files.items():
                require(digest(Path(source_path)) == expected_sha, "changed input to placement study")
        require(files == manifest["files"], "controls and switches used different inputs")
        dispatch = read(folder / "dispatch.json")
        require(dispatch["manifest_sha256"] == MANIFESTS[phase], "changed dispatch commitment")
        require([tuple(j["job"]) for j in dispatch["jobs"]] == expected, "dispatch schedule differs")
        phases[phase] = dispatch
    for job in phases["controls"]["jobs"]:
        if "started" in job:
            # Timestamps in the dispatch log are recorded to whole seconds.
            require(datetime.fromisoformat(job["started"]).timestamp() + 1 > max(sealed), "control before seal")
    for job in phases["switches"]["jobs"]:
        if "started" in job:
            require(phases["controls"]["completed"], "switch dispatched before completed controls")
            require(datetime.fromisoformat(job["started"]) >= datetime.fromisoformat(phases["controls"]["ended"]),
                    "wrong phase order")
    meta = read(audit.ROOT / "results/research/acg-audit/replay.json")["tracks"]
    for track, (t, crossings) in audit.REFERENCE.items():
        sources = meta[track]["tas"]
        require(sources[-1]["frames"] == t == max(z["frames"] for z in sources), "reference length differs")
        require(sources[-1]["crossings"] == crossings, "reference crossing times differ")
    return phases


def private_entry(phase, index, status):
    path = audit.RAW / "placement" / phase / f"job-{index:04d}.json"
    require(digest(path) == status["private_sha256"], "private placement output changed")
    stored = read(path)
    require(stored["job"] == status["job"] and stored["manifest_sha256"] == MANIFESTS[phase], "job mismatch")
    data = stored["data"]
    row = data["row"]
    require(("recording" in row) == (row["terminal"] == "finish"), "recording presence differs")
    row.pop("recording", None)
    return dict(job=stored["job"], status="completed", wall_ms=status["wall_ms"],
                row=row, verification=data["verification"])


def phase_entries(phase, schedule, dispatch, progress):
    name = "placement/" + phase
    path = audit.OUT / name / "results.json"
    if progress and not dispatch["completed"]:
        return [private_entry(phase, i, status) for i, status in enumerate(dispatch["jobs"])
                if status["status"] == "completed"]
    data = read(path)
    require(data["study"] == name and data["completed"] is True and data["parameters"] == PARAMS, "wrong result")
    require(data["manifest_sha256"] == MANIFESTS[phase], "wrong result manifest")
    rows = data["jobs"]
    require([tuple(r["job"]) for r in rows] == schedule, "incomplete or reordered study")
    require(all(entry["status"] == "completed" for entry in rows), "incomplete placement row")
    if dispatch is not None:
        require(dispatch["completed"] and dispatch["result_sha256"] == digest(path), "dispatch digest mismatch")
        for i, (status, row) in enumerate(zip(dispatch["jobs"], rows, strict=True)):
            require(status["status"] == "completed", "private job incomplete")
            record = private_entry(phase, i, status)
            require(all(row[k] == v for k, v in record.items()), f"{phase} reduced mismatch at record {i}")
    return rows


def changed_bounds(elapsed, changes, counts, order):
    """Exact counts for full blocks. For a truncated portion give sharp bounds
    on differences consistent with the archived 1, 3, 8s and new 4s totals.
    """
    one, three, eight = counts
    require(sum(changes) == eight, "two blocks disagree with the historical eight-second difference count")
    cuts = (0, 1000, 3000, 4000, 8000)
    cumulative = (0, one, three, changes[0], eight)
    borrowed = low = high = 0
    for i in range(4):
        width = cuts[i + 1] - cuts[i]
        difference = cumulative[i + 1] - cumulative[i]
        require(0 <= difference <= width, "impossible change count in a block")
        if order[cuts[i] // 4000] == "B":
            used = min(width, max(0, elapsed - cuts[i]))
            borrowed += used
            low += max(0, difference - (width - used))
            high += min(difference, used)
    return borrowed, low, high


def check_row(entry, history, changes, progress):
    job, row = tuple(entry["job"]), entry["row"]
    require(audit.base.key(row, 4) + (row["order"],) == job, "wrong receiver or condition")
    own = history[job[:4] + ("OO",)]
    require(all(row[k] == own[k] for k in ("stream", "base_ms", "b", "draws", "prefix_sha256")), "changed prefix")
    require(row["cap"] == CAP and row["h"] == 8000, "wrong cap or playback length")
    require(all(audit.sha_text(v) for v in (row["lock_sha256"], row["playback_end_state_sha256"],
                                            *row["block_sha256"])), "malformed digest")
    order, t, b = job[-1], row["base_ms"], row["b"]
    elapsed = row["prefix_ticks"] - b
    require(0 <= elapsed <= 8000 and type(elapsed) is int, "wrong actual playback duration")
    for field in ("block_sha256", "between_tape_changes", "block_matches_source"):
        require(len(row[field]) == 2, "missing half-window record")
    require(all(type(v) is bool for v in row["block_matches_source"]), "invalid source flag")
    require(all(type(v) is int for v in row["between_tape_changes"]), "invalid change count")
    borrowed, low, high = changed_bounds(elapsed, row["between_tape_changes"], changes[job[:3]], order)
    require(row["actual_borrowed_ticks"] == borrowed and low <= row["actual_changed_ticks"] <= high,
            "actual borrowing or key differences disagree with observed playback")
    require(row["finished_during_playback"] == (row["terminal"] == "finish" and not row["path"]),
            "incorrect fixed-window finish label")
    if row["finished_during_playback"]:
        audit.stream_for(row)
        require(row["finish_ms"] == row["end_frame"] == row["prefix_ticks"] and row["release"] is None,
                "incorrect timing of locked finish")
        require(row["ticks"] == t + b + elapsed, "wrong charge on locked finish")
    else:
        audit.check_decisions(row, False)
    limit, stop = t + 300, b + 8000
    maximum = t + stop + sum(audit.base.reservation(a, limit, "original") for a in range(stop, limit, 1000))
    loose = t + stop + ((limit - stop + 999) // 1000) * 517000
    require(row["ticks"] <= maximum <= loose <= CAP, "incorrect step bound")
    ref = audit.REFERENCE[job[0]][1]
    cp = row["playback_end_checkpoint"]
    require(0 <= cp <= len(ref), "invalid handoff checkpoint")
    if row["terminal"] == "deadline":
        require(cp < len(ref) and row["prefix_ticks"] == ref[cp] + 2001, "incorrect early expiry tick")
    if row["release"] is not None:
        require(cp == len(ref) or row["prefix_ticks"] <= ref[cp] + 2000, "late pending checkpoint at handoff")
        m = row["release"]
        require(0 <= m["heading"] <= 180 and m["distance"] >= 0 and abs(m["lag"]) <= 4000, "invalid release")
        cost = m["lag"] + 100 * m["distance"] + 20 * max(0, m["speed_deficit"]) + 5 * m["heading"]
        require(m["value"] == cost, "wrong handoff score")
    audit.verification(dict(entry, row=dict(row, cutoff="legacy")), progress)
    if entry["verification"]:
        actual = entry["verification"]["candidate_crossings"]
        require(cp == sum(tick <= row["prefix_ticks"] for tick in actual), "replay and handoff checkpoints differ")
    for label in ("OO", "BB"):
        prior = history[job[:4] + (label,)]
        if order == label or row["lock_sha256"] == prior["lock_sha256"]:
            fields = set(prior) - {"mode", "control", "cpu_us", "wall_ms"}
            require(all(row[k] == prior[k] for k in fields), "changed historical control or identical tape")
        for actual, previous in zip(row["path"], prior["path"]):
            require((actual["a"], actual["draws"]) == (previous["a"], previous["draws"]), "draw mismatch")


def check_tapes(rows, changes, references, history, complete):
    """Cross the two receiving directions and check relabelled playback."""
    blocks, count, windows, by_digest = {}, {}, {}, {}
    for key, row in rows.items():
        pair, receiver, order = key[:3], key[3], key[4]
        deltas = tuple(row["between_tape_changes"])
        require(count.setdefault(pair, deltas) == deltas, "reported differences vary within pair")
        halves, full = tuple(row["block_sha256"]), row["lock_sha256"]
        require(windows.setdefault(halves, full) == full and by_digest.setdefault(full, halves) == halves,
                "inconsistent full-window and half-window hashes")
        for i, letter in enumerate(order):
            owner = source(receiver, letter)
            value = (halves[i], row["block_matches_source"][i])
            require(blocks.setdefault((pair, owner, i), value) == value, "source block differs by receiver")
        for historical in ("OO", "BB"):
            same = all(a == b or c == 0 for a, b, c in zip(order, historical, deltas, strict=True))
            prior = history[key[:4] + (historical,)]
            require((full == prior["lock_sha256"]) == same, "identical block was not relabelled consistently")
        if row["actual_changed_ticks"] == 0:
            require(full == history[key[:4] + ("OO",)]["lock_sha256"], "unchanged exposure differs from own tape")
    anchors = {}
    for pair, deltas in count.items():
        for i, delta in enumerate(deltas):
            a, b = (blocks.get((pair, arm, i)) for arm in audit.ARMS)
            if a and b:
                require((a[0] == b[0]) == (delta == 0), "source block digests disagree with change count")
        for arm in audit.ARMS:
            parts = [blocks.get((pair, arm, i)) for i in range(2)]
            if all(parts):
                require(all(x[1] for x in parts) == references[pair][arm], "reference match differs from archive")
                if references[pair][arm]:
                    cut = history[pair + (arm, "OO")]["b"]
                    for i, (block, _) in enumerate(parts):
                        require(anchors.setdefault((pair[0], cut, i), block) == block, "reference mismatch")
    if complete:
        require(set(count) == set(changes) and len(blocks) == 4 * len(changes), "missing source half")
        require(len(anchors) == 14, "missing reference digest in a track and cut")
        for (pair, arm, i), (block, flag) in blocks.items():
            cut = history[pair + (arm, "OO")]["b"]
            require((block == anchors[pair[0], cut, i]) == flag, "block reference flag disagrees with anchor")
        for pair in count:
            for receiver in audit.ARMS:
                late = rows[pair + (receiver, "OB")]
                early = rows[pair + (partner(receiver), "BO")]
                require(late["lock_sha256"] == early["lock_sha256"], "mixed playback not balanced by direction")
                require(late["prefix_sha256"] != early["prefix_sha256"], "receiving prefixes are identical")
    return count


def completed(row):
    return int(row["terminal"] == "finish")


def stage(row):
    if row.get("finished_during_playback"):
        return "playback_finish"
    return audit.stage(row)


def contrast(keys, rows, same_tape=False):
    cells = Counter(both=0, OB_only=0, BO_only=0, neither=0)
    transitions = Counter()
    for key in keys:
        other = key[:3] + (partner(key[3]),) if same_tape else key
        late, early = rows[key + ("OB",)], rows[other + ("BO",)]
        if same_tape:
            require(late["lock_sha256"] == early["lock_sha256"], "matched mixed tapes differ")
        cells[("neither", "BO_only", "OB_only", "both")[2 * completed(late) + completed(early)]] += 1
        transitions[stage(late) + "_to_" + stage(early)] += 1
    n = sum(cells.values())
    gap = 100 * (cells["OB_only"] - cells["BO_only"]) / n if n else None
    return dict(n=n, paired=dict(cells), OB_minus_BO_pp=gap, OB_to_BO_stages=dict(transitions))


def describe(keys, rows):
    keys = list(keys)
    patterns, conditions = Counter(), {}
    for key in keys:
        pattern = "".join(str(completed(rows[key + (order,)])) for order in ORDERS)
        patterns[pattern] += 1
    for order in ORDERS:
        sample = [rows[k + (order,)] for k in keys]
        data = audit.summary(sample)
        data["detailed_stages"] = dict(Counter(stage(r) for r in sample))
        data["finish_rate"] = sum(map(completed, sample)) / len(sample) if sample else None
        if order in ("OB", "BO") and sample:
            borrowed = [r["actual_borrowed_ticks"] for r in sample]
            changed = [r["actual_changed_ticks"] for r in sample]
            data["borrowed"] = dict(ticks=sum(borrowed), full=sum(t == 4000 for t in borrowed),
                                    minimum=min(borrowed), median=median(borrowed))
            data["changed"] = dict(ticks=sum(changed), unchanged=changed.count(0), median=median(changed))
        conditions[order] = data
    return dict(**contrast(keys, rows), patterns_OO_OB_BO_BB=dict(patterns), conditions=conditions)


def summarize(old, switches, changes):
    rows = {**old, **switches}
    keys = sorted({key[:4] for key in rows})
    require(len(rows) == 976 and len(keys) == 244, "wrong combined panel size")
    groups = {}
    for name, test in (("both_differ", lambda c: min(c) > 0), ("any_identical_block", lambda c: min(c) == 0)):
        groups[name] = describe([k for k in keys if test(changes[k[:3]])], rows)
    overall = describe(keys, rows)
    fixed_tape = contrast(keys, rows, same_tape=True)
    require(fixed_tape["OB_minus_BO_pp"] == overall["OB_minus_BO_pp"], "paired marginals changed")
    by_track = {t: describe([k for k in keys if k[0] == t], rows) for t in audit.REFERENCE}
    omitted = {t: contrast([k for k in keys if k[0] != t], rows)["OB_minus_BO_pp"] for t in audit.REFERENCE}
    by_receiver = {arm: describe([k for k in keys if k[3] == arm], rows) for arm in audit.ARMS}
    deltas = {}
    for i, label in enumerate(("early", "late")):
        values = [c[i] for c in changes.values()]
        deltas[label] = dict(n=len(values), identical=values.count(0), minimum=min(values), median=median(values),
                             maximum=max(values), total=sum(values))
    return dict(overall=overall, by_track=by_track, by_receiver=by_receiver, sensitivity=groups,
                equal_track_pp=mean(j["OB_minus_BO_pp"] for j in by_track.values()), leave_out_pp=omitted,
                planned_key_changes=deltas, supplementary_fixed_window_pairs=fixed_tape)


def verify(*, local=False, progress=False):
    history, older_changes, references, schedules = inputs()
    dispatch = local_dispatch(schedules) if local or progress else {}
    phases, rows = {}, {}
    for phase in PHASES:
        entries = phase_entries(phase, schedules[phase], dispatch.get(phase), progress)
        phases[phase] = entries
        for entry in entries:
            check_row(entry, history, older_changes, progress and not dispatch[phase]["completed"])
            rows[tuple(entry["job"])] = entry["row"]
    changes = check_tapes(rows, older_changes, references, history, complete=not progress)
    if progress:
        return {name: {"checked_completed_records": len(phases[name]), "scheduled": len(schedules[name])}
                for name in PHASES}
    switches = {tuple(j["job"]): j["row"] for j in phases["switches"]}
    result = summarize(history, switches, changes)
    for name, items in phases.items():
        result[name] = dict(work=audit.summary([e["row"] for e in items]), verification=audit.accounting(items))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--progress", action="store_true", help="check completed private records without summarizing")
    parser.add_argument("--local", action="store_true", help="also check manifest hashes and private records")
    parser.add_argument("--details", action="store_true", help="include track, direction and sensitivity tables")
    args = parser.parse_args()
    report = verify(progress=args.progress, local=args.local)
    if not args.progress and not args.details:
        for section in ("by_track", "by_receiver", "sensitivity"):
            report.pop(section)
    print(json.dumps(report, indent=2, sort_keys=True))
