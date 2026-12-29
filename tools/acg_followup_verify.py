"""Check reduced follow-up evidence without game assets or private recordings."""

from __future__ import annotations

import hashlib
import json
import math
import statistics
from collections import Counter
from pathlib import Path

import acg_deadline_labels as deadline_labels
import acg_proximity_audit as proximity

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "results/research/acg-exchange"
RESULT = ROOT / "results/research/acg-followup"
KEY = ("track", "seed", "worker", "donor", "seconds")


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def initial_pilots():
    original = [proximity.read_csv(SOURCE / name) for name in proximity.FILES]
    joined = proximity.join(*original)
    proximity_summary = json.loads((RESULT / "proximity/summary.json").read_text())
    require(proximity_summary["total_directed_cases"] == len(joined) == 244, "wrong case count")
    require(
        proximity_summary["thresholds"] == [proximity.summarize(joined, *t) for t in proximity.THRESHOLDS],
        "proximity results differ from the original ledgers",
    )
    for name in proximity.FILES:
        require(proximity_summary["source_sha256"][name] == sha256(SOURCE / name), f"source hash differs: {name}")
    require(
        proximity_summary["analysis_sha256"] == sha256(ROOT / "tools/acg_proximity_audit.py"),
        "proximity analysis hash differs",
    )
    require(
        proximity_summary["protocol_sha256"] == sha256(ROOT / "docs/research/acg-followup/proximity/PROTOCOL.md"),
        "proximity protocol hash differs",
    )

    states = proximity.read_csv(RESULT / "state/handoff_states.csv")
    index = proximity.unique(states, KEY)
    separations = proximity.unique([r for r in original[0] if r["seconds"] == "3"], KEY)
    observed = {row["key"]: row for row in joined}
    require(set(index) == set(observed), "state ledger does not match original comparison keys")
    for key, row in index.items():
        previous = observed[key]
        require(row["b"] == separations[key]["b"], f"cut tick differs for {key}")
        for column, old in (("separation_m", "distance"), ("heading_deg", "heading")):
            require(
                math.isclose(float(row[column]), previous[old], rel_tol=1e-12, abs_tol=1e-9),
                f"{column} differs for {key}",
            )
        for field in ("donor_finish", "other_finish"):
            require(int(row[field]) == previous[field], f"{field} differs for {key}")
        speeds = [float(row["speed_standard_mps"]), float(row["speed_once_mps"])]
        gap = float(row["speed_gap_mps"])
        velocity_gap = float(row["velocity_gap_10ms_mps"])
        require(all(math.isfinite(v) for v in speeds + [gap, velocity_gap]), f"nonfinite speed for {key}")
        require(gap >= 0 and velocity_gap >= 0, f"negative gap for {key}")
        require(math.isclose(gap, abs(speeds[0] - speeds[1]), abs_tol=1e-12), f"speed gap differs for {key}")
        for field in ("standard", "once"):
            contacts = row[f"contacts_{field}"]
            require(len(contacts) == 4 and set(contacts) <= {"0", "1"}, f"invalid contacts for {key}")
        require(
            int(row["same_contacts"]) == (row["contacts_standard"] == row["contacts_once"]),
            f"contact agreement differs for {key}",
        )
        require(
            int(row["same_checkpoint"]) == (row["checkpoint_standard"] == row["checkpoint_once"]),
            f"checkpoint agreement differs for {key}",
        )
    selected = [r for r in states if float(r["separation_m"]) <= 0.25 and float(r["heading_deg"]) <= 5]
    counts = Counter((int(r["donor_finish"]), int(r["other_finish"])) for r in selected)
    require(tuple(counts[k] for k in ((1, 1), (1, 0), (0, 1), (0, 0))) == (90, 35, 2, 2), "outcomes differ")
    state_summary = json.loads((RESULT / "state/summary.json").read_text())
    require(
        state_summary["total_replay_ticks"] == sum(2 * (int(r["b"]) + 3000) for r in states),
        "reconstruction tick count differs",
    )

    def summarize(rows):
        def measure(field):
            values = [float(r[field]) for r in rows]
            return {"min": min(values), "median": statistics.median(values), "max": max(values)} if values else None

        return {
            "cases": len(rows),
            "pairs": len({(r["track"], r["seed"], r["worker"]) for r in rows}),
            "same_contacts": sum(int(r["same_contacts"]) for r in rows),
            "same_checkpoint": sum(int(r["same_checkpoint"]) for r in rows),
            "speed_gap_mps": measure("speed_gap_mps"),
            "velocity_gap_10ms_mps": measure("velocity_gap_10ms_mps"),
        }

    require(state_summary["all_244"] == summarize(states), "all-cases summary differs")
    require(state_summary["selected_129"] == summarize(selected), "selected-cases summary differs")
    for track in proximity.TRACKS:
        require(state_summary["by_track"][track] == summarize([r for r in selected if r["track"] == track]), track)
    for key, name in (((1, 1), "both"), ((1, 0), "donor_only"), ((0, 1), "other_only"), ((0, 0), "neither")):
        group = [r for r in selected if (int(r["donor_finish"]), int(r["other_finish"])) == key]
        require(state_summary["outcomes"][name] == summarize(group), name)
    recovery = json.loads((RESULT / "independent/recovery.json").read_text())
    require(recovery["completed"] and recovery["source_pairs_attempted"] == 2, "incomplete recovery pilot")
    require(recovery["source_pairs_eligible"] == 1, "incorrect eligibility count")
    require(recovery["excluded_pair"] == {"track": "desert-3", "reason": "once_no_finish"}, "excluded pair differs")
    keys = (
        (h, receiver, mode) for h in (3000, 8000) for receiver in ("standard", "once") for mode in ("own", "exchange")
    )
    expected = set(keys)
    cases = {(r["h"], r["receiver"], r["mode"]): r for r in recovery["jobs"]}
    require(len(cases) == len(recovery["jobs"]) == 8 and set(cases) == expected, "recovery schedule differs")
    for row in cases.values():
        require(row["status"] == "completed" and row["track"] == "winter-1", "invalid recovery job")
        finish = row["terminal"] == "finish"
        require(finish == (row["finish_ms"] is not None) == (row["verified"] is True), "inconsistent recovery finish")
        require(finish == row["fresh_process_verified"], "missing fresh-process verification")
    require(sum(r["ticks"] for r in cases.values()) == 28_492_812, "recovery work differs")
    observed = tuple(
        sum(cases[h, receiver, mode]["terminal"] == "finish" for receiver in ("standard", "once"))
        for h in (3000, 8000)
        for mode in ("own", "exchange")
    )
    require(observed == (2, 1, 2, 0), "recovery finish counts differ")

    pilot_path = RESULT / "slack/pilot.json"
    pilot = json.loads(pilot_path.read_text())
    audit = json.loads((RESULT / "slack/independent-audit.json").read_text())
    scheduled = {
        (t, m, a, w) for t in ("desert-1", "winter-5") for m in ("own", "exchange") for a in (300, 2000) for w in (1, 4)
    }
    cells = {(r["track"], r["mode"], r["allowance"], r["width"]): r for r in pilot["rows"]}
    require(len(cells) == len(pilot["rows"]) == 16 and set(cells) == scheduled, "allowance schedule differs")
    for row in cells.values():
        require(row["receiver"] == "standard" and row["h"] == 8000, "invalid allowance handoff")
        require(row["ticks"] <= row["budget"] == 16_000_000, "invalid allowance budget")
        require(
            (row["terminal"] == "finish") == (row["finish_ms"] is not None) == (row["verified"] is True),
            "inconsistent allowance finish",
        )
    require(audit["pilot_json_sha256"] == sha256(pilot_path), "allowance input hash differs")
    require(audit["rows"] == pilot["rows"] and audit["scheduled_jobs"] == 16, "allowance audit differs")
    require(
        audit["terminal_counts"] == dict(Counter(r["terminal"] for r in cells.values())),
        "allowance terminal counts differ",
    )
    require(
        audit["post_acquisition_own_reference_checks"] == 2 and len(audit["verified_replays"]) == 12,
        "allowance replay counts differ",
    )
    labels = json.loads((RESULT / "slack/same-trajectory.json").read_text())
    require(labels == deadline_labels.calculate(), "same-trajectory threshold analysis differs")

    pruning_path = RESULT / "pruning/pilot.json"
    pruning = json.loads(pruning_path.read_text())
    eligibility = json.loads((RESULT / "pruning/eligibility.json").read_text())
    rerun = json.loads((RESULT / "pruning/audit.json").read_text())
    require(pruning["completed"] and len(pruning["jobs"]) == 8, "pruning pilot incomplete")
    require([j["job"] for j in pruning["jobs"]] == eligibility["schedule"], "pruning schedule differs")
    require(
        (
            eligibility["early_before_release"],
            eligibility["first_action_failures"],
            eligibility["continuation_pruned"],
            eligibility["selected_cases"],
        )
        == (6, 40, 100, 4),
        "pruning eligibility differs",
    )
    require(
        pruning["manifest_sha256"] == eligibility["manifest_sha256"] == rerun["manifest_sha256"]
        and rerun["pilot_sha256"] == sha256(pruning_path)
        and rerun["all_matched"],
        "pruning rerun or manifest differs",
    )
    expected_actions = {"desert-1": 3, "summer-7": 1, "winter-3": 2, "winter-5": 1}
    for job in pruning["jobs"]:
        row = job["row"]
        require(job["status"] == "completed" and row["terminal"] == "no_candidate", "pruning terminal differs")
        require(
            row["finish_ms"] is None and row["cap"] == 8_000_000 and row["ticks"] <= row["cap"],
            "pruning outcome or cap differs",
        )
        require(
            row["ticks"] == row["base_ms"] + row["prefix_ticks"] + sum(p["steps"] for p in row["path"]),
            "pruning work differs",
        )
        actions = sum(p["index"] >= 0 for p in row["path"])
        if row["policy"] == "original":
            require(row["path"][0]["finite"] == 0 and actions == 0, "original pruning outcome differs")
        elif row["policy"] == "short":
            require(
                row["path"][0]["finite"] == 129 and actions == expected_actions[row["track"]],
                "short-horizon outcome differs",
            )
        else:
            raise ValueError("unknown pruning policy")
    require(sum(j["row"]["ticks"] for j in pruning["jobs"]) == 2_805_954, "pruning total work differs")

    stop_results = json.loads((RESULT / "pruning-stop/results.json").read_text())
    original_stops_path = SOURCE / "stops.json"
    require(
        sha256(original_stops_path) == "f85a9ac4e4931d467efbd415ae0910558f15ffa3853386aed6af2491c8ad3a51",
        "historical candidate-stop ledger differs from the archived copy",
    )
    original_stops = json.loads(original_stops_path.read_text())["rows"]
    fields = ("track", "seed", "worker", "receiver", "h", "mode")
    old_index = {tuple(row[k] for k in fields): row for row in original_stops}
    require(len(old_index) == len(original_stops), "duplicate historical candidate-stop keys")
    require(stop_results["completed"] and len(stop_results["jobs"]) == 4, "pruning-stop schedule differs")
    require(stop_results["original_pilot_sha256"] == sha256(pruning_path), "pruning-stop source differs")
    selected_jobs = [job["job"] for job in pruning["jobs"] if job["row"]["policy"] == "short"]
    require([job["job"] for job in stop_results["jobs"]] == selected_jobs, "pruning-stop jobs differ")
    for job in stop_results["jobs"]:
        require(job["status"] == "completed" and job["matched_original_non_timing"], "pruning-stop path differs")
        old = old_index[tuple(job["job"][:6])]
        require(len(old["stops"]) == 1 and old["stops"][0]["n"] == 129, "historical pool differs")
        expected_stop = old["stops"][0]
        candidates = job["final_pool"]["candidates"]
        require(
            len(candidates) == 129 and {r["index"] for r in candidates} == set(range(129)),
            "pruning-stop candidate slots differ",
        )
        for candidate in candidates:
            require(
                (candidate["stop_frame"], candidate["checkpoint"], candidate["deadline"])
                == (expected_stop["at"], expected_stop["cp"], expected_stop["cutoff"])
                and candidate["reason"] == "checkpoint_timeout"
                and not candidate["finite"],
                "pruning-stop frame, checkpoint, deadline or outcome differs",
            )

    snapshot = json.loads((RESULT / "snapshot/results.json").read_text())
    expected_cuts = {(track, cut) for track in proximity.TRACKS for cut in (1000, 5000, 10000)}
    observed_cuts = {(r["track"], r["cut_ms"]) for r in snapshot["cases"]}
    require(
        snapshot["completed"] and len(snapshot["cases"]) == 15 and observed_cuts == expected_cuts,
        "snapshot schedule differs",
    )
    require(all(r["matched"] and r["compared_ticks"] == 2000 for r in snapshot["cases"]), "snapshot comparisons differ")
    cross_path = RESULT / "crossref/pilot.json"
    cross = json.loads(cross_path.read_text())
    cross_audit = json.loads((RESULT / "crossref/audit.json").read_text())
    expected_cases = [(r, m) for r in ("standard", "once") for m in ("own", "exchange")]
    require(
        cross["completed"] and [(c["receiver"], c["mode"]) for c in cross["cases"]] == expected_cases,
        "crossed-reference schedule differs",
    )
    require(
        cross_audit["pilot_sha256"] == sha256(cross_path)
        and cross_audit["manifest_sha256"] == cross["manifest_sha256"],
        "crossed-reference audit differs",
    )
    require(
        (cross_audit["case_count"], cross_audit["arm_count"], cross_audit["successful_fresh_replays"]) == (4, 8, 6),
        "crossed-reference audit counts differ",
    )
    expected_finishes = {
        ("standard", "own"): (17215, 17231),
        ("standard", "exchange"): (None, None),
        ("once", "own"): (17158, 17196),
        ("once", "exchange"): (17003, 17215),
    }
    for case, checked in zip(cross["cases"], cross_audit["cases"], strict=True):
        key = (case["receiver"], case["mode"])
        require(
            (checked["receiver"], checked["mode"]) == key and checked["handoff_visible_state_and_input_match"],
            "crossed-reference handoff differs",
        )
        require([arm["reference"] for arm in case["arms"]] == ["original", "once"], "reference order differs")
        require(tuple(arm["finish_ms"] for arm in case["arms"]) == expected_finishes[key], "reference finishes differ")
        for arm, observed in zip(case["arms"], checked["arms"], strict=True):
            require(
                all(arm[k] == observed[k] for k in ("reference", "terminal", "finish_ms", "ticks", "input_sha256")),
                "crossed-reference audited arm differs",
            )
            require(arm["ticks"] <= arm["budget"] == 8_000_000, "crossed-reference budget differs")
            if arm["finish_ms"] is not None:
                require(
                    arm["fresh_process_verified"] and not arm["strict_checkpoint_audit"]["strict_violations"],
                    "crossed-reference finish lacks clean fresh replay",
                )
    require(
        cross_audit["prior_successful_output_digest_matches"] == 3
        and cross_audit["prior_failed_outputs_without_comparable_digest"] == 1,
        "crossed-reference baseline digest counts differ",
    )

    source_path = RESULT / "crossref/source.json"
    forced = json.loads(source_path.read_text())
    forced_audit = json.loads((RESULT / "crossref/source-audit.json").read_text())
    require(
        forced["completed"] and len(forced["jobs"]) == 2 and forced_audit["pilot_sha256"] == sha256(source_path),
        "forced-prefix source pilot differs",
    )
    require([r["track"] for r in forced["jobs"]] == ["desert-3", "winter-1"], "forced-prefix schedule differs")
    for row, checked in zip(forced["jobs"], forced_audit["jobs"], strict=True):
        require(
            row["status"] == "completed" and row["terminal"] == "finish" and row["forced_changed_ticks"] == 20,
            "forced-prefix outcome differs",
        )
        require(
            row["qualifying_distinct_prefix"]
            and checked["qualifying_distinct_prefix"]
            and checked["independent_replay"]["fresh_process_verified"]
            and not any(checked["independent_replay"]["equal_source_prefixes"]),
            "forced-prefix audit differs",
        )
        require(
            row["finish_ms"] == checked["finish_ms"] and row["finish_ms"] <= row["base_ms"] + 2000,
            "forced-prefix finish differs",
        )
    require(
        forced_audit["attempts"] == 2 and forced_audit["qualifying_distinct_prefixes"] == 2,
        "forced-prefix counts differ",
    )

    memory = json.loads((RESULT / "memory-probe/results.json").read_text())
    require(
        memory["completed"] and [(c["receiver"], c["mode"]) for c in memory["cases"]] == expected_cases,
        "memory-probe schedule differs",
    )
    for case in memory["cases"]:
        pages = case["heap_page_differences"]
        require(
            case["handoff_visible_state_and_input_match"] and case["follow_on_ticks"] == 1000,
            "memory-probe handoff differs",
        )
        require(
            case["follow_on_differing_state_records"] == 0 and case["first_differing_state_offset"] is None,
            "memory-probe visible trajectory differs",
        )
        require(
            case["heap_differing_pages"] == len(pages)
            and case["heap_differing_bytes"] == sum(p["differing_bytes"] for p in pages),
            "memory-probe heap accounting differs",
        )
    print("Verified reduced proximity, deadline, recovery, pruning, snapshot, reference and memory records.")


def verify():
    import acg_followup_analysis as further

    if not __debug__:
        raise RuntimeError("Do not disable the numerical integrity checks with -O")
    initial_pilots()
    further.verify()
    print("These checks use reduced measurements. Replaying physics requires separate access to the private inputs.")


if __name__ == "__main__":
    verify()
