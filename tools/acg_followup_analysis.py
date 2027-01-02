"""Checks for the second set of reduced studies. No simulation or nonstandard imports."""

import acg_article_counts as article
import acg_checkpoint_groups as checkpoints
import acg_companion_tables as companion
import acg_horizon_reports as horizons
import acg_incumbent_audit as incumbent
import acg_label_resampling as labels
import acg_pair_outcomes as pairs
import acg_phase_receipts as phases
import acg_playback_transitions as transitions
import acg_screen_audit as screen_audit
import acg_screen_report as screening
import acg_work_partition as savings
from acg_report_io import OUT, ROOT, read, require, sha


def prior_exposure():
    """Confirm which layouts appeared even in the exploratory source screens."""
    folder = OUT / "independent"
    base = read(ROOT / "results/research/acg-audit/replay.json")
    attempts = read(folder / "prefix-pilot.json")

    def hashes(data):
        for name, value in data["hashes"].items():
            if name.startswith(
                (
                    "docs/research/acg-followup/independent/",
                    "tools/acg_independent_",
                    "results/research/acg-audit/",
                    "results/research/acg-extension/",
                    "results/research/acg-followup/independent/",
                )
            ):
                require(sha(ROOT / name) == value, "changed pilot source " + name)

    hashes(attempts)
    tracks = base["tracks"]
    require(len(tracks) == 17 and sum(len(r["tas"]) for r in tracks.values()) == 37, "TAS inventory")
    require(
        attempts["source_commit"] == base["tas_commit"]
        and attempts["cut_ms"] == 1000
        and attempts["durations_ms"] == [3000, 8000],
        "source snapshot",
    )
    included = sorted(set(tracks) - set(transitions.TRACK_PAIRS) - {"summer-4"})
    rows = attempts["rows"]
    require(included == [r["track"] for r in rows] and len(rows) == attempts["selected"] == 11, "prefix cohort")
    require(attempts["eligible"] == 0 and attempts["unique_track_prefixes"] == 11, "source prefix attrition")
    for row in rows:
        times = sorted(s["frames"] for s in tracks[row["track"]]["tas"])
        require(
            row["source_frames"] == [times[0], times[-1]] and len(times) == row["source_count"], "wrong imported laps"
        )
        reasons = ["identical_" + s for s in ("prefix", "3s_window", "8s_window") if not row["distinct_" + s]]
        require(reasons == row["reasons"] and reasons[0] == "identical_prefix" and not row["eligible"], "failed screen")
    require(
        [sum(row["distinct_" + str(h) + "s_window"] for row in rows) for h in (3, 8)] == [6, 9], "window coincidences"
    )
    gen = read(folder / "source-generation.json")
    hist = read(folder / "history-overlap.json")
    hashes(hist)
    require(gen["completed"] and len(gen["rows"]) == 2, "incomplete source generation")
    for t, c, h in zip(("desert-3", "winter-1"), gen["rows"], hist["rows"], strict=True):
        d = read(folder / ("crossing-audit-" + t + ".json"))
        hashes(d)
        require(
            c["track"] == d["track"] == h["track"] == t and c["verified"] and c["fresh_process_verified"],
            "pilot identity",
        )
        require(
            not c["eligible"]
            and c["exclusion_reasons"] == ["prefix_matches_imported_source"]
            and c["equal_source_prefixes"] == [True, False],
            "candidate wrongly retained",
        )
        best = min(tracks[t]["tas"], key=lambda r: r["frames"])
        require(c["base_ms"] == best["frames"] and d["reference_crossings"] == best["crossings"], "reference check")
        require(
            d["track_sha256"] == tracks[t]["sha256"]
            and not d["strict_violations"]
            and all(a <= b + 2000 for a, b in zip(d["candidate_crossings"], d["reference_crossings"], strict=True)),
            "pilot crossing record",
        )
        require(
            h["candidate_available"]
            and h["prior_jobs"] == 10
            and h["matching_prior_jobs"] == h["distinct_matching_prefixes"] == 0,
            "historical prefix comparison",
        )


def adaptive_pairs():
    source = OUT / "crossref/pairs.json"
    reduced, audit = read(source), read(source.with_name("pairs-audit.json"))
    require(reduced["completed"] and reduced["manifest_sha256"] == audit["manifest_sha256"], "derived pair completion")
    require(
        sha(source) == audit["pilot_sha256"]
        and sha(ROOT / "tools/acg_crossref_pair_audit.py") == audit["audit_script_sha256"],
        "derived pair sources",
    )
    require(
        len(reduced["jobs"]) == audit["arm_count"] == 4 and audit["fresh_verified_finishes"] == 3, "derived arm count"
    )
    expected = [
        ("desert-3", "standard", 20444),
        ("desert-3", "once", 20439),
        ("winter-1", "standard", None),
        ("winter-1", "once", 17016),
    ]
    for actual, checked, job in zip(reduced["jobs"], audit["jobs"], expected, strict=True):
        require(
            {k: actual[k] for k in checked} == checked and actual["status"] == "completed", "derived result identity"
        )
        require((actual["track"], actual["arm"], actual["finish_ms"]) == job, "derived result values")
        require(actual["ticks"] <= actual["budget"] == 12_000_000, "derived arm cap")
        success = actual["finish_ms"] is not None
        require(
            (actual["terminal"] == "finish")
            == success
            == bool(actual["fresh_process_verified"])
            == bool(actual["verified"]),
            "derived arm verification",
        )
        require(actual["terminal"] in ("finish", "limit"), "unresolved derived pair")
    require(reduced["pairs"] == audit["pairs"] and audit["eligible_pairs"] == 1, "derived qualification review")
    yes, no = reduced["pairs"]
    require(yes["track"] == "desert-3" and yes["eligible"] and not yes["exclusion_reasons"], "included pilot")
    require(
        not no["eligible"] and no["track"] == "winter-1" and no["exclusion_reasons"] == ["standard_no_finish"],
        "excluded pilot",
    )
    q = yes["pair"]
    require(
        q["b"] == 1000
        and q["future_3s_different"]
        and q["future_8s_different"]
        and q["once_prefix_sha256"] != q["standard_prefix_sha256"],
        "derived control comparisons",
    )


def initial():
    if not __debug__:
        raise RuntimeError("Run without -O. Numerical integrity checks are required.")
    prior_exposure()
    adaptive_pairs()
    t = transitions.verify()
    p = pairs.verify()
    i = incumbent.verify()
    a = article.verify()
    s = labels.verify()
    require(
        t["matched_successful_times_inputs_and_choices"] == 591 and p["overall"]["8000"]["pairs"] == 122,
        "original pairing or cutoffs",
    )
    require(i["receivers"] == 244, "receiver denominator")
    require(a["runtime"] == dict(successes=3733, distinct=2587), "historical runtime responses")
    require(a["score"]["sign_flip"] == 0.03125, "historical score sensitivity")
    require(s["exact_rational_pp"] == ["212/5", "3725/64"], "exact ratio quantiles")
    companion.verify()
    screening.verify()
    screen_audit.verify_panel(False)
    checkpoints.verify()
    ordinary = savings.verify()
    require(
        ordinary["total"]["saved"] == 3_358_059_973 and ordinary["total"]["only_calls_net"] == 3_297_226_794,
        "independent total step count",
    )
    borrowed = ordinary["conditions"]["exchange_8000"]["total"]
    require(
        (borrowed["common_calls"], borrowed["without_only_calls"], borrowed["only_calls_net"])
        == (1470, 5173, 2459855892),
        "independent eight-second decomposition",
    )
    import acg_opportunity_bounds as bounds

    bounds.verify()
    horizons.factorial()
    phases.verify_phase("pruning-factorial-16m")
    print(
        "Rebuilt the historical tables, 122 paired contrasts, exact interval, incumbent analysis and both budget grids."
    )


def extended():
    import acg_blocks_report as mixed
    import acg_browser_report as browser
    import acg_certificate_report as certificate
    import acg_dual_report as dual
    import acg_ending_report as endings
    import acg_fallback_example as exception
    import acg_fallback_report as fallback
    import acg_fast_records_report as record_check
    import acg_fast_report as prospective
    import acg_fast_segments_verifiers as fast_segments_check
    import acg_fast_verifiers_audit as third_check
    import acg_finish_report as finish
    import acg_guide_bounds as guide_bounds
    import acg_guide_report as guide
    import acg_incumbent_policy as policy
    import acg_joint_finishes as joint
    import acg_keep_report as keep_report
    import acg_layout_immediate_audit as now
    import acg_layout_report as layouts
    import acg_mixed_guides_report as extra_guides
    import acg_more_retries_audit as new_attempts
    import acg_panel_retries as new_allocation
    import acg_placement_report as placement
    import acg_prefix_bounds as prefixes
    import acg_recipient as changed
    import acg_restart_filter as after_move
    import acg_restart_report as restarts
    import acg_search_table as intervention
    import acg_segments_report as segments
    import acg_segments_verifiers as segments_check
    import acg_sharing_counts as counts
    import acg_sharing_report as sharing
    import acg_sharing_times as times
    import acg_sharing_times_audit as time_audit
    import acg_sharing_weights as sharing_weights
    import acg_sharing_work as costs
    import acg_sharing_work_audit as cost_audit
    import acg_slot_replay_verify as slots
    import acg_stock_report as stock
    import acg_streams_report as repeat_report
    import acg_streams_verifiers_audit as repeat_check
    import acg_tail_cascade_history as history
    import acg_tail_limits as late
    import acg_tail_receipt as tail
    import acg_tail_tables as tail_tables
    import acg_trace_report as trace

    phases.verify()
    horizons.panel()
    savings.verify(short=True)
    print("Verified phase receipts and both scoring horizons on all eight-second handoffs.")
    slots.verify()
    print("Verified the reduced replay diagnostics for original and short scoring.")
    fallback.verify()
    exception.verify()
    intervention.verify()
    placement.verify()
    print("Verified selective fallback and both four-second playback orders.")
    layouts.verify()
    guide.verify()
    guide_bounds.verify()
    screening.verify(additional=True)
    screen_audit.verify_panel(True)
    print("Verified generation, qualification, predicted choices and crossed guides on the additional layouts.")
    tail.verify(read(tail.RECEIPT))
    tail_tables.verify()
    history.verify()
    late.verify()
    now.verify()
    policy.verify()
    finish.verify()
    print("Checked historical late searches, the new editing decisions and all additional completion trials.")
    r = stock.verify()["combined"]
    restarts.verify()
    after_move.verify()
    mixed.verify()
    sharing.verify()
    sharing_weights.verify()
    extra_guides.verify()
    endings.verify()
    prospective.verify()
    records = record_check.verify()
    print("Checked", records["totals"]["jobs"], "repeated handoffs and fixed continuations.")
    costs.verify()
    cost_audit.verify(complete=True)
    print("Checked joint finishes at all absolute and relative per-pair work caps.")
    times.verify()
    time_audit.verify(complete=True)
    counts.verify()
    joint.verify()
    print("Checked joint outcomes and four versus eight trial costs for Five, Nine and the four Fresh rounds.")
    print("Checked the number of joint assignments and the informative time comparisons.")
    print("Compared feasible lap times when switching which block must be shared.")
    trace.verify()
    print("Checked all 432 repeats with a single starting trace against the three-trace originals.")
    verification = third_check.verify()
    print("Checked both ending rules and", verification["encodings"], "fastest-reference recordings per runtime.")
    new_runs = repeat_report.verify()
    changed.verify()
    prefixes.verify()
    orders = certificate.verify()
    if sum(panel["First"][k]["n"] for panel in orders.values() for k in ("yes", "no")) != 452:
        raise ValueError("incomplete search order comparisons")
    print("Verified 128 search orders per constraint and every step and query cap on six two-block tables.")
    print("Checked ranges over all ways of choosing one pair per Standard opening.")
    print("Checked the recipient outcomes, earlier prefixes and bounds from tied choices.")
    total = sum(r["successful_cells"] for r in new_runs["rounds"][1:])
    checked = repeat_check.verify()
    if checked["total"] != total or checked["mismatches"]:
        raise ValueError("additional stream checks need inspection")
    print("Checked 1,656 additional jobs and", checked["encodings"], "replays per runtime.")
    print("Checked all 1,296 eight-second assignments under the three guides on nine tracks.")
    new_choices = segments.verify()
    expanded = segments_check.verify()
    if expanded["total"] != new_choices["checks"]["finishes"] or expanded["mismatches"]:
        raise ValueError("four-block runtime checks need inspection")
    print("Checked 1,296 new four-block attempts and", expanded["total"], "further replays per runtime.")
    print("Verified agreement on all 16 subsets against 256 joint assignments on each of 54 pairs.")
    earlier, later = keep_report.verify()
    require(earlier["n"] == 54 and later["n"] == 69, "four-block cohort mismatch")
    fresh_checks = fast_segments_check.verify()
    rows = read(OUT / "fast/segments-summary.json")["checks"]
    if fresh_checks["total"] != rows["finishes"] or fresh_checks["mismatches"]:
        raise ValueError("matched search runtime checks need inspection")
    print("Checked 1,656 new four-block attempts and", fresh_checks["total"], "further replays per runtime.")
    print("Recomputed the matched searches, reciprocal swaps, retries and charged work on both complete grids.")
    print("Checked the limits of assigning the same block to two openings for 176 earlier and 69 fresh pairs.")
    new_attempts.verify()
    new_allocation.verify()
    r2 = dual.verify()["combined"]
    print("Verified the two additional retry rules and", r2["requests_per_engine"], "extra requests per runtime.")
    observed = browser.verify()
    print("Checked", 3 * observed["overall"]["n"], "Chrome replies, with", observed["differences"], "disagreements.")
    print(f"Verified {r['requests']:,} original-worker responses in the six additional batches.")


def verify():
    initial()
    extended()


if __name__ == "__main__":
    verify()
