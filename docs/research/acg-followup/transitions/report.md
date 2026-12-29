# Who finished after three or eight seconds of playback?

This exploratory analysis follows the same 244 receivers from 122 pairs in which both
original searches finished. The pairs came from five selected tracks and shared 7
distinct Standard prefixes. Each receiver was assigned its own or its partner's controls before replanning.
The two directions of each pair share a search stream.

With borrowed controls, 18 receivers finished at both durations, 119 only after
three seconds, 5 only after eight and 102 at neither. All 5
that finished only after eight seconds came from Summer 7. With own controls the corresponding counts
were 199, 12, 21 and 12. The own-minus-borrowed gap widened by
50.4 percentage points. Changing the playback duration also changes the controls, state and
time remaining.

## Where did the losses occur?

Of the 119 receivers that finished only after three borrowed seconds, 63 never committed a
new action after eight seconds and 56 acted but failed. The table classifies all receivers
under the original checkpoint rule. A first pool expired when all 129 candidate slots hit a checkpoint cutoff.

| Outcome after eight borrowed seconds | Finished after 3 s | Failed after 3 s | Total |
|---|---:|---:|---:|
| Stopped before handoff | 1 | 5 | 6 |
| First pool expired within the proposed second | 26 | 14 | 40 |
| First pool expired during predicted continuation | 36 | 64 | 100 |
| Lost all candidates after acting | 37 | 12 | 49 |
| Reached the final limit | 19 | 7 | 26 |
| Finished | 18 | 5 | 23 |

## What did intermediate checkpoint cutoffs save?

Removing these cutoffs preserved every finish or failure across 976 matched comparisons.
All 591 finishes matched on finish time, applied input digest
and chosen candidate indices. The game checkpoints remained mandatory and the final limit stayed 300 ms beyond the
starting lap time. Failed attempts could stop at different stages.

| Playback | Finishes with either setting | Ticks with cutoffs | Ticks without cutoffs | Fraction saved |
|---|---:|---:|---:|---:|
| Own, 3 s | 211 | 3,692,876,951 | 3,790,015,202 | 2.6% |
| Borrowed, 3 s | 137 | 3,126,879,070 | 3,797,093,535 | 17.7% |
| Own, 8 s | 220 | 3,066,523,167 | 3,159,776,691 | 3.0% |
| Borrowed, 8 s | 23 | 680,296,344 | 3,177,750,077 | 78.6% |

We divide the difference in total simulator ticks by the total without cutoffs. After eight borrowed seconds,
removing cutoffs let every receiver act and used 4.67 times as many ticks. Of
2,497,453,733 ticks saved, only 6,396 came from
shorter playback in the 6 early exits. Reference construction and receiver prefixes
cost the same. The remaining 2,497,447,337 ticks came from
rollouts and commitments.

Cutoffs saved simulator ticks for 244 of 244 eight-second borrowed attempts.
Yet 41 took longer by the wall clock and 33 used more CPU time
with cutoffs. For eight seconds of own controls, summed wall times were 26.9 hours with cutoffs and
24.2 without, despite the tick savings. The timers covered reference construction through search,
excluding worker setup, donor decoding, acquiring the original solutions and verification. Machine load can vary
across runs. Summing individual durations does not measure elapsed time for a parallel batch.

## Reproduction

Run **python3 tools/acg_playback_transitions.py** from the repository root to check both outputs, or add
**--write** to regenerate them. The [summary](../../../../results/research/acg-followup/transitions/summary.json)
includes source hashes, track and receiver breakdowns, cost components and timing totals.
The [script](../../../../tools/acg_playback_transitions.py) matches the release, deadline and stop ledgers by
track, seed, worker, receiver, duration and assignment. It checks recorded outcomes and arithmetic without
running the game.
