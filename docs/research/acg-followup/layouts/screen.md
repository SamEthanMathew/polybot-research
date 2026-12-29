# Declining to search on the additional panel

[Design and prior observations](../layouts/screen-plan.md). The plan and flags preceded this panel's recovery attempts. All nine layouts had prior exposure.

After eight borrowed seconds, 97 of 108 assignments reached a decision.
11 outcomes incurred no search charge and are kept unchanged. Lag would have
skipped 57 searches, losing 0 of 16 finishes and
saving 15.73% of all steps. Across all 432
assignments it would save 1.30%.
No zero in these data establishes a safe rule for another search.

| Play (s) | Rule | N | At | Fin | Stop | Lost | Wins | ms | Steps | Saved |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Own 3 | Lag | 108 | 108 | 100 | 0 | 0 | 0 | 0 | 0.00 | 0.00 |
| Own 3 | Score | 108 | 108 | 100 | 0 | 0 | 0 | 0 | 0.00 | 0.00 |
| Own 3 | Rank | 108 | 108 | 100 | 0 | 0 | 0 | 0 | 0.00 | 0.00 |
| Own 8 | Lag | 108 | 108 | 103 | 0 | 0 | 0 | 0 | 0.00 | 0.00 |
| Own 8 | Score | 108 | 108 | 103 | 0 | 0 | 0 | 0 | 0.00 | 0.00 |
| Own 8 | Rank | 108 | 108 | 103 | 0 | 0 | 0 | 0 | 0.00 | 0.00 |
| Borrowed 3 | Lag | 108 | 108 | 61 | 1 | 0 | 0 | 0 | 0.27 | 0.03 |
| Borrowed 3 | Score | 108 | 108 | 61 | 1 | 0 | 0 | 0 | 0.27 | 0.03 |
| Borrowed 3 | Rank | 108 | 108 | 61 | 1 | 0 | 0 | 0 | 0.27 | 0.03 |
| Borrowed 8 | Lag | 108 | 97 | 16 | 57 | 0 | 0 | 0 | 34.25 | 15.73 |
| Borrowed 8 | Score | 108 | 97 | 16 | 75 | 0 | 0 | 0 | 62.86 | 28.88 |
| Borrowed 8 | Rank | 108 | 97 | 16 | 57 | 0 | 0 | 0 | 34.25 | 15.73 |
| All | Lag | 432 | 421 | 280 | 58 | 0 | 0 | 0 | 34.52 | 1.30 |
| All | Score | 432 | 421 | 280 | 76 | 0 | 0 | 0 | 63.13 | 2.37 |
| All | Rank | 432 | 421 | 280 | 58 | 0 | 0 | 0 | 34.52 | 1.30 |

At counts reached decisions. Fin is the original finish count and Stop is
the number denied at handoff. Lost gives skipped finishes, Wins counts the skipped
improvements on the starting lap, and ms sums their positive gain. Steps are millions
avoided. Saved is the percentage of the complete measured pass cost including
reference, prefix and fixed playback. Neither reaching the handoff nor building
the guide traces is free. Only decision work can be saved here. We use logged
calls without estimating wall time, scoring overhead, simulator setup, acquisition
or verification.

At a reached handoff match the nearest starting position in a ±4 s window.
Lag declines when elapsed time minus matched time exceeds 300 ms.
Score adds the usual nonnegative penalties before applying the same threshold.
The 300 ms allowance is fixed in the task. Neither test accounts for future
catch-up. The nearest position may describe a different section of the course.

## Eight borrowed seconds by layout

| Track | N | At | Fin | Lag | Lost | Saved | Score | Lost | Saved | Rank | Lost | Saved |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D2 | 16 | 16 | 0 | 3 | 0 | 3.30 | 16 | 0 | 93.49 | 3 | 0 | 3.30 |
| D4 | 14 | 7 | 0 | 6 | 0 | 79.88 | 7 | 0 | 93.20 | 6 | 0 | 79.88 |
| D5 | 12 | 12 | 2 | 7 | 0 | 7.77 | 10 | 0 | 19.54 | 7 | 0 | 7.77 |
| S1 | 6 | 6 | 0 | 6 | 0 | 82.05 | 6 | 0 | 82.05 | 6 | 0 | 82.05 |
| S2 | 16 | 16 | 0 | 16 | 0 | 5.69 | 16 | 0 | 5.69 | 16 | 0 | 5.69 |
| S3 | 14 | 11 | 1 | 9 | 0 | 50.72 | 10 | 0 | 65.45 | 9 | 0 | 50.72 |
| S6 | 2 | 1 | 0 | 1 | 0 | 27.61 | 1 | 0 | 27.61 | 1 | 0 | 27.61 |
| W2 | 16 | 16 | 10 | 3 | 0 | 5.89 | 3 | 0 | 5.89 | 3 | 0 | 5.89 |
| W4 | 12 | 12 | 3 | 6 | 0 | 7.21 | 6 | 0 | 7.21 | 6 | 0 | 7.21 |

Score denied 18 more than Lag, of which
0 finished and 0 improved the starting lap.
The full Score screen would have skipped 75 searches. A different
rejection rate complicates a direct performance comparison.

Rank selects the 57 highest scores for rejection with counts fixed
to match Lag separately for each track and condition. This batch comparison requires
other assignments' handoff scores. It is unavailable as a stand-alone online rule.
There were 0 cases tied across the ranking boundary,
0 with lag exactly 300 ms, 0 with score exactly
300 ms, and 4 matched at a ±4 s boundary. The ledgers
cannot identify ties among closest positions.

| Set | N | Actions | Finishes | Wins | Decision steps |
| --- | ---: | ---: | ---: | ---: | ---: |
| Both | 57 | 13 | 0 | 0 | 34250479 |
| Lag alone | 0 | 0 | 0 | 0 | 0 |
| Rank alone | 0 | 0 | 0 | 0 | 0 |
| Neither | 51 | 32 | 16 | 0 | 174909627 |

The entries are the four rejection sets for Lag and Rank. Actions counts attempts
that committed a new action. Decision steps give the recorded work after
handoff in that set. Neither includes 11 assignments without a new decision.

## Dependence on the guide after eight borrowed seconds

| Deny | N | CP differs | Known | Standard | Once | Either after failure | Chosen | Chosen after failure |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Lag | 57 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| Score | 75 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| Rank | 57 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| Extra | 18 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

For each rejection set CP differs counts comparisons where the nearest starting
position had different checkpoint progress. Known counts input histories identical
through handoff to any of the three verified laps. Standard and Once count
completions using those guides. Either after failure counts cases of starting-guide
failure with at least one such success, an upper bound using future knowledge.
Chosen refers to the pre-recorded one-pass selection, also shown on starting-guide failures.
Extra is the additional rejection set under Score compared with Lag.
A change in reference alters the proposed inputs, alignment and scoring.
With Lag, omitting the two extra guide traces from the denominator would give
16.10% savings. This is a sensitivity calculation.

[Case data](../../../../results/research/acg-followup/layouts/screen.csv)
and [all counts by track, receiver and condition](../../../../results/research/acg-followup/layouts/screen.json)
include the early exits and the complete stop breakdown. Rates for empty strata are undefined.
