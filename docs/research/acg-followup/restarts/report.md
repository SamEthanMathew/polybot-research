# Reinvesting simulation steps in another attempt

[Fixed plan](protocol.md) · [Independent checks](independent-review.md)

In this offline batch the cutoff policy with restarts completed 29 of
244 assignments. Each single-pass policy had completed 23. The difference
of 6 comes from 6 prior pairs and
6 distinct receiving prefixes within layout.
The policy stops retrying after a verified finish. It preserves prior successes by design.

The original budget intervention was selected after seeing the large relative step
saving for eight borrowed seconds. All runs are on the same 122 selected pairs, two
receiving directions per pair. We allocate work within a track. Results say nothing
about moving steps between players in a live race. Another policy could budget
across tracks, keep a snapshot, admit a partial call or decide to give up earlier.

## Allocation

| Track | N | First | Retry | Any | Calls | Cap | Off | On | Unused |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D1 | 60 | 7 | 7 | 7 | 159 | 469.57 | 463.86 | 446.19 | 23.38 |
| S5 | 76 | 3 | 4 | 4 | 214 | 1573.25 | 1558.37 | 558.68 | 1014.58 |
| S7 | 48 | 12 | 17 | 21 | 37 | 527.39 | 522.21 | 516.55 | 10.84 |
| W3 | 46 | 0 | 0 | 0 | 123 | 583.43 | 577.07 | 70.29 | 513.15 |
| W5 | 14 | 1 | 1 | 1 | 39 | 60.11 | 59.12 | 53.23 | 6.88 |
| All | 244 | 23 | 29 | 33 | 572 | 3213.76 | 3180.63 | 1644.94 | 1568.82 |

First is the count from either original single pass. Retry counts assignments
finished under the allocation rule. Any counts those ever finished under four
guarded streams, ignoring affordability. Calls counts added passes actually admitted.
Cap gives a track's simulator budget in millions of steps. Off and On give the
charges for the allocation with cutoffs disabled and enabled. Unused here means
the remainder for the guarded policy.

| Round | Left | Run | Skip | Fin | Wins | Gain | Cost | Unspent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 244 | 244 | 0 | 23 | 0 | 0 | 683.17 | 2530.59 |
| 1 | 215 | 215 | 0 | 6 | 0 | 0 | 482.37 | 2048.21 |
| 2 | 209 | 179 | 30 | 0 | 0 | 0 | 249.21 | 1799.00 |
| 3 | 209 | 178 | 31 | 0 | 0 | 0 | 230.18 | 1568.82 |

At each round, Left is the number considered. No retry is offered to a finish or
a playback exit. The next columns count admitted passes and skips for insufficient
reserve. Fin, Wins and Gain count new finishes, new improvements on T and summed
positive gain in ms. The last two columns give cost and pooled remaining steps
in millions, summing across the separate layout budgets.

At the start of each round we visit ascending seed and worker, then Standard
receiver before Once. Admission reserves a complete worst-case pass from zero
including direct replays. The reserve covers all 129 rollouts and each commitment
through T + 300 ms. Release unused steps and continue after skipping a job.
The original unguarded first round did not leave a full reserve for any
unsolved job in its layout. Comparing only the single guarded and unguarded
original jobs yields no change in the 23 finish times or input digests.
The three new streams were executed only with cutoffs enabled.

## Sensitivity to the search stream

| Round | Act | Fin | Both | New | Lost | Neither | Wins | Gain | Cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 98 | 23 | 23 | 0 | 0 | 221 | 0 | 0 | 683.17 |
| 1 | 99 | 20 | 14 | 6 | 9 | 215 | 0 | 0 | 710.59 |
| 2 | 99 | 19 | 15 | 4 | 8 | 217 | 0 | 0 | 625.28 |
| 3 | 98 | 22 | 18 | 4 | 5 | 217 | 0 | 0 | 691.56 |

Each row is a separate guarded pass for every assignment. Both, New, Lost and
Neither compare to round 0. Act counts assignments with a new commitment.
Cost covers the entire round, including cases the policy would skip. Of
244 assignments, 211 succeeded in none of the four trials, 10
in one, 7 in two, 4 in three and 12 in all four.
These are repeated measurements on the same cases.

| Initial state | N | Act | Any | Tried | Calls | Added | Fin | Missed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Playback stop | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Action | 40 | 0 | 0 | 40 | 120 | 0 | 0 | 0 |
| Forecast | 100 | 3 | 0 | 100 | 279 | 0 | 0 | 0 |
| Later empty | 49 | 49 | 4 | 49 | 121 | 3 | 3 | 1 |
| Final limit | 26 | 26 | 6 | 26 | 52 | 3 | 3 | 3 |
| Finish | 23 | 23 | 19 | 0 | 0 | 0 | 23 | 0 |

Initial state groups by the guarded round 0 outcome. Action and Forecast are
first empty pools separated by the time of expiry relative to the one-second
commitment. Act counts assignments with at least one commitment in any of the
three fresh streams and Any those with at least one finish in those streams.
Tried counts cases granted a retry. Calls counts admitted retries. Added counts
assignments rescued and Fin counts final assignments finished. Missed counts
unresolved jobs with an untried successful branch. Of the 158 cases screened
out by [original lag](../transitions/screen.md), 0
finished under at least one stream, and 0 under the
budgeted procedure. No screen was applied to the policy.

| Reference | One pass wins | One pass ms | With retries wins | With retries ms |
| --- | ---: | ---: | ---: | ---: |
| Starting lap | 0 | 0 | 0 | 0 |
| Receiving solution | 3 | 49 | 4 | 51 |
| Fastest of all three | 0 | 0 | 0 | 0 |

Keep only the first verified finish. Earlier solutions and the starting lap
may require restarting if actual inputs have changed. Credit only positive
time savings, with zero for failures. There is no credit for repeated wins
on the same assignment.

## What would changing the order do?

| Track | Fin | Low | High | Min | Max | Pass | Unused | Reserve |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D1 | 7 | 7 | 7 | 7 | 7 | 7 | 5.71 | 7.34 |
| S5 | 4 | 4 | 4 | 4 | 4 | 4 | 14.88 | 20.20 |
| S7 | 17 | 17 | 18 | 15 | 17 | 17 | 5.19 | 10.99 |
| W3 | 0 | 0 | 0 | 0 | 0 | 0 | 6.37 | 12.68 |
| W5 | 1 | 1 | 1 | 1 | 1 | 1 | 0.99 | 4.29 |
| All | 29 | 29 | 30 | 27 | 29 | 29 | 33.13 | -- |

Low and High give the sensitivity range over the cyclic rotations of the forward
and reverse receiver lists. The total gives the sum of independent minima or
maxima within each track. Min and Max vary the order of the three fresh streams.
The total uses one of six common stream orders across tracks. This range is
27 to 29 finishes. Pass counts finishes excluding verification
from costs and reserves. Unused here is the unguarded remaining budget. Reserve
is the smallest reserve for an unguarded failure on that track. A personal cap of
one full reserve could never admit another full reserve after positive spending.

We charged 1,644,939,021 steps including 3,701,496 direct replay
steps to the guarded allocation and 3,180,627,217 to the unguarded allocation.
Direct checks cost T + 3F for a finish at F. For the historical unguarded pass
these are standardized charges based on the same verified outputs. It did not
rerun in this experiment. Actual collection of all 976 guarded passes, including
round 0 repeats and additional branches outside the allocator, used
2,710,596,388 measured and direct replay steps. Separate CPU, elapsed time and
game-verifier call counts are in the summary. Stock checks, internal verifier work,
input acquisition and original solution generation are outside this budget.
There is no measured wall-time guarantee.

[Assignments](../../../../results/research/acg-followup/restarts/assignments.csv) ·
[Decisions and balances](../../../../results/research/acg-followup/restarts/allocations.csv) ·
[Exact summaries, timing and order checks](../../../../results/research/acg-followup/restarts/summary.json)
