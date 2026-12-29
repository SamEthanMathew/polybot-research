# Declining to search on the original panel

[Design and prior observations](../layouts/screen-plan.md). The test was suggested by these known outcomes. This panel is a retrospective description.

After eight borrowed seconds, 238 of 244 assignments reached a decision.
6 outcomes incurred no search charge and are kept unchanged. Lag would have
skipped 158 searches, losing 0 of 23 finishes and
saving 16.28% of all steps. Across all 976
assignments it would save 1.13%.
No zero in these data establishes a safe rule for another search.

| Play (s) | Rule | N | At | Fin | Stop | Lost | Wins | ms | Steps | Saved |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Own 3 | Lag | 244 | 244 | 211 | 0 | 0 | 0 | 0 | 0.00 | 0.00 |
| Own 3 | Score | 244 | 244 | 211 | 0 | 0 | 0 | 0 | 0.00 | 0.00 |
| Own 3 | Rank | 244 | 244 | 211 | 0 | 0 | 0 | 0 | 0.00 | 0.00 |
| Own 8 | Lag | 244 | 244 | 220 | 0 | 0 | 0 | 0 | 0.00 | 0.00 |
| Own 8 | Score | 244 | 244 | 220 | 0 | 0 | 0 | 0 | 0.00 | 0.00 |
| Own 8 | Rank | 244 | 244 | 220 | 0 | 0 | 0 | 0 | 0.00 | 0.00 |
| Borrowed 3 | Lag | 244 | 244 | 137 | 3 | 0 | 0 | 0 | 8.16 | 0.26 |
| Borrowed 3 | Score | 244 | 244 | 137 | 21 | 0 | 0 | 0 | 93.08 | 2.98 |
| Borrowed 3 | Rank | 244 | 244 | 137 | 3 | 0 | 0 | 0 | 8.16 | 0.26 |
| Borrowed 8 | Lag | 244 | 238 | 23 | 158 | 0 | 0 | 0 | 110.75 | 16.28 |
| Borrowed 8 | Score | 244 | 238 | 23 | 192 | 5 | 0 | 0 | 271.65 | 39.93 |
| Borrowed 8 | Rank | 244 | 238 | 23 | 158 | 0 | 0 | 0 | 103.85 | 15.27 |
| All | Lag | 976 | 970 | 591 | 161 | 0 | 0 | 0 | 118.91 | 1.13 |
| All | Score | 976 | 970 | 591 | 213 | 5 | 0 | 0 | 364.73 | 3.45 |
| All | Rank | 976 | 970 | 591 | 161 | 0 | 0 | 0 | 112.02 | 1.06 |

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
| D1 | 60 | 60 | 7 | 49 | 0 | 48.22 | 56 | 3 | 78.67 | 49 | 0 | 43.71 |
| S5 | 76 | 75 | 3 | 45 | 0 | 6.73 | 57 | 0 | 19.40 | 45 | 0 | 6.73 |
| S7 | 48 | 48 | 12 | 12 | 0 | 1.67 | 25 | 1 | 28.51 | 12 | 0 | 1.67 |
| W3 | 46 | 41 | 0 | 41 | 0 | 88.78 | 41 | 0 | 88.78 | 41 | 0 | 88.78 |
| W5 | 14 | 14 | 1 | 11 | 0 | 21.32 | 13 | 1 | 72.17 | 11 | 0 | 21.32 |

Score denied 34 more than Lag, of which
5 finished and 0 improved the starting lap.
The full Score screen would have skipped 192 searches. A different
rejection rate complicates a direct performance comparison.

Rank selects the 158 highest scores for rejection with counts fixed
to match Lag separately for each track and condition. This batch comparison requires
other assignments' handoff scores. It is unavailable as a stand-alone online rule.
There were 0 cases tied across the ranking boundary,
0 with lag exactly 300 ms, 0 with score exactly
300 ms, and 23 matched at a ±4 s boundary. The ledgers
cannot identify ties among closest positions.

| Set | N | Actions | Finishes | Wins | Decision steps |
| --- | ---: | ---: | ---: | ---: | ---: |
| Both | 152 | 13 | 0 | 0 | 76333059 |
| Lag alone | 6 | 6 | 0 | 0 | 34414299 |
| Rank alone | 6 | 5 | 0 | 0 | 27519314 |
| Neither | 80 | 74 | 23 | 0 | 531211876 |

The entries are the four rejection sets for Lag and Rank. Actions counts attempts
that committed a new action. Decision steps give the recorded work after
handoff in that set. Neither includes 6 assignments without a new decision.

[Case data](../../../../results/research/acg-followup/transitions/screen.csv)
and [all counts by track, receiver and condition](../../../../results/research/acg-followup/transitions/screen.json)
include the early exits and the complete stop breakdown. Rates for empty strata are undefined.
