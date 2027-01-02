"""Explicit file inventory for the additional numerical evidence, with disclosure checks."""

from __future__ import annotations

import json
import re
from pathlib import Path

from acg_incumbent_audit import DIGESTS
from acg_phase_receipts import PHASES

DOC = "docs/research/acg-followup"
RES = "results/research/acg-followup"
DRAFT = DOC + "/manuscript"
ROOT = Path(__file__).resolve().parents[1]


def listing(folder, names, ending=""):
    return [folder + "/" + name + ending for name in names.split()]


# Each filename is selected here, without recursive scans of the working tree or raw runs.
BASE = [
    "LICENSE",
    "docs/paper/acg2027/exchange/release-plan.md",
    "tools/polysim/acg_verify_gjs.js",
    "tools/polysim/record_states.mjs",
    "results/research/acg-audit/replay.json",
    *listing(
        "tools",
        """
        acg_followup_analysis acg_followup_manifest acg_followup_package acg_article_counts
        acg_checkpoint_groups acg_companion_tables acg_incumbent_audit acg_report_io acg_playback_transitions
        acg_opportunity_bounds acg_screen_flags acg_screen_report acg_screen_audit
        acg_pair_outcomes acg_label_resampling acg_work_partition acg_results_figures acg_phase_receipts
        acg_horizon_reports acg_factorial_audit acg_pruning_extended_audit
        acg_pruning_factorial_report acg_pruning_factorial_runs acg_pruning_factorial16
        acg_pruning_factorial16_test acg_fixed_runs acg_penalty_runs acg_release_runs
        acg_crossref_pair acg_crossref_pair_audit acg_independent_pair
        acg_stock_replays acg_independent_generate
    """,
        ".py",
    ),
    *listing(
        "tools",
        """
        acg_independent_prefix_pilot acg_independent_crossings acg_independent_history acg_independent_generate
        acg_pruning_factorial_contract acg_pruning_factorial_run acg_pruning_factorial16_run
        acg_pruning_factorial_test acg_crossref_pair acg_crossref_pair_check acg_crossref_pair_core
        acg_crossref_pair_env acg_crossref_pair_observer acg_crossref_pair_review acg_independent_pair_audit
    """,
        ".mjs",
    ),
    *listing(
        "tests",
        """
        test_acg_followup_diagnostics.py test_acg_label_resampling.py test_acg_handoff_state.py
        test_acg_screen_flags.py test_acg_work_partition.py test_acg_proximity_audit.py test_acg_crossref_pair.mjs
    """,
    ),
    *listing(
        DOC,
        """
        transitions/screen layouts/screen-plan
        transitions/work-partition transitions/work-independent-review
        transitions/uncertainty-plan transitions/uncertainty transitions/pairs transitions/report
        independent/pilot-plan independent/pilot-report independent/history-overlap-plan independent/crossing-audit-plan
        incumbent/report crossref/pair-report crossref/pair-independent-review
        pruning-factorial/paused pruning-factorial/protocol pruning-factorial/report
        pruning-factorial/independent-review pruning-factorial-16m/draft-dec27
        pruning-factorial-16m/protocol pruning-factorial-16m/report pruning-factorial-16m/independent-review
        stock-replay/protocol
    """,
        ".md",
    ),
    *listing(
        DRAFT + "/tables",
        """
        cohorts release late departure editing counts fixed stages work proximity incumbent
        allowances label-sensitivity rescue-bounds two-caps cost-long screen-original screen-original-tracks
    """,
        ".tex",
    ),
    *listing(DRAFT + "/figures", "crossing recovery screening expiry", ".pdf"),
    *["results/research/" + s for s in DIGESTS],
    *listing("results/research/acg-extension", "development_pairs.csv transfer_pairs.csv transfer.json"),
    *listing(
        "results/research/acg-exchange",
        """
        late_cases.csv opening_measures.csv cut_controls.csv release_pairs.csv release_runs.csv
        departure_cases.csv edited_cases.csv pool_choices.csv timing_control.csv runtime_cases.csv
        runtime_additions.csv release_summary.json deadline.json stop_cases.csv
    """,
    ),
    *listing(
        RES,
        """
        transitions/screen.json transitions/screen.csv layouts/screen-intent.json
        transitions/work-partition.csv transitions/work-partition.json
        transitions/rescue-bounds.json transitions/checkpoint-groups.json
        transitions/labels.csv transitions/resampling.json transitions/summary.json
        transitions/pairs.json transitions/article-checks.json incumbent/summary.json
        independent/prefix-pilot.json independent/history-overlap.json
        independent/crossing-audit-desert-3.json independent/crossing-audit-winter-1.json
        crossref/pairs.json crossref/pairs-audit.json
        pruning-factorial/factorial.json pruning-factorial/factorial.png pruning-factorial/factorial.pdf
        pruning-factorial/interruption.json pruning-factorial-16m/summary.json
        pruning-factorial-16m/results.json pruning-factorial-16m/grid.csv pruning-factorial-16m/receipt.json
    """,
    ),
]

MORE = [
    *listing(
        "tools",
        """
        acg_browser_worker acg_browser_inventory acg_browser_replay acg_browser_report
        acg_clock_runs acg_cut_runs acg_deadline_runs acg_departure_runs acg_editable_runs acg_exchange
        acg_exchange_validation acg_immediate_runs acg_penalty_export acg_runtime_checks acg_transfer_repeat
        acg_transfer_runs
        acg_short_panel acg_fallback acg_fallback_audit acg_fallback_report acg_fallback_example acg_placement
        acg_placement_audit acg_placement_report acg_layout_generate acg_layout_qualify
        acg_layout_recover acg_layout_audit acg_layout_report acg_layout_results acg_panel_figures
        acg_stock_report acg_restarts acg_retry_budget acg_restart_results acg_restart_audit acg_restart_report
        acg_restart_filter acg_transfer_verifiers acg_dual_report acg_blocks acg_blocks_audit acg_panel_retries
        acg_more_retries acg_more_retries_audit acg_panel_retry_audit acg_blocks_figure acg_blocks_report
        acg_fast_figure acg_fast_records acg_fast_records_report
        acg_fast_streams acg_streams_audit acg_streams_margin_audit acg_streams_verifiers acg_streams_verifiers_audit
        acg_sharing_counts acg_joint_finishes acg_sharing_figure
        acg_streams_results acg_streams_report acg_recipient acg_prefix_bounds
        acg_streams_figure acg_agreement_figure
        acg_trace_control acg_trace_audit acg_trace_report
        acg_segments acg_segments_math acg_segments_audit acg_segments_results acg_segments_report
        acg_segments_verifiers acg_segments_figure
        acg_fast_segments acg_fast_segments_audit acg_fast_segments_verifiers
        acg_keep acg_keep_audit acg_keep_report acg_keep_figure
        acg_certificate acg_certificate_report acg_certificate_audit acg_certificate_figure
        acg_sharing_explorer acg_segments_window_check acg_window_check
        acg_sharing_times acg_sharing_times_audit
        acg_ending_choices acg_ending_report acg_ending_audit
        acg_fast_generate acg_fast_trials acg_fast_audit acg_fast_verifiers acg_fast_verifiers_audit acg_fast_report
        acg_sharing acg_sharing_audit acg_sharing_report acg_sharing_weights
        acg_sharing_work acg_sharing_work_audit acg_sharing_work_figure
        acg_mixed_verifiers acg_mixed_guides acg_mixed_guides_audit acg_mixed_guides_report
        acg_layout_predict acg_guide_audit acg_guide_report acg_guide_bounds
        acg_layout_finish acg_finish_checks acg_finish_report acg_layout_verifiers
        acg_incumbent_choices acg_incumbent_policy acg_layout_immediate acg_layout_immediate_audit
        acg_tail_limits acg_tail_cascade_history acg_search_table
        acg_tail_display acg_tail_tables acg_tail_receipt acg_tail_runs acg_tail_sensitivity
        acg_tail_validation acg_tail_verify
        acg_slot_replay_first acg_slot_replay_plan acg_slot_replay_probe acg_slot_replay_recheck
        acg_slot_replay_short acg_slot_replay_test acg_slot_replay_verify
    """,
        ".py",
    ),
    *listing(
        "tools",
        """
        acg_browser_inputs acg_short_panel acg_fallback acg_fallback_policy acg_placement acg_restarts acg_blocks
        acg_fast_reference acg_fast_records acg_trace_control acg_segments acg_fast_segments
        acg_mixed_guides acg_layout_generate acg_layout_qualify acg_layout_recover acg_layout_predict acg_guide_choice
        acg_tail_core acg_tail_replay acg_tail_rerun acg_tail_run acg_tail_test
        acg_tail_limits acg_finish_record acg_layout_finish acg_layout_immediate
        acg_slot_replay_core acg_slot_replay_first acg_slot_replay_payload acg_slot_replay_probe
        acg_slot_replay_recheck acg_slot_replay_short acg_slot_replay_test
    """,
        ".mjs",
    ),
    "tools/acg_browser_message.js",
    "tools/acg_sharing_explorer.html",
    "tools/acg_segments_explorer.html",
    *listing(
        "results/research/acg-exchange", "runtime.json runtime_cuts.json runtime_clock.json runtime_deadline.json"
    ),
    *listing(
        "tests",
        "test_acg_fast_streams.py test_acg_streams_audit.py test_acg_streams_margin_audit.py "
        "test_acg_streams_verifiers.py test_acg_sharing_counts.py test_acg_streams_results.py test_acg_recipient.py "
        "test_acg_prefix_bounds.py test_acg_joint_finishes.py "
        "test_acg_segments.py test_acg_segments.mjs test_acg_segments_audit.py test_acg_segments_math.py "
        "test_acg_segments_results.py test_acg_segments_verifiers.py "
        "test_acg_fast_segments.py test_acg_fast_segments.mjs test_acg_fast_segments_audit.py "
        "test_acg_fast_segments_verifiers.py test_acg_keep.py test_acg_keep_audit.py "
        "test_acg_certificate.py test_acg_certificate_audit.py "
        "test_acg_trace_control.mjs test_acg_trace_audit.py test_acg_trace_report.py "
        "test_acg_sharing_times.py test_acg_sharing_times_audit.py "
        "test_acg_ending_choices.py test_acg_ending_report.py test_acg_ending_audit.py "
        "test_acg_fast_generate.py test_acg_fast_trials.py test_acg_fast_reference.mjs "
        "test_acg_fast_audit.py test_acg_fast_verifiers.py test_acg_fast_report.py test_acg_fast_records_report.py "
        "test_acg_sharing_work.py test_acg_sharing_work_audit.py "
        "test_acg_sharing.py test_acg_sharing_weights.py test_acg_mixed_guides.py test_acg_mixed_guides.mjs "
        "test_acg_mixed_guides_audit.py test_acg_mixed_guides_report.py "
        "test_acg_blocks.mjs test_acg_blocks.py test_acg_more_retries.py test_acg_panel_retry_audit.py "
        "test_acg_panel_retries.py test_acg_browser_inventory.py test_acg_placement.mjs "
        "test_acg_placement_audit.py test_acg_fallback.mjs "
        "test_acg_guide_choice.mjs test_acg_guide_report.py test_acg_retry_budget.py test_acg_stock_report.py "
        "test_acg_incumbent_choices.py test_acg_layout_immediate.py test_acg_layout_immediate.mjs "
        "acg_finish_fixture.mjs test_acg_finish_controls.py test_acg_layout_finish.py test_acg_guide_bounds.py",
    ),
    *listing(
        DOC,
        """
        browser/protocol browser/report stock-replay/report
        restarts/protocol restarts/independent-review restarts/report restarts/commitment-check restarts/commitment
        layouts/mixed-guides-plan layouts/mixed-guides-report layouts/mixed-guides-independent-review
        layouts/sharing-plan layouts/sharing-sensitivity layouts/sharing layouts/sharing-independent-review
        layouts/sharing-weights layouts/sharing-weights-report
        layouts/sharing-work-plan layouts/sharing-work-report layouts/sharing-work-review
        layouts/ending-plan layouts/ending-report
        layouts/trace-control-plan layouts/trace-control-report layouts/segments-plan layouts/segments-report
        layouts/keep-report fast/segments-plan fast/segments-report
        layouts/certificate-note layouts/certificate-report
        layouts/sharing-times-plan layouts/sharing-times-report
        layouts/sharing-counts-note layouts/sharing-counts-report layouts/joint-finishes
        fast/streams-plan fast/streams-report
        fast/recipient-note fast/recipient-report fast/representatives-note fast/representatives-report
        fast/protocol fast/coverage-note fast/report fast/independent-review fast/record-plan fast/record-report
        layouts/blocks-plan layouts/retries-plan layouts/retry-criteria layouts/retry-report
        layouts/retry-independent-review layouts/blocks-report
        short-panel/work-partition
        short-panel/accounting-note short-panel/protocol short-panel/report short-panel/independent-review
        fallback/protocol fallback/report fallback/independent-review placement/additional-comparisons
        placement/protocol placement/report placement/independent-review layouts/protocol layouts/report
        layouts/bounds-plan layouts/screen layouts/screen-independent-review
        layouts/finish-plan layouts/finish-measurement layouts/finish-report
        layouts/incumbent-plan layouts/incumbent-report
        extension-tail/acg_tail_limits_protocol extension-tail/cascade-history
        layouts/choice-plan layouts/choice-report layouts/choice-independent-review
        layouts/independent-review slot-replay/protocol slot-replay/independent-review slot-replay/diagnostic-plan
        slot-replay/restart extension-tail/protocol extension-tail/sensitivity-plan extension-tail/figure-plan
        extension-tail/validation-protocol extension-tail/README extension-tail/acg_tail_report
    """,
        ".md",
    ),
    *listing(
        DRAFT + "/figures",
        "late-finishes guide-gaps replanned-crossing blocks placement "
        "sharing-contrast sharing-work sharing-example paired-summary streams segments agreement keep certificate",
        ".pdf",
    ),
    *listing(
        DRAFT + "/tables",
        """
        browser tail-outcomes tail-stages tail-bounds tail-offsets tail-checkpoints tail-play-first
        stock-replay restarts-budget restarts-streams restarts-stages restarts-tracks restarts-sensitivity
        restarts-commitment extra-tracks extra-orders extra-rounds extra-starts worker-checks
        mixed-guides mixed-track mixed-work mixed-changes guide-example guide-reversal guide-weighted
        ending-results ending-main ending-cost ending-tracks
        fast-main fast-tracks fast-results fast-cost fast-selection fast-weights fast-records
        sharing sharing-main sharing-intact sharing-rules sharing-losses sharing-weights
        share-work share-rule share-caps share-time share-delay trace-groups
        count-work count-donor count-time joint-finishes joint-work
        streams-rounds streams-rules streams-choice streams-margin streams-track streams-conflicts
        recipient recipient-gains recipient-ties recipient-reuse
        segments-six segments-track segments-all segments-old segments-flow segments-diff segments-work segments-unique
        keep-search keep-reciprocal keep-sensitivity keep-layouts keep-toggle keep-restrictions keep-actual keep-map
        certificate-orders certificate-caps
        blocks-paired blocks-orders blocks-exposure
        cost-short panel forecast horizon-transitions fallback fallback-cost fallback-crossings
        placement placement-stages placement-patterns placement-contrasts layouts-flow
        layouts-tracks layouts-guide-gaps layouts-pairing layouts-matched layouts-stages
        layouts-controls layouts-transitions layouts-work
        screen-new screen-new-tracks
        guide-results guide-paired guide-choice guide-tracks guide-cost guide-bounds
        edit-rules edit-probes edit-tracks finish-rules finish-groups policies
    """,
        ".tex",
    ),
    *[
        f"{RES}/{phase}/{kind}.json"
        for phase in PHASES
        if phase != "pruning-factorial-16m"
        for kind in ("receipt", "results")
    ],
    *listing(
        RES,
        """
        browser/summary.json stock-replay/summary.json
        restarts/summary.json restarts/assignments.csv restarts/allocations.csv restarts/commitment.json
        short-panel/work-partition.csv short-panel/work-partition.json
        short-panel/diagnostic.csv short-panel/summary.json fallback/summary.json fallback/trials.csv
        fallback/events.csv fallback/article-eight.json placement/summary.json placement/receivers.csv
        layouts/screen.json layouts/screen.csv layouts/screen-flags.json
        layouts/choice-intent.json layouts/choice-summary.json layouts/recommendations.csv
        layouts/incumbent-intent.json layouts/incumbent-policy.json layouts/incumbent-summary.json
        layouts/incumbent-attempts.csv layouts/finish-intent.json layouts/finish-summary.json
        layouts/bounds-intent.json layouts/rescue-bounds.json
        layouts/summary.json layouts/selection.csv layouts/openings.csv layouts/handoffs.csv
        layouts/worker-checks.json layouts/blocks/summary.json layouts/block-cases.csv
        layouts/ending-choices.json layouts/ending-summary.json layouts/ending-cases.csv
        layouts/certificate-queries.csv layouts/certificate-summary.json layouts/certificate-caps.csv
        layouts/segments-summary.json layouts/segments-cells.csv layouts/segments-pairs.csv
        layouts/segments-choices.csv layouts/segments-minimal.csv
        layouts/keep-summary.json layouts/keep-menus.csv layouts/keep-rules.csv layouts/keep-effects.csv
        fast/segments-summary.json fast/segments-cells.csv fast/segments-pairs.csv
        fast/segments-choices.csv fast/segments-minimal.csv
        fast/keep-summary.json fast/keep-menus.csv fast/keep-rules.csv fast/keep-effects.csv
        layouts/trace-control-summary.json layouts/sharing-times-cases.csv layouts/sharing-times.json
        layouts/sharing-counts-intent.json layouts/sharing-counts-cases.csv layouts/sharing-counts.json
        layouts/joint-finishes.csv layouts/joint-orders.csv
        fast/streams-summary.json fast/streams-cases.csv fast/streams-witnesses.csv fast/streams-cells.csv
        fast/recipient-intent.json fast/recipient-cases.csv fast/recipient-summary.json fast/representatives.json
        fast/decisions.json fast/summary.json fast/record-summary.json fast/pairs.csv fast/selection.csv
        layouts/mixed-guides-summary.json layouts/mixed-guides-cases.csv
        layouts/sharing-cases.csv layouts/sharing-intact.csv layouts/sharing-summary.json layouts/sharing-weights.json
        layouts/sharing-work.json layouts/sharing-work-cases.csv layouts/sharing-work-caps.csv
        layouts/retry-admissions.csv layouts/retry-summary.json layouts/retry-cases.csv
        slot-replay/first-recheck/results.json slot-replay/first-recheck/summary.json
        slot-replay/short/results.json slot-replay/short/summary.json
        extension-tail/summary.json extension-tail/receipt.json extension-tail/display.json
        extension-tail/sensitivity-intent.json extension-tail/sensitivity.json extension-tail/validation-intent.json
        extension-tail/reconstruct/results.json extension-tail/extend/results.json
        extension-tail/validation/results.json
        extension-tail/cells.csv extension-tail/finish-events.csv extension-tail/paired-recovery.csv
        extension-tail/acg_tail_checkpoints.csv extension-tail/cascade-history.json
        extension-tail/acg_tail_limits_intent.json extension-tail/acg_tail_limits_receipt.json
        extension-tail/acg_tail_limits/results.json
        extension-tail/late-finishes.pdf extension-tail/late-finishes.png
    """,
    ),
]


def checked_paths(paths):
    if len(paths) != len(set(paths)):
        raise ValueError("duplicate archive members")
    for name in paths:
        p = Path(name)
        if (
            p.is_absolute()
            or p.as_posix() != name
            or ".." in p.parts
            or p.parts[0] not in {"docs", "results", "tools", "tests", "LICENSE"}
            or "runs" in p.parts
            or ".cache" in p.parts
        ):
            raise ValueError("unplanned location " + name)
        path = ROOT / name
        if path.resolve() != path or not path.is_file():
            raise ValueError("missing source or symlink " + name)
        special = {"LICENSE", "tools/acg_sharing_explorer.html", "tools/acg_segments_explorer.html"}
        if name not in special and p.suffix not in {
            ".md",
            ".tex",
            ".js",
            ".mjs",
            ".py",
            ".json",
            ".csv",
            ".pdf",
            ".png",
        }:
            raise ValueError("unexpected file type " + name)
        yield name


def inspect(name, content):
    """Check reduced data for private fields, long payloads and accidental local paths."""
    if b"/usr1/" + b"home/" in content or b"mailto:" + b"info@" in content:
        raise ValueError("possible private path or contact details in " + name)
    if name.endswith(".html"):
        marker = b"__CASES__" if name.endswith("/acg_sharing_explorer.html") else b"__BLOCK_DATA__"
        if content.count(marker) != 1 or any(t in content for t in (b"http:", b"https:", b"fetch(", b"WebSocket")):
            raise ValueError("expected the offline template without embedded study data " + name)
    if name.endswith((".csv", ".json")):
        if re.search(rb"[a-zA-Z0-9+/=_-]{512,}", content):
            raise ValueError("oversize encoded field in " + name)
    if not name.endswith(".json"):
        return

    def guard(items):
        d = dict(items)
        if len(d) != len(items):
            raise ValueError("duplicate key in " + name)
        if "heap_bytes" in d:
            # The earlier memory diagnostic reports the two allocation sizes as byte counts.
            sizes = d["heap_bytes"]
            if not (
                name == RES + "/memory-probe/results.json"
                and isinstance(sizes, list)
                and len(sizes) == 2
                and all(type(n) is int and n > 65536 and n % 65536 == 0 for n in sizes)
            ):
                raise ValueError("unexpected memory measurement in " + name)
        if set(d) & {
            "recording",
            "recordings",
            "keys",
            "trackData",
            "input_bytes",
            "control_bytes",
            "tape",
        }:
            raise ValueError("private field in " + name)
        return d

    def inspect_lists(entry):
        if isinstance(entry, list):
            if len(entry) > 256 and all(type(n) is int and 0 <= n <= 255 for n in entry):
                raise ValueError("possible unreduced controls or memory in " + name)
            for item in entry:
                inspect_lists(item)
        if isinstance(entry, dict):
            for v in entry.values():
                inspect_lists(v)

    inspect_lists(json.loads(content, object_pairs_hook=guard))
