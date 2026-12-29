"""Check the 8M factorial and first-pool timeout counts using only reduced files.

No acquisition code, game assets or recordings are needed. This can check what
was logged, but cannot verify physical states, candidate scores or the engine.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "results/research/acg-exchange"
RESULT = ROOT / "results/research/acg-followup"
GRID = RESULT / "pruning-factorial"
MANIFEST = "5734e2ad17cfc6ea16a6dd886495011a092db6835b81735f495f5b5b25d5a77e"
TRACKS = ("desert-1", "summer-5", "summer-7", "winter-3", "winter-5")
STRATA = (("desert-1", "once"), ("summer-7", "standard"), ("winter-3", "once"), ("winter-5", "standard"))
FIELDS = ("track", "seed", "worker", "receiver", "h", "mode", "policy", "cutoff")
TREATMENTS = (("original", "legacy"), ("short", "legacy"), ("original", "disabled"), ("short", "disabled"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def key(row, n=8):
    return tuple(row[f] for f in FIELDS[:n])


def timeout_counts():
    """Count pools still running strictly beyond each elapsed time on their original rollouts."""
    path = SOURCE / "stops.json"
    require(digest(path) == "f85a9ac4e4931d467efbd415ae0910558f15ffa3853386aed6af2491c8ad3a51", "stops changed")
    data = json.loads(path.read_text())["rows"]
    require(len(data) == len({key(r, 6) for r in data}) == 146, "duplicate or missing stop case")
    bins, early, eligible = Counter(), Counter(), []
    for row in data:
        handoff = row["b"] + 8000
        initial = row["initial"]
        require(row["h"] == 8000 and row["mode"] == "exchange", "wrong first-pool study")
        if row["terminal"] == "deadline":
            require(not row["stops"] and initial["late"] and initial["at"] < handoff, "wrong pre-handoff exit")
            require(initial["at"] == initial["cutoff"] + 1, "wrong early cutoff tick")
            early[row["track"], row["b"], initial["at"]] += 1
            continue
        require(row["terminal"] == "no_candidate" and initial["at"] == handoff and not initial["late"], "wrong release")
        stop, = row["stops"]
        require(stop["n"] == 129 and stop["late"] and stop["at"] == stop["cutoff"] + 1, "wrong pool stop")
        elapsed = stop["at"] - handoff
        bins[row["track"], row["b"], elapsed] += 1
        if elapsed > 1000:
            eligible.append(row)
    require(early == {("summer-5", 2000, 9624): 1, ("winter-3", 1000, 7796): 5}, "early exits differ")
    require(bins == {
        ("summer-5", 1000, 624): 40, ("summer-7", 1000, 1416): 11, ("winter-5", 1000, 1604): 10,
        ("desert-1", 2000, 2729): 4, ("winter-3", 1000, 2976): 41, ("desert-1", 1000, 3729): 34,
    }, "timeout histogram differs")
    surviving = [sum(n for (_, _, elapsed), n in bins.items() if elapsed > t) for t in (1000, 2000, 3000, 4000)]
    require(surviving == [100, 79, 34, 0] and len(eligible) == 100, "wrong pool survival counts")
    selected = []
    for track, receiver in STRATA:
        group = (r for r in eligible if (r["track"], r["receiver"]) == (track, receiver))
        selected.append(min(group, key=lambda r: (r["seed"], r["worker"])))
    return surviving, selected


def pulse_counts(stream, decisions):
    """Independently reconstruct cumulative draw counts. Pulse choices depend on the stream alone."""
    used = 0
    mask = (1 << 32) - 1

    def uniform():
        nonlocal used
        used += 1
        x = (stream + used * 0x6D2B79F5) & mask
        x = ((x ^ (x >> 15)) * (x | 1)) & mask
        x ^= (x + (x ^ (x >> 7)) * (x | 61)) & mask
        return (x ^ (x >> 14)) / (1 << 32)

    totals = [0]
    for _ in range(decisions):
        for _ in range(128):
            draw = uniform()
            extra = 0
            cumulative = mass = math.exp(-0.5)
            while draw > cumulative:
                extra += 1
                mass *= 0.5 / extra
                cumulative += mass
            for _ in range(extra + 1):
                choice = uniform()
                # Length, offset, period, and a duty or shift. Phase adds one sign draw.
                used += 4 + int(0.5 < choice <= 0.7)
        totals.append(used)
    return totals


def reservation(frame, limit, policy):
    remaining = limit - frame
    horizon = 4000 if policy == "original" else 1000
    return 129 * min(remaining, horizon) + min(remaining, 1000)


def check_path(row, cap, counts):
    """Prove each decision fit, and a budget stop really prevented the next one."""
    frame = row["prefix_ticks"]
    limit = row["base_ms"] + 300
    work = row["base_ms"] + frame
    require(row["cap"] == cap and frame == row["b"] + 8000 == 9000, "cap or handoff differs")
    require(row["draws"] == counts[frame // 1000] and row["path"], "missing first decision or wrong skip")
    for i, item in enumerate(row["path"]):
        last = i + 1 == len(row["path"])
        require(frame == item["a"] and frame < limit, "decision after stop")
        bound = reservation(frame, limit, row["policy"])
        require(work + bound <= cap and 0 < item["steps"] <= bound, "invalid decision reservation")
        require(item["draws"] == counts[frame // 1000 + 1], "pulse draw count differs")
        require(0 <= item["finite"] <= 129 and -1 <= item["index"] < 129, "invalid count or winner")
        require((item["index"] == -1) == (item["finite"] == 0), "empty-pool decision differs")
        require(item["expired_at_horizon"] == 0, "unreported horizon boundary occurrence")
        work += item["steps"]
        if item["index"] == -1:
            require(last and row["terminal"] == "no_candidate", "empty pool without stop")
        else:
            frame = min(limit, frame + 1000)
    require(work == row["ticks"] <= cap and frame == row["end_frame"], "work or terminal frame differs")
    if row["terminal"] == "budget":
        require(frame < limit and work + reservation(frame, limit, row["policy"]) > cap, "spurious censor")
    elif row["terminal"] == "limit":
        require(frame == limit, "spurious finish-time limit")
    else:
        require(row["terminal"] == "no_candidate" and row["path"][-1]["index"] == -1, "unknown terminal")
    require(row["finish_ms"] is row["input_sha256"] is row["verified"] is None, "unexpected finish metadata")
    require("recording" not in row, "private recording in reduced row")


def check_observed_grid(jobs):
    """Cross-check the reported paired patterns after acquisition."""
    for i in range(0, 16, 4):
        original, short, disabled, short_disabled = (job["row"] for job in jobs[i:i + 4])
        require([r["path"][0]["finite"] for r in (original, short, disabled, short_disabled)] == [0, 129, 129, 129],
                "first-decision summary differs")
        common = len(short["path"]) - 1
        require(common == (3, 1, 2, 1)[i // 4], "legacy short commitment count differs")
        require(short["path"][:-1] == short_disabled["path"][:common], "short-policy decision prefix differs")
        require(short["path"][-1]["finite"] == 0 and short_disabled["path"][common]["finite"] == 129,
                "short-policy empty pool contrast differs")
        require(short_disabled["terminal"] == "limit", "unexpected short no-cutoff outcome")
        for row in (disabled, short_disabled):
            for step in row["path"]:
                require(step["finite"] == 129 and step["steps"] == reservation(step["a"], row["base_ms"] + 300,
                                                                               row["policy"]),
                        "unexpected no-cutoff candidate count or work")
        if original["track"] in ("summer-7", "winter-3"):
            require(disabled["terminal"] == "budget" and disabled["end_frame"] == 24000, "wrong censor")
        else:
            require(disabled["terminal"] == "limit", "wrong uncensored stop")


def check_local(ledger):
    """Optional original-checkout checks. Never print private rows or paths."""
    raw = ROOT / "runs/research/acg-followup/pruning-factorial"
    manifest = raw / "manifest.json"
    require(digest(manifest) == MANIFEST, "wrong local manifest")
    commitment = json.loads(manifest.read_text())
    require(commitment["schedule"] == [job["job"] for job in ledger["jobs"]], "local schedule mismatch")
    require(commitment["cap"] == 8_000_000 and len(commitment["files"]) == 113, "wrong local plan")
    for filename, expected in commitment["files"].items():
        require(digest(Path(filename)) == expected, "changed local input")
    earlier = raw / "interrupted-ledger-before.json"
    paused = raw / "paused-ledger-dec27.json"
    require(digest(earlier) == ledger["interruption"]["earlier_ledger_sha256"], "changed pre-interruption snapshot")
    require(digest(paused) == "5c08760139e6ffe3ef734230b093811b4772dabadea8f3f50c7ee2e3ceae385c", "pause snapshot")
    snapshots = [json.loads(path.read_text())["jobs"] for path in (earlier, paused)]
    for entries, status in zip(snapshots, ("running", "technical_interruption")):
        require(entries[:9] == ledger["jobs"][:9], "earlier completed jobs changed")
        require(entries[9]["status"] == status and "row" not in entries[9], "unexpected partial outcome")
        require(all(j["status"] == "pending" for j in entries[10:]), "wrong pending jobs")
    for job in ledger["jobs"]:
        source = raw / ("-".join(map(str, job["job"])) + ".json")
        data = json.loads(source.read_text())
        require(data["manifest_sha256"] == MANIFEST and data["row"] == job["row"], "private row mismatch")
    tracks = json.loads((ROOT / "results/research/acg-audit/replay.json").read_text())["tracks"]
    for r in json.loads((SOURCE / "stops.json").read_text())["rows"]:
        crossings = tracks[r["track"]]["tas"][-1]["crossings"]
        for event in [r["initial"], *r["stops"]]:
            require(event["cutoff"] == crossings[event["cp"]] + 2000, "lookup of reference crossing differs")
            require(event["late"] == (event["at"] > event["cutoff"]), "checkpoint flag differs")


def verify(*, local=False):
    surviving, selected = timeout_counts()
    protocol = ROOT / "docs/research/acg-followup/pruning-factorial/protocol.md"
    require(digest(protocol) == "5a175dd07d2a8c33c512eb99d05b437f7b9959b60f5c28d3e2f2ebec64d1e511", "protocol changed")
    ledger = json.loads((GRID / "factorial.json").read_text())
    jobs = ledger["jobs"]
    schedule = [key(r, 6) + arm for r in selected for arm in TREATMENTS]
    require(ledger["protocol"] == "adaptive-pruning-cutoff-factorial", "wrong ledger")
    require(ledger["completed"] and ledger["manifest_sha256"] == MANIFEST, "incomplete grid or wrong manifest")
    require(schedule == [tuple(j["job"]) for j in jobs], "wrong grid or order")
    event = json.loads((GRID / "interruption.json").read_text())
    require(event == ledger["interruption"] and tuple(event["job"]) == schedule[9], "wrong interruption")
    require(event["status"] == "technical_interruption" and event["outcome_recorded"] is False, "invalid restart")
    require(digest(GRID / "interruption.json") == "c581233f6d412962578865af7cedf5463fed2bc1374aaae5d360feea6eff0061",
            "interruption event changed")

    pilot_path = RESULT / "pruning/pilot.json"
    pilot = json.loads(pilot_path.read_text())
    audit = json.loads((RESULT / "pruning/audit.json").read_text())
    require(digest(pilot_path) == "d058df0d10ad6b82ff0924a50a9a3a10b511a02c4a1ecc6926006c8c0119b07d", "pilot changed")
    require(digest(RESULT / "pruning/audit.json") == "bd607d300b831f53ced9a7ed15bcb0773efcb7e872955b3b7342211762b2eda0",
            "pilot audit changed")
    require(pilot["completed"] and audit["all_matched"] and audit["pilot_sha256"] == digest(pilot_path), "pilot audit")
    prior = {tuple(j["job"]): j["row"] for j in pilot["jobs"]}
    require(len(prior) == 8 and [tuple(j["job"]) for j in audit["jobs"]] == list(prior), "pilot grid differs")
    path = SOURCE / "deadline.json"
    require(digest(path) == "63de26651169842078356ff4277f86c0a26130caef3b4a79ac1d7aa2f56db905", "deadline changed")
    controls = json.loads(path.read_text())["rows"]
    history = {key(r, 6): r for r in controls}
    require(len(history) == len(controls) == 976, "duplicate or missing deadline control")
    totals = Counter()
    bounds = {}
    for i, cell in enumerate(schedule):
        job = jobs[i]
        row = job["row"]
        require(job["status"] == "completed" and key(row) == cell, "reported job differs")
        old = prior[cell[:7]]
        control = history[cell[:6]]
        for field in ("b", "base_ms", "stream", "prefix_ticks", "draws", "prefix_sha256", "lock_sha256"):
            require(row[field] == old[field] == control[field], f"{cell} differs in {field}")
        stream = 280000000 + TRACKS.index(cell[0]) * 100000 + cell[1] * 1000 + cell[2]
        require(row["stream"] == stream, "proposal stream differs")
        counts = pulse_counts(stream, (row["base_ms"] + 1299) // 1000)
        check_path(row, 8_000_000, counts)
        limit = row["base_ms"] + 300
        release = row["prefix_ticks"]
        maximum = row["base_ms"] + release + sum(
            reservation(a, limit, row["policy"]) for a in range(release, limit, 1000)
        )
        bounds.setdefault(row["track"], {})[row["policy"]] = maximum
        require(row["ticks"] <= maximum, "impossible total effort")
        if row["terminal"] == "budget":
            require(maximum > row["cap"], "budget stop despite sufficient worst-case capacity")
        require(job["verification"] is None and job["acquisition_verification_replay_ticks"] == 0
                and job["acquisition_verifier_calls"] == 0, "wrong verification cost")
        expected = {}
        if cell[-1] == "legacy":
            fields = set(old) - {"cpu_us", "wall_ms"}
            require(set(row) == set(old) | {"cutoff"} and all(row[f] == old[f] for f in fields), "pilot mismatch")
            expected = {"pilot_complete_non_timing_match": True}
            first = selected[i // 4]
            if row["policy"] == "original":
                require(first["ticks"] == row["ticks"] and first["draws"] == row["path"][0]["draws"],
                        "recorded initial miss differs")
            else:
                commits = sum(p["index"] >= 0 for p in row["path"])
                require(row["ticks"] - first["ticks"] == 1000 * commits, "unexpected extra rollout work")
        elif cell[-2] == "original":
            decisions = [{k: step[k] for k in ("a", "steps", "draws", "index")} for step in row["path"]]
            n = len(decisions)
            require(decisions == control["path"][:n], "historical decision prefix differs")
            censored = row["terminal"] == "budget"
            require(censored == (len(control["path"]) > n), "historical prefix length differs")
            if not censored:
                fields = ("terminal", "end_frame", "ticks", "finish_ms", "input_sha256", "verified")
                require(all(row[f] == control[f] for f in fields), "historical terminal fields differ")
            expected = {"historical_decision_prefix_match": True, "historical_decisions_matched": n,
                        "historical_complete_match": None if censored else True}
        require(job["comparison"] == expected, "reported comparator differs")
        totals[row["terminal"]] += 1
    check_observed_grid(jobs)
    if local:
        check_local(ledger)
    return {"pools_past_1_to_4_seconds": surviving, "terminals": dict(totals), "maximum_steps": bounds,
            "metered_ticks": sum(j["row"]["ticks"] for j in jobs)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", help="also check the original checkout and private records")
    print(json.dumps(verify(local=parser.parse_args().local), sort_keys=True))
