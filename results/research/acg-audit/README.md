# Replay, intervention and accounting data

These records accompany the [300-job comparison](../acg2027/README.md) for *When Can Search Reuse a Fast Racing Replay?* Work from the project root or the root of `replication.zip`. The latter contains selected results and programs and preserves their original paths. The full research log and the original game reports are outside that package.

The historical identifier `human` refers to the leaderboard source. The driving method is unknown. The **two Summer 5 starts share exactly 31,570 one-millisecond inputs**. Both reach checkpoint five at 26,441 ms with the same input prefix, then finish at different times. The grid therefore has 173 combinations of prefix and starting lap and 172 distinct sequences of prefix bytes. The 164 changed forward prefixes, including 161 with a lead, are each distinct even if the identity of the starting lap is ignored.

## Check the paper without the game

```bash
python tools/acg_verify.py --complete --strict
python -m pytest -q tests/test_acg_evidence.py tests/test_acg_diagnostics.py
```

The first command validates the comparison CSVs, recomputes the diagnostic summaries in a temporary directory, checks the numerical results, then rebuilds the editable tables and both vector figures. Use `--complete` without `--strict` on a different plotting stack. `sha256sum --check SHA256SUMS` also checks archive integrity from the extracted root.

To work through each stage, give it a scratch output directory. Programs read the frozen inputs at their original paths. The defaults for output directories overwrite derived files. In particular, avoid `--extract` without the original game archive.

```bash
python tools/acg_evidence.py --runs results/research/acg2027/runs.csv --out build/search
python tools/acg_audit.py --out build/diagnostics
python tools/acg_passes.py --out build/diagnostics
python tools/acg_robustness.py --out build/diagnostics
python tools/acg_tables.py --out build/tables
python tools/acg_figures.py --out build/figures
```

## Reading the files

All game clocks use milliseconds, with one simulator step per millisecond. A smaller time is better. A gain is the reference time minus the tested time. Worker cost in ticks sums the simulation steps across workers and candidates. It can be many times the lap duration. A blank or null outcome for an attempted lap indicates no finish under the stated stopping rule. Missing rank statistics indicate a lack of accepted edits. Neither is a zero.

| Files | Unit and meaning |
|---|---|
| [replay.json](replay.json) | Offline replay evidence from PolyTrack 0.6.3, including runtime version, SHA-256 game and track digests, the TAS revision, crossings and finish ticks. All 50 leaderboard recordings were checked. Only the base and the count are retained here. Also covers all 37 TAS recordings and 300 final search outputs. |
| [start_overlap.json](start_overlap.json) | Common prefix lengths between each TAS start and its faster target and between the two Summer 5 starts. Digests cover the common prefix and each input sequence extended by one tick. Original key streams are excluded. |
| [reports.csv](reports.csv), [parameters.json](parameters.json) | For all 300 main jobs, the SHA-256 digests of the original report, its final input string in UTF-8 and its settings. `params_sha256` joins each row to the original settings object with keys sorted and compact JSON separators. `source` traces the revision and settings to a report or to the [retrospective manifest](../summer-5/paper/manifest.json). The original input strings remain private. |
| [updates.csv](updates.csv) | Each starting incumbent and strict improvement. Join `run` to [runs.csv](../acg2027/runs.csv). The event has its elapsed wall seconds, tick count, time in ms and, for A0 updates, start of the edit window. |
| [probe_counts.csv](probe_counts.csv), [probe_cost.csv](probe_cost.csv) | Counts by lap profile, continuation rule and grid point. The 64 sampled windows per cell are restricted to changed inputs. `finishes` includes ties. `close` counts finishes within 20 ms of the base, including ties. Costs, seeds and revision are recorded once per profile. |
| [profiles.csv](profiles.csv), [ranking.csv](ranking.csv), [placement.csv](placement.csv), [quality.json](quality.json) | Open-loop totals, remaining time at the first qualifying forward average (nine threshold and duration choices), event AUCs, exact discrete placement sensitivity and the fixed 18-lap rank check. The principal survival score is `(finishes - tied) / changed`. The original AUC weights are computed separately from the exact placement check. |
| [suffix.json](suffix.json), [suffix_unpruned.json](suffix_unpruned.json) | Two cuts on all 300 outputs and six starts. Each of 612 rows holds a prefix fixed, then tries original keys and position alignment. The second file removes the intermediate checkpoint cutoff. Both stop 2 s after the starting time. |
| [suffix_counts.csv](suffix_counts.csv), [suffix_unpruned_counts.csv](suffix_unpruned_counts.csv), [prefix_summary.csv](prefix_summary.csv) | Counts by cut, start, method and inclusion rule. Groups overlap. `won` beats the original base, `kept` matches or beats the output, and a miss stays in the denominator. Prefix counts separate repeated outputs from distinct inputs. |
| [offsets.json](offsets.json), [offset_cases.csv](offset_cases.csv), [offset_counts.csv](offset_counts.csv) | Each distinct checkpoint prefix gets the entire offset grid from −200 through +200 ms. Index 200 is zero. Derived rows include the nested ±100 ms grid and zero alone. `output` retains each search outcome, `unique` keeps the largest original gain per distinct prefix. `finish`, `gain` and `full` count cases with at least one qualifying offset. `finishes` and `improved` count individual trials. |
| [offset_finishes.csv](offset_finishes.csv) | Every finish on the full grid. Of 14 finishes, six are intact starts, five are fixed-editor cases, and three come from forward search. The only forward gain is 29 of 91 ms on Desert 1 with a +20 ms shift. `absolute_clock` marks the offset that restores input at the current elapsed time. |
| [offset_replay.json](offset_replay.json) | A separate replay of the same grid using a new car and complete input array per trial. The [check plan](../../../docs/paper/acg2027/offset-replay-plan.md) targets potential false failures after snapshot restoration. All 14 finishes and 69,359 failures matched. Direct replay required 2,608,940,233 simulation steps. The saved-state screening used 1,337,926,222 suffix steps. These are two checks of one set of observations. |
| [matches.json](matches.json) | Scores on the checkpoint cases from [the retrospective match study](../../../docs/paper/acg2027/match-plan.md), including the final accepted pass's reference times and the raw report hashes. The lower score is better. The trace index is zero-based and the stored elapsed time `u` is one greater. |
| [match_cases.csv](match_cases.csv), [match_counts.csv](match_counts.csv) | Each row of the cases file fixes a start, crossing time and retained inputs. `tracking_ms` is the tracking score plus the duration of the reference. `favourable` counts matches with Single cost below the starting time. `finish_ms` is the actual outcome when resuming that row’s controls. `best_grid_ms` uses any of the 401 timings. `on_start` counts outputs produced using the original starting reference and `one_update` counts those with only one accepted improvement. Counts in each subset include a distinct prefix once if at least one such output used it. |
| [initial.csv](initial.csv), [pass_updates.csv](pass_updates.csv) | 3,200 first passes from 16 workers in each of 200 jobs. The second file counts passes beating their possibly outdated starting lap and subsequent coordinator acceptances per job. |
| [initial_best.csv](initial_best.csv), [by_run.csv](by_run.csv), [pass_summary.csv](pass_summary.csv) | Best initial gain among workers, including retention of the base, per-run progress and grouped totals. Seeds 2–6 cover two methods, 7–11 cover six. Single and Multi have identical memory initially. |
| [first_replay.json](first_replay.json), [first_replay_summary.csv](first_replay_summary.csv) | Deterministic reconstructions of Standard and Single in the 400 fresh worker pairs. The recorded CPU and wall costs are diagnostics of these reconstructions. `identical` counts completed passes with unchanged input. |
| [seed_blocks.csv](seed_blocks.csv), [wall_runs.csv](wall_runs.csv), [wall_effects.csv](wall_effects.csv), [tick_margin.csv](tick_margin.csv) | Whole-seed sign changes for the fresh contrasts, common elapsed-time cutoffs within track, and conservative truncation by one outstanding segment per worker. The primary budget is in simulator ticks. |
| [calibration.jsonl](calibration.jsonl) | Per-track proposal calibration. The historical development scores in the sibling `summer-5` directory support the additional negative results. |
| [development.json](development.json) | Separate full replays of 30 development outputs from the Summer 5 leaderboard start. The verifier joins them with the existing ten M1 controls and original scores. These 30 extra jobs used 90,224,445,234 ticks and 37.59 summed job-hours. They are excluded from the main comparison and the 612 continuation cases. |

The additional arms are the small-edit A0 retuning (`e2-small`, seeds 2–6), a state-conditioned ranker (`m1-pi`, 8–12), a sensitivity allocation (`m1-sigma`, 2–6 and 8–12) and a line archive (`m1-b`, 2–6 and 8–12). For the retuning, M1 is the tested method. For the other three contrasts, M1 is the reference. Five early ranker jobs have retrospective manifest hashes. The other 25 carry provenance in the reports.

### Continuation example

In `suffix.json` select `id = mech/bench/summer-5/g1-pulse-tube-seed11.json` and `cut = checkpoint`. `at` is the output crossing. `resume` is the base crossing. Their difference `resume − at` is the lead. `fixed` restarts keys from `resume`. `aligned` chooses keys by position. Compare `base` with `final` or with either replacement time. The same prefixes appear at the half-time cut under a different rule. See the [replacement plan](../../../docs/paper/acg2027/suffix-plan.md), [offset plan](../../../docs/paper/acg2027/offset-plan.md) and [first-pass plan](../../../docs/paper/acg2027/pass-plan.md) for selection, positive controls and stopping rules. These are exploratory, post-study tests. They leave all original decisions fixed.

### Reconstructing the first pass

The 400 paired streams on the five TAS starts yielded 800 outcomes. All 545 finishes matched the logged ticks in a new pass, replayed from tick zero and passed the game's offline verification. All 255 failures matched. Standard finished 360 times and Single 185. Of Standard’s 111 ties, 108 used exactly the starting inputs through the finish. All 70 ties on Winter 5 did so. The sole Single tie had changed inputs. Single and Multi have the same initial memory and agree on every logged first pass. Only Standard and Single were reconstructed.

| Score | Passes | Ticks | Process CPU hours | Summed elapsed hours |
|---|---:|---:|---:|---:|
| Standard | 400 | 6,160,094,186 | 36.04 | 35.98 |
| Single | 400 | 6,023,121,096 | 35.27 | 35.21 |
| Both | 800 | 12,183,215,282 | 71.31 | 71.19 |

Times cover reference construction and the pass itself. Loading the game and verifying the resulting controls fall outside these diagnostic times. Order alternated by seed and worker. Each pair ran in a separate Node.js process on a shared machine. These are measurements of the reconstruction. They cannot recover the execution time of an original pass under asynchronous search. The first-pass comparison has equal counts, and stopping changes the cost. It remains separate from the matched budgets of the 300 main searches.

## Repeating private simulation checks

The checks above validate numerical consistency. Replaying actual inputs also requires lawfully obtained local engine and track files in `.cache/polytrack/0.6.3`, the original `runs/tas`, human and optimiser records, and Node.js 24.11.1. The private source tree and its project-specific paths are required. Game code, player inputs and private logs are excluded from the replication ZIP. The audit uses the offline game verifier. Browser equivalence and online validity are outside its scope. No automated runs may be uploaded to a leaderboard.

On an intact private working copy use the following order. Run on a separate copy to preserve the archived evidence. Replay durations and hardware metadata will depend on the host.

```bash
node tools/polysim/acg_audit.mjs
python tools/acg_audit.py --extract --skip-suffix
node tools/polysim/acg_development.mjs
node tools/polysim/acg_starts.mjs
node tools/polysim/diagnostics/calibrate_colored.mjs 0.43 > results/research/acg-audit/calibration.jsonl
node tools/polysim/acg_suffix.mjs
node tools/polysim/acg_suffix.mjs --unpruned
python tools/acg_audit.py
python tools/acg_passes.py --extract --replay --jobs 10
node tools/polysim/acg_offsets.mjs
node tools/polysim/acg_offset_replay.mjs 5
node tools/polysim/acg_match.mjs
python tools/acg_robustness.py
python tools/acg_verify.py --complete --strict
```

The first command checks all recordings from frame zero and writes a local manifest. The offset check uses a state snapshot for screening and replays every finisher from frame zero. The first-pass and offset checks retain a local cache under `runs/research/acg2027` to resume interrupted computations. Use a clean cache to repeat the simulation independently. The analysis preserves initial failures, duplicate prefixes, ties, seed dependence and failed decision rules.
