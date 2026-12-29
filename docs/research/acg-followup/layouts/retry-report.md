# Retrying a pass on the nine further layouts

The [test](retry-criteria.md) followed an exploratory observation on the [original panel](../restarts/commitment.md).
The [stream plan](retries-plan.md) kept all 108 receivers and measured three more guarded search streams per
receiver. Every rule starts with the same eight-second borrowed assignment under the starting guide, taken
from the original crossed experiment. There are 432 attempts including the 108 existing ones.

## Nominal comparison

The default allocation finished 18 assignments and the filtered allocation 18,
a difference of +0 cases out of 108.
The fraction of default charges saved was 9.63%.
The number of omitted attempts was 148. New admissions totalled 1.
Among 52 originally empty first decisions, 3 cases made a move and 0 finished
under at least one fresh stream, including those the allocation would skip.

First is the common first count. Default (D) retries cases after a failed search. Filtered (F) requires a
commitment on the initial pass. Both skip exits in fixed playback. Any counts cases finishing on at least
one stream irrespective of admission. Calls count additional attempts. Costs include all initial attempts and
direct checks for observed successes. Cap and both costs are millions of explicit simulation steps. Budgets
remain separate by track.

| Track | N | First | D | F | Any | Calls D | Calls F | Cap | Cost D | Cost F |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D2 | 16 | 0 | 0 | 0 | 0 | 48 | 15 | 140.39 | 84.06 | 64.60 |
| D4 | 14 | 0 | 0 | 0 | 0 | 21 | 21 | 78.20 | 59.89 | 59.89 |
| D5 | 12 | 2 | 2 | 2 | 2 | 30 | 12 | 118.97 | 43.23 | 38.58 |
| S1 | 6 | 0 | 0 | 0 | 0 | 18 | 0 | 37.71 | 10.05 | 2.51 |
| S2 | 16 | 0 | 0 | 0 | 0 | 48 | 0 | 34.68 | 3.77 | 0.94 |
| S3 | 14 | 1 | 1 | 1 | 1 | 30 | 12 | 72.64 | 47.85 | 41.07 |
| S6 | 2 | 0 | 0 | 0 | 0 | 3 | 0 | 25.12 | 0.99 | 0.34 |
| W2 | 16 | 10 | 12 | 12 | 12 | 6 | 6 | 138.05 | 131.47 | 131.47 |
| W4 | 12 | 3 | 3 | 3 | 3 | 16 | 7 | 58.18 | 56.82 | 56.53 |
| All | 108 | 16 | 18 | 18 | 18 | 220 | 73 | 703.94 | 438.14 | 395.93 |

The first passes charged 219,292,519 steps. The cap summed over tracks was 703,939,644.
The two schedules used 438,138,787 and 395,932,162 steps. Evaluating every recorded
branch would charge 861,352,596. Generation, external replay and opaque game checks
are additional. Under Default, 0 beat T for 0 ms
and 4 beat the receiving solution for 45 ms.
Filtered gave 0 and 0 ms against T,
4 and 45 ms against the receiver.

## Where did the retries go?

Visits count unsolved assignments still eligible. Tried counts passes admitted with a full reserve.
Added counts first finishes, including initial successes in round zero. Cost and remaining balance sum the
layout accounts in millions of steps.

| Rule | Round | Visits | Tried | Added | Cost | Left |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Default | 0 | 108 | 108 | 16 | 219.29 | 484.65 |
| Default | 1 | 81 | 81 | 2 | 96.51 | 388.14 |
| Default | 2 | 79 | 73 | 0 | 69.54 | 318.60 |
| Default | 3 | 79 | 66 | 0 | 52.80 | 265.80 |
| Filtered | 0 | 108 | 108 | 16 | 219.29 | 484.65 |
| Filtered | 1 | 29 | 29 | 2 | 78.22 | 406.42 |
| Filtered | 2 | 27 | 23 | 0 | 53.95 | 352.48 |
| Filtered | 3 | 27 | 21 | 0 | 44.47 | 308.01 |

Group by first outcome. First and Later indicate an empty initial or later decision. Act and Fresh count
receivers with a new commitment or verified finish in any of the three additional streams. D and F count
retained finishes including the initial pass.

| Initial | N | Act | Fresh | D | F |
| --- | ---: | ---: | ---: | ---: | ---: |
| Playback | 11 | 0 | 0 | 0 | 0 |
| First | 52 | 3 | 0 | 0 | 0 |
| Later | 27 | 25 | 1 | 1 | 1 |
| Limit | 2 | 2 | 1 | 1 | 1 |
| Finish | 16 | 16 | 15 | 16 | 16 |

## Sensitivity to the order of draws

These rows reorder the three additional streams across all layouts, retaining the same order of receivers.
The first four counts partition paired outcomes. Stream and Time count changes among joint finishes.
These are alternative allocations on the same measured attempts. No stream order was selected after comparison.

| Order | Both | D only | F only | Neither | Stream | Time | Cost D | Cost F |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 123 | 18 | 0 | 0 | 90 | 0 | 0 | 438.14 | 395.93 |
| 132 | 18 | 0 | 0 | 90 | 0 | 0 | 435.94 | 394.83 |
| 213 | 17 | 0 | 0 | 91 | 0 | 0 | 438.13 | 395.93 |
| 231 | 17 | 0 | 0 | 91 | 0 | 0 | 437.02 | 394.82 |
| 312 | 17 | 0 | 0 | 91 | 0 | 0 | 435.94 | 394.82 |
| 321 | 17 | 0 | 0 | 91 | 0 | 0 | 437.02 | 394.81 |

The [case table](../../../../results/research/acg-followup/layouts/retry-cases.csv) includes every measured
time. The [nominal ledger](../../../../results/research/acg-followup/layouts/retry-admissions.csv)
records attempted visits and remaining balances.
The [summary](../../../../results/research/acg-followup/layouts/retry-summary.json)
lists both policies and the order checks. A [separate calculation](retry-independent-review.md)
tests reserves, charges, every scheduled attempt and retained finishes. The additional streams give dependent
measurements on previously used tracks. Performance on new games, tracks and planners is unknown.
