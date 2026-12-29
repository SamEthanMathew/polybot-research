# Offline evidence for the ACG manuscript

All times are in milliseconds. Positive differences favour the tested method. Every comparison
uses **reference final time minus tested final time**. A zero counts as a tie.

## Reproduce the tables

From the repository root, run these checks with Python 3.11+ and NumPy. The reference environment
used Python 3.12.3 and NumPy 2.5.4. The tests also use pytest.

```bash
python tools/acg_evidence.py --check
python tools/acg_evidence.py --runs results/research/acg2027/runs.csv --check
python -m pytest -q tests/test_acg_evidence.py
```

The first command requires the full project snapshot. It extracts the outcomes, validates them against the
original scores and checks all five tables byte for byte. The second starts from the 300 rows
of [runs.csv](runs.csv) alone and works in the replication ZIP. For a standalone copy of the script and CSVs, use
`python acg_evidence.py --runs runs.csv --out . --check`. Omit `--check` to write the CSVs.
The script uses stored replay outcomes. It does not run the simulator or need game files.

## What each file counts

| File | Unit | How to read it |
| --- | --- | --- |
| [runs.csv](runs.csv) | 300 distinct searches | Keyed by cohort, track, seed and arm. The run column locates each original report or audit entry. |
| [pairs.csv](pairs.csv) | 255 uses of a pair | Join to runs by cohort, track, seed and each arm. Shared controls recur. |
| [comparisons.csv](comparisons.csv) | 11 contrasts | The decision column preserves the original rules. Empty cells mean inapplicable. |
| [tracks.csv](tracks.csv) | 50 contrast and track combinations | `omit_*` columns summarize the remaining tracks after excluding the named track. |
| [repeats.csv](repeats.csv) | Two tracks with five repeated pulse seeds each | `sd_ms` is the sample SD of paired time changes divided by √2, assuming independent equal-variance repeats. |

The `human` cohort starts from the 49,815 ms Summer 5 leaderboard lap. This historical label
specifies the source. Whether the inputs were played manually is unknown. The two Summer 5
starts [share the first 31,570 ticks of inputs](../acg-audit/start_overlap.json). The ten-pair extension
reused both arms for seeds 2–6 and M1 for 8–12. Only five A0 outcomes were new. The declared
secondary check on 8–12 gives five wins and a median of 38 ms [33, 62]. Pilot runs stay outside
this analysis. The known cohort uses seeds 2–6 and slower [PolyTAS](https://github.com/nickita-khylkouski/polytrack-tas/tree/439b8e2900706a1cf65c934ca7898828f819648d) starts. The
20 A2 M1 results on the four additional tracks recur in S1. The same 25 pulse outcomes enter
S1, its ablation and S2. The mechanism cohort uses seeds 7–11 on the same five tracks. Several
contrasts reuse its arms. The repeat cohort adds ten reruns of S1 pulse seeds, excluded from
all superiority comparisons. Five repeat times agree exactly. These fixed-seed reruns measure
search variability under parallel execution. Replaying a saved recording is a separate check.

The PolyTAS target is a frozen demonstrated time. Use `verified_gain_ms / (base_ms - target_ms)`
for the fraction recovered, allowing values above one. The human target field is blank.
A0 counts finished candidates. M1 and G1 count finished passes. Score calls include terminal
and invalid candidates, so fallback calls divided by score calls describe the fraction of all calls.

## Original decisions and uncertainty

The [decision record](decisions.md) traces the experimental rules back to the project log.
Each gate requires a positive paired median. The human comparison requires ≥8 wins in 10 and
raw p < .05. A2 requires ≥4 wins in 5 on at least three of four tracks, with a positive median
on each passing track. Only Desert 1 passed. All pooled A2 statistics are descriptive. S1,
ablation and S2 each require ≥15 wins in 25 and raw p < .05. F1 and F2 use the same win threshold
and instead require Holm-adjusted p < .05, separately over three and two tests. Single-reference
versus standard scoring is descriptive. Failing a superiority test leaves equivalence unresolved.

- Intervals use the archived percentile bootstrap of the pooled median, including ties, with
  10,000 resamples and NumPy's default generator reset to seed zero for each comparison.
  These intervals describe a fixed panel of pairs. They cannot quantify variation across new tracks.
- `declared_p` reproduces the archived two-sided signed-rank calculation. It drops zeros,
  uses average ranks and evaluates the smaller rank sum rounded up under the untied distribution.
  `tied_p` counts the exact two-sided tail under independent sign flips using doubled midranks.
  Both calculations assume sign symmetry. `holm_p` and `tied_holm_p` apply the declared family
  adjustments. Switching to tied ranks leaves every decision unchanged.
- `track_p` flips the signs of whole track means and counts absolute sums at least as large as
  observed. With five nonzero means the smallest two-sided value is 2/32. The four A2 tracks
  have just 16 sign assignments. `omit_p` and `omit_tied_p` are unadjusted signed-rank checks.

## Exploratory sensitivity to pairing

Parallel searches can end differently at a fixed seed. To remove reliance on a particular
matching, the script uses blocks of five runs per arm per track. Summer 5 human runs form two
blocks, one per seed campaign. `superiority` averages the fraction of all 25 within-block
cross-arm comparisons won, assigning half credit to ties. `min_wins` and `max_wins` sum the
strict-win bounds over all 120 one-to-one matchings in each block. These are descriptive bounds.

`perm_p` is a two-sided label-permutation sensitivity check for the **mean** difference.
It assumes exchangeability within each block and independent label permutations across blocks.
The script combines the integer sum distributions for all 252 assignments per block, retaining
multiplicities. It counts absolute differences at least as large as observed. `perm_holm_p`
uses the same F1 and F2 families. Neither worker scheduling nor the reuse of earlier controls
guarantees exchangeability. These checks do not change the original gates.

## Evidence coverage

The project snapshot extractor checks base and target times against track fidelity files, verifies the 140 human
and known reports, and compares 100 of those outcomes with the S1 and S2 evaluator audits.
Fifteen early reports have SHA-256 entries in a retrospective [manifest](../summer-5/paper/manifest.json).
Later reports include provenance. The complete [mechanism audit](../mech/eval/audit.csv) and
[score](../mech/eval/score.json) supply the 160 mechanism and repeat outcomes. The 3 December
snapshot permits additional report checks for 122 of them. For the other 38 the CSV gives the
seed in the filename and records the base, ticks, replay time and verification result.
The later [source audit](../acg-audit/reports.csv) validated all 300 original reports in the
author's private working tree, including the 38 later results, and records the report, settings
and final input digests. Two revisions occur in the mechanism cohort. They use the same search code.

Nominal budgets scale with the base time, at three billion ticks per 49,815 ms rounded to
ten million ticks. Actual ticks reached or exceeded the nominal budget by at most 0.843%.
All available JSON histories record their final gain by the nominal budget. The table retains
actual ticks and elapsed seconds. Machine load varied, so wall times are not a speed benchmark.
