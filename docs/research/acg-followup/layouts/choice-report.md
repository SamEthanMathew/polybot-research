# Choosing a guide at the handoff

[Design](choice-plan.md) · [Independent checks](choice-independent-review.md) · [Crossed guides](report.md)

After eight borrowed seconds the estimated finish rule completed 16 of 108 assignments.
Compared with keeping the starting lap, 16 finished under both policies,
0 under the rule alone, 0 under the starting lap alone and
92 under neither. Against the fastest available lap, the corresponding counts
were 16, 0, 0 and 92.
The two selection rules gave different recommendations at 10
of 97 reached decisions. Their difference measures the added value of
this particular state comparison conditional on access to the same three complete laps.

| Play (s) | N | Start | Std | Once | Play | Fast | Score | Vary | Any |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Own 3 | 108 | 100 | 103 | 99 | 101 | 100 | 100 | 12 | 107 |
| Own 8 | 108 | 103 | 103 | 99 | 101 | 103 | 104 | 14 | 107 |
| Borrowed 3 | 108 | 61 | 60 | 57 | 59 | 61 | 60 | 20 | 70 |
| Borrowed 8 | 108 | 16 | 16 | 17 | 17 | 16 | 16 | 6 | 19 |

N counts assignments, including all stops before search. Start, Std and Once keep
each of the three available guides fixed. Play follows the guide that supplied
the playback window. Fast chooses the quickest known lap. Score chooses the lowest
estimated time including state penalties at the handoff. Vary counts assignments
whose completion depends on the fixed guide. Any counts completion by at least one.
The union uses future results and serves only as an upper bound for these choices.

| Play (s) | Baseline | Both | Score only | Baseline only | Neither |
| --- | --- | ---: | ---: | ---: | ---: |
| Own 3 | Starting | 100 | 0 | 0 | 8 |
| Own 3 | Fastest | 100 | 0 | 0 | 8 |
| Own 8 | Starting | 103 | 1 | 0 | 4 |
| Own 8 | Fastest | 103 | 1 | 0 | 4 |
| Borrowed 3 | Starting | 59 | 1 | 2 | 46 |
| Borrowed 3 | Fastest | 60 | 0 | 1 | 47 |
| Borrowed 8 | Starting | 16 | 0 | 0 | 92 |
| Borrowed 8 | Fastest | 16 | 0 | 0 | 92 |

Both selection rules choose once, before search. Ties favour the starting lap, then
Standard, then Once. The independent prediction stage recorded the unrounded values.
Every crossed job must reproduce its assignment's pre-search record. Scores change
the selected guide, which supplies both a scoring reference and controls for proposals.
The rules use one branch of this experiment per assignment. There was no independent
deployment trial.

| Play (s) | Rule | At | Start | Std | Once | Tie | CP | Act | T | Best |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Own 3 | Fastest | 108 | 100 | 4 | 4 | 64 | 0 | 108 | 8 | 6 |
| Own 3 | Score | 108 | 97 | 3 | 8 | 61 | 0 | 108 | 8 | 6 |
| Own 8 | Fastest | 108 | 100 | 4 | 4 | 64 | 0 | 108 | 7 | 5 |
| Own 8 | Score | 108 | 95 | 4 | 9 | 59 | 0 | 108 | 5 | 4 |
| Borrowed 3 | Fastest | 108 | 100 | 4 | 4 | 64 | 0 | 105 | 3 | 1 |
| Borrowed 3 | Score | 108 | 99 | 3 | 6 | 61 | 0 | 105 | 1 | 1 |
| Borrowed 8 | Fastest | 97 | 89 | 4 | 4 | 57 | 1 | 45 | 0 | 0 |
| Borrowed 8 | Score | 97 | 86 | 3 | 8 | 53 | 1 | 44 | 0 | 0 |

At counts decisions after fixed playback. The next three columns count guide selections.
Tie counts tied minima. CP counts selected guides with different checkpoint progress
at the closest position. Act counts assignments with any new commitment. T and Best count
strictly faster finishes than the starting time and the best previously available time,
respectively, over all assignments. For the main borrowed condition the Score policy gained
0 ms summed over 0 improvements on T, and 0
ms over 0 improvements on the fastest. Each sum credits zero to slower
finishes and failures. A faster prior lap may require restarting.

## Eight borrowed seconds by layout

| Track | N | Exact | Diff | Start | Fast | Score | +S | -S | +F | -F |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D2 | 16 | 0 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| D4 | 14 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| D5 | 12 | 0 | 0 | 2 | 2 | 2 | 0 | 0 | 0 | 0 |
| S1 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| S2 | 16 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| S3 | 14 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 |
| S6 | 2 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| W2 | 16 | 0 | 2 | 10 | 10 | 10 | 0 | 0 | 0 | 0 |
| W4 | 12 | 0 | 1 | 3 | 3 | 3 | 0 | 0 | 0 | 0 |

Exact counts reached decisions with the entire input history through playback identical
to at least one prior solution at those ticks. Diff counts Score and Fast disagreements
in guide identity. The last four columns count wins and losses in completion for Score
against Start and against Fast. These are repeated conditions in selected pairs with
the same source and related streams on each layout. The extra layouts were previously
used for other studies. No random-track or independent-observation model is assumed.

## Accounting

| Rule | Pass | Check | Fresh | Calls | Max | CPU | Wall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Starting | 2660.24 | 6.49 | 19.45 | 560 | 14.97 | 60633.3 | 114290.7 |
| Standard | 2674.60 | 6.58 | 19.73 | 564 | 15.12 | 60929.6 | 114733.5 |
| Once | 2657.59 | 6.29 | 18.84 | 544 | 15.11 | 60565.3 | 113863.1 |
| Playback | 2665.24 | 6.44 | 19.32 | 556 | 15.11 | 60680.3 | 114052.1 |
| Fastest | 2658.97 | 6.49 | 19.45 | 560 | 14.97 | 60678.7 | 114580.5 |
| Score | 2652.03 | 6.49 | 19.45 | 560 | 14.97 | 60487.8 | 114072.9 |

Across the four conditions, pass, immediate candidate replay and fresh-process replays are
in millions of steps. Calls are separate opaque verifier calls. Max is the largest measured
total per assignment in millions of steps including those direct replays. CPU and Wall
are seconds summed over the chosen branches. CPU is the internal pass timer. Wall includes
child startup and checking. These are measurements on a shared machine. Baselines were
instrumented identically. A starting-only implementation could omit 19,974,672
steps used to build the other two traces. That implementation was not timed.

| Phase | Jobs | Steps | CPU (s) | Inside (s) | Job wall (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| generation | 144 | 1687016812 | 39386.75 | 62279.74 | 63013.19 |
| qualification | 72 | 5379742 | 258.38 | 456.09 | 971.77 |
| prediction | 432 | 33008620 | 852.36 | 1455.51 | 1722.01 |
| recovery | 1296 | 7992436109 | 182128.54 | 336803.74 | 342887.04 |

This is the complete collection cost for the nine-layout comparison, including prediction
overhead and all guide branches. It includes 9,717,841,283 steps before
98,538,709 more for immediate and fresh-process replays.
CPU and Inside are summed internal CPU and wall times. Job wall sums elapsed child jobs,
including overhead. The step counts exclude acquisition of imported laps, simulator work
inside the verifier and stock-worker checks. Generation and qualification were shared.
Per-policy totals reuse observations. Adding the six policy rows would double-count work.

[Assignment data](../../../../results/research/acg-followup/layouts/recommendations.csv)
and [exact counts, costs and track sensitivity](../../../../results/research/acg-followup/layouts/choice-summary.json)
allow the comparisons to be reconstructed.
