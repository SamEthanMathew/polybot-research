# Experiments on replay reuse and tracking penalties

This directory holds the numerical records for the follow-up in *When Can Search Reuse a Fast Racing Replay?* The two parts answer different questions. The [protocol](../../../docs/paper/acg2027/extension/protocol.md) was fixed locally before simulation. It records the original evidence available, the conditions to proceed and the sole test on the additional tracks. The [checks](../../../docs/paper/acg2027/extension/checks.md) include the rejected implementation launch.

## Recalculate

Run these commands from the project root or the root of the numerical archive with the supplied Python requirements installed.

```bash
python tools/acg_penalty_analysis.py --dev-only
python tools/acg_split_analysis.py
python tools/acg_time_analysis.py
python tools/acg_weight_analysis.py
python tools/acg_progress_analysis.py
python tools/acg_penalty_tables.py --dev-only
python tools/acg_progress_figure.py
python tools/acg_results_report.py --snapshot
python tools/acg_score_explorer.py --snapshot
python -m pytest -q tests/test_acg*.py
node --test tests/test_acg*.mjs
```

Each Python program rebuilds its results in memory and compares them byte for byte. Use `--write` on the program that produces the target file to regenerate it. Plot and report checks expect the pinned rendering environment. The numerical analyses also work without plotting libraries. The archive contains no assets or private controls required to simulate a lap. The tests use synthetic examples and frozen metadata. The [game-side source](../../../tools/polysim/acg_penalty.mjs) and [shorter planner](../../../tools/polysim/acg_transfer.mjs) allow review of how the observations were generated. The JavaScript tests need Node.js, tested on 24.11.1.

## First passes

- [development.json](development.json) holds all 800 new first passes. The key is `track, seed, worker, scheme`. There are 400 Relaxed passes, 200 Once passes and 200 fresh Standard reconstructions. The original [800 reconstructed controls](../acg-audit/first_replay.json) supply one Standard and one Single for each of 400 track and stream combinations. The 80 worker streams recur on each track. Do not count a repeated Standard observation as a new sample. The [gate](gate.json) records the full validation and the rule to proceed.
- [development_pairs.csv](development_pairs.csv) aligns every stream. A blank time is a failure for an attempted arm. Only workers 0–7 have the extra `repeat` (fresh Standard) and `once` observations. `continuous_ms` and `isolated_ms` subtract the comparator's retained time from Standard's, in milliseconds. Positive values favour the penalty intervention. `same_as_single` means that ranking every pool on this Relaxed path under Single selects the same segment bytes.
- [development_summary.json](development_summary.json) gives all-stream and split-only summaries, by track and by seed. `continuous` contrasts Relaxed and the original Standard. `isolated` contrasts Once and the repeated Standard. `comparison_to_single` compares Relaxed to Single. `repeated_vs_once` compares Relaxed to Once on workers 0–7. Count all attempted passes, including ones with no effective disagreement. A failure, a slower finish or a tie saves zero milliseconds. `tied` counts equal-time finishes and `identical` counts those with no changed input. W/T/L compares retained times and thus includes mutual failures as ties. `equal_track_mean_ms` weights starts equally, among represented starts in a split-only summary. The median and count totals describe the streams. Bootstrap columns resample the five seed labels together over all five tracks and are descriptive.
- For a decision, `s` is the start tick of the segment. `draws` is the cumulative count of random draws. `gated` counts valid unfinished candidates qualifying under the common match. In `winners` and `choices` the order is Standard, Relaxed, Single, drop only distance, drop only heading. A winner is a candidate index from 0 to 128. A choice is the smallest candidate index with the winning segment bytes. Index −1 means no finite candidate. Equal invalid selections are agreements. `first_split` is a time in ms and may be zero. Null means no split. The observer takes cumulative digests over ordered states, scores, proposed byte sequences, decisions and draw counts.
- `shadow` rescored pools along Relaxed only. `first` means the first disagreement per split stream. Counts for each alternate score describe which of the two segment inputs or a different input it would choose. Under `first_relaxed_choice_reproduced_by`, `distance_only` means dropping distance alone reproduced the joint choice and dropping heading alone did not. The definition is symmetric for `heading_only`. These local choices have no individual lap-time estimate. Post-split pools are determined by the Relaxed trajectory.
- `ticks` charges reference construction, simulation and commitment. Wall time is in milliseconds and process CPU time in microseconds. First-pass timing covers the search with the observer and excludes final validation. The archived controls used different instrumentation. Compare pass counts or steps for this part. Do not interpret raw CPU differences as speedups.

## First different commitment

The [follow-up plan](../../../docs/paper/acg2027/extension/split-plan.md) was written after seeing the first-pass results. The fields under `agreement` in the development summary compare Single and Relaxed on three different definitions of agreement. The `transitions` counts describe observed outcomes, indexed by the comparator's class on the outside and the intervention's on the inside. These cross-tabulations are exploratory.

The [first-split reconstructions](splits.json) include a pair of scores for each of the 129 candidates, in generation order. The two columns are Standard and Relaxed. Nonfinite entries are null. Three additional endpoint records identify the unedited candidate and the winners under Standard and Relaxed, in that order. A reference match is at the end of a rollout. The two selected segments are also replayed directly to the earlier commitment point without saved states. See the [per-stream quantities](split_cases.csv) and [summaries](split_summary.json).

- `at_ms` marks the beginning of the disputed segment. `position_gap_m`, `speed_gap_mps` and `heading_gap_deg` compare the cars after committing the segment one second later. `changed_ticks` counts differing control bytes in that segment.
- All scoring terms refer to the rollout ending four seconds after `at_ms`. `standard_disadvantage_of_b_ms` measures how far the Relaxed winner ranks behind Standard's choice under Standard. `relaxed_advantage_of_b_ms` compares the same candidates under Relaxed. Their sum equals the difference in waived penalty. `projection_ms` is minus the Relaxed winner's score against the starting lap. It cannot stand in for time saved at the finish.
- `distance_m` and `heading_deg` measure the Relaxed winner's disagreement with its matched row at the end of the rollout. `standard_distance_m` and `standard_heading_deg` describe Standard's choice. Five-number summaries give the minimum, first quartile, median, third quartile and maximum using linear interpolation. The additional reconstruction steps count toward audit cost only.

## Timing sensitivity

The [timing plan](../../../docs/paper/acg2027/extension/timing-plan.md) was written after seeing the first disputed pools. The [reconstructed time refinements](timing.json) contain one correction and one within-pool action identifier per candidate. A correction is in ms. Subtract it from both candidate scores. Null values identify invalid candidates. An action identifier is the index of the first candidate with identical segment bytes. The [individual results](timing_cases.csv) and [summary](timing_summary.json) distinguish the preferences over the two original candidates from a full reranking. Positive gaps mean the rule still prefers its own original candidate in the pairwise comparison. A pool can have a different winner even when the original two keep their relative order. These scores do not generate any new finish times.

The [weight study](../../../docs/paper/acg2027/extension/weight-plan.md) holds these original pools fixed and reports [individual choices](weight_cases.csv) and [summaries](weight_summary.json). For a weight w from 0 to 1, the score is (1 − w) × Relaxed + w × Standard. We take the minimum of all candidate score lines. Exact rational arithmetic on the stored binary scores preserves ties. Their input classes come from the timing reconstruction.

- `first_change` and `last_change` are the interval boundaries at which the initial Relaxed choice gives way to another input and the final Standard choice begins respectively, increasing w from zero. A zero first boundary is possible when other inputs tie at zero. The array summaries give minimum, first quartile, median, third quartile and maximum. The discrete `at_` columns include actual tie-breaking, even at endpoints.
- `other_choices` counts distinct additional inputs that win on a positive-width interval. A line winning only at a tie point does not count. Duplicate indices for identical inputs are not separate actions. `duplicate_score_conflicts` counts classes where the same inputs have different score lines.
- A rule’s margin in ms is the gap to its best alternative with different input bytes, which can be smaller than the gap to the other rule’s choice. A margin over 1 ms protects that winner against any of the bounded time corrections. A smaller margin need not lead to a change. `one_tick_ahead` concerns the time of the matched row before the speed penalty. All these comparisons are local.

## What happens between a good match and a failed finish?

The [next-checkpoint plan](../../../docs/paper/acg2027/extension/progress-plan.md) takes one representative of each of 161 distinct leading prefixes, plus six unmodified controls. The representative for a shared prefix is fixed in [the original study](../acg-audit/matches.json) and is the first run ID in lexicographic order. The [replays](progress.json) have one row per prefix, with a branch for the successful output, a single match and repeated alignment. All final outcomes were known from earlier experiments.

- In [the three-branch table](progress_cases.csv), `cut_ms` is the time at the selected checkpoint. `next_ms` is the time at the next mandatory checkpoint and `next_lead_ms` is the starting lap's crossing minus that time. Missing means unreached by the stop. The final allowance is two seconds beyond the starting time. No intermediate deadline applies.
- Suffixes 0, 1000 and 3000 index milliseconds after the cut. `match_` reports geometric eligibility and `gain_…_ms` the projected gain for an eligible state. Its blank means no match. `changed_` counts input ticks that differ from the selected output since the cut. `gain_ms` without an offset is the actual gain on finishing.
- The [per-start counts](progress_summary.json) keep the full denominator including misses. A match can reappear later, and the successful output was selected by its result. No calibration or estimate of online prediction accuracy follows. The [offline program](../../../tools/polysim/acg_progress.mjs) charges three replays from tick zero for each prefix plus each reference once. Verification overhead is separate.

## Work in progress as of 17 December

The [late cuts](../../../docs/paper/acg2027/extension/horizon-plan.md), [downstream timing check](../../../docs/paper/acg2027/extension/refined-plan.md) and eleven-track comparison are separate studies. None of their partial outcomes is included in the dated paper, figures or claims. The [prospective protocol](../../../docs/paper/acg2027/extension/protocol.md) gives the short-search analysis rule.

## Scope

All finish times are headless checks. Verification uses the same engine as planning. These files support numerical replication and checks for inconsistencies, independent of the game. Rerunning the simulations requires the locally authorised PolyTrack version, matching tracks and source recordings, which are excluded here. Research permission does not authorise uploading automated runs to a leaderboard. No public release is implied.
