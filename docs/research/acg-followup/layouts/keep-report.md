# Exploratory comparison on Nine

We made both comparisons after seeing the complete [Nine grid](segments-report.md).
They motivated the [later predictions on Fresh](../fast/segments-plan.md).

## Two equally sized searches

Require agreement in the last two of four two-second positions. Either lap can supply either shared
position. In Keep 1 each car must use its own position 1. In Keep 2 each must use its own position 2.
Each menu includes the same two previously measured windows on each opening. Their intersection
(Both own) keeps both initial positions own and allows all four endings. Coarse is AAAA, AABB, BBAA
and BBBB. Full tests all 16 per opening.

| Set | Windows | Trials | Joint | Fin | Added | Miss | Steps | Share |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Nine | Coarse | 432 | 37 | 91 | -- | 5 | 1,667.33 | 27.4 |
| Nine | Both own | 432 | 37 | 91 | -- | 5 | 2,402.47 | 39.5 |
| Nine | Keep 1 | 864 | 41 | 95 | 4 | 1 | 4,294.87 | 70.6 |
| Nine | Keep 2 | 864 | 38 | 92 | 1 | 4 | 3,292.16 | 54.1 |
| Nine | Full | 1728 | 42 | 96 | -- | 0 | 6,080.86 | 100.0 |

Joint gives pairs where both can finish out of 54. Fin counts the maximum individual finishes out
of 108. Added counts joint successes beyond Both own. Miss counts those lost relative to Full.
Steps are millions of charged simulator steps across every trial in a menu. Share is the percentage
of Full's steps. We count each scheduled opening and window once, including early exits. These
are sums over recorded trials, with no stopping after a success. They exclude the cost of getting
the two solutions and the internal steps of the game verifier.

Keep 1 permitted two finishes on 41 pairs, against 38 for Keep 2.
It gained 4, tied on 49 and lost 1. The full menu permitted both on
42. A witness for each maximum is in keep-menus.csv.

## Matched assignments with a fixed ending

Take F from the faster saved solution, A on a tie. Use ABFF on A and BAFF on B (Keep 1).
Swap these same two sequences for Keep 2. Fast instead gives each opening its own first half.
Retry 1 and Retry 2 retain all Fast successes and try the indicated assignment only for each
failure. All rules keep the same ending FF. No extra search stream is used.

| Set | Rule | Trials | Fin | Joint | Exits | Play | Borrow | Steps |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Nine | Fast | 108 | 76 | 23 | 0 | 864.00 | 216.00 | 592.48 |
| Nine | Keep 1 | 108 | 44 | 13 | 1 | 862.81 | 430.81 | 483.11 |
| Nine | Keep 2 | 108 | 13 | 1 | 11 | 853.37 | 424.90 | 229.61 |
| Nine | Retry 1 | 140 | 83 | 30 | 1 | 1118.81 | 398.81 | 715.18 |
| Nine | Retry 2 | 140 | 77 | 24 | 4 | 1116.02 | 397.16 | 632.46 |

Fin counts individual finishes and Joint counts pairs finishing both. Exits counts trials ending
before all eight scheduled seconds elapsed. Play and Borrow give seconds of playback and seconds
with a different supplier. Steps include direct checks. A recovery after Fast counts both trials.
The tests with fixed sequences have no hindsight about search outcomes. Each unused alternative
is costed only for the rule that tries it.

The two swap assignments yielded 44 versus 13 finishes.
Among 108 receivers the paired counts were 10 both, 34 only Keep 1,
3 only Keep 2 and 61 neither. Keep 1 minus Keep 2 per pair gave
-2 (0), -1 (3), 0 (24), 1 (20), 2 (7), with frequencies in parentheses.
The retries added 7 and
1 individual finishes over Fast.

## Dependence on repeated openings

| Set | Test | Win | Tie | Loss | Pairs | Tracks | Prefixes | Low | High |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Nine | Menu | 4 | 49 | 1 | 5.6 | 4.4 | 6.7 | 0 | 4 |
| Nine | Swap | 27 | 24 | 3 | 28.7 | 24.0 | 21.8 | 3 | 13 |

Win, Tie and Loss compare Keep 1 to Keep 2 within a pair. Menu counts feasibility of two
finishes and Swap counts individual successes. The next three columns give the difference in
percentage points with equal pair, track or Standard opening weights. Low and High sum the
minimum and maximum count differences in each group of identical Standard prefixes. They
are attainable extremes over one representative per group. The two rows use different units.

| Track | N | Base | K1 | K2 | All | A1 | A2 | Fast | R1 | R2 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D2 | 8 | 4 | 5 | 4 | 5 | 4 | 0 | 10 | 11 | 10 |
| D4 | 7 | 6 | 7 | 6 | 7 | 12 | 0 | 12 | 13 | 12 |
| D5 | 6 | 6 | 6 | 6 | 6 | 5 | 3 | 9 | 10 | 10 |
| S1 | 3 | 2 | 2 | 2 | 2 | 0 | 0 | 4 | 4 | 4 |
| S2 | 8 | 3 | 4 | 3 | 4 | 3 | 0 | 9 | 11 | 9 |
| S3 | 7 | 5 | 5 | 5 | 5 | 1 | 2 | 10 | 10 | 10 |
| S6 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| W2 | 8 | 8 | 8 | 8 | 8 | 14 | 7 | 14 | 16 | 14 |
| W4 | 6 | 3 | 4 | 4 | 5 | 5 | 1 | 8 | 8 | 8 |
| All | 54 | 37 | 41 | 38 | 42 | 44 | 13 | 76 | 83 | 77 |

N counts pairs. Base, K1, K2 and All give joint successes for Both own, Keep 1, Keep 2 and
Full. A1 and A2 then give individual successes with the two fixed reciprocal assignments.
R1 and R2 include the second attempt after a failed Fast trial.

| Omitted | Menu | Swap |
| --- | ---: | ---: |
| D2 | 2 | 27 |
| D4 | 2 | 19 |
| D5 | 3 | 29 |
| S1 | 3 | 31 |
| S2 | 2 | 28 |
| S3 | 3 | 32 |
| S6 | 3 | 31 |
| W2 | 3 | 24 |
| W4 | 3 | 27 |

Omit each represented track in turn and sum the remaining differences in counts.
These summaries describe repeated uses of the same attempts and histories.

## Where the two openings can agree

| Set | Share | Joint | Fin | Pairs | Tracks | Prefixes | Fast | Two |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Nine | 12 | 17 | 71 | 31.5 | 27.2 | 33.8 | 60 | 8 |
| Nine | 13 | 19 | 73 | 35.2 | 30.7 | 40.4 | 56 | 4 |
| Nine | 14 | 19 | 73 | 35.2 | 30.7 | 40.4 | 57 | 5 |
| Nine | 23 | 39 | 93 | 72.2 | 61.6 | 67.0 | 76 | 23 |
| Nine | 24 | 40 | 94 | 74.1 | 63.0 | 68.1 | 70 | 17 |
| Nine | 34 | 42 | 96 | 77.8 | 70.4 | 71.6 | 76 | 23 |

Share gives the two required common positions. Joint gives pairs with two finishes, Fin the
individual maximum across 108 openings. The next three entries give Joint as a percentage
under the three weightings above. Fast and Two give individual and joint successes when the
faster saved lap supplies both shared positions and the other positions stay own.

| Share | Joint 4 | Joint 16 | Fin 4 | Fin 16 |
| --- | ---: | ---: | ---: | ---: |
| Free | 52 | 52 | 106 | 106 |
| 12 | 15 | 17 | 69 | 71 |
| 34 | 37 | 42 | 91 | 96 |
| 1234 | 15 | 17 | 69 | 71 |

The columns compare four coarse windows and 16 windows per opening. Free leaves all positions
unrestricted and 1234 requires a whole common window. Of 52 feasible pairs
17 can share a complete window. The distribution of the number of common
windows working on both openings, as count (frequency), is
0 (37), 1 (3), 2 (5), 3 (1), 4 (2), 5 (1), 8 (2), 10 (2), 14 (1).

| Set | Free | Full | Conflict | 1 | 2 | 3 | 4 | Any | Short |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Nine | 52 | 17 | 35 | 33 | 12 | 10 | 4 | 2 | 2 |

Full here means an entire common window. Conflict is Free minus Full. A position is mandatory
if every successful joint assignment differs there. The four position counts overlap. Any counts
conflicts without a mandatory position. Short lacks two individual successes. The direction of
each mandatory difference appears below. Own means A needed A and B needed B. Crossed reverses this.

| Position | Own | Crossed |
| --- | ---: | ---: |
| 1 | 33 | 0 |
| 2 | 12 | 0 |
| 3 | 10 | 0 |
| 4 | 4 | 0 |

## Changing one position at a time

| Set | Pos | Both | Own | Other | Fail | Gap | Equal | Win | Tie | Loss |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Nine | 1 | 79 | 364 | 26 | 395 | 39.1 | 32.2 | 51 | 2 | 1 |
| Nine | 2 | 165 | 166 | 52 | 481 | 13.2 | 11.5 | 39 | 7 | 8 |
| Nine | 3 | 181 | 130 | 56 | 497 | 8.6 | 11.2 | 33 | 10 | 11 |
| Nine | 4 | 221 | 67 | 39 | 537 | 3.2 | 4.5 | 25 | 18 | 11 |

For each position change just the supplier, holding the other three positions and receiving
opening fixed. There are 864 matched comparisons per position. Both, Own only, Other only
and Fail count comparisons. Gap gives the finish-rate difference in percentage points,
Equal weights Standard prefixes equally. The last three columns count pairs according to
the sign of the sum over the 16 comparisons. Earlier changes can propagate for longer.
The same attempt enters several contrasts.

## Inputs and work

| Set | Trials | Fin | Exits | Late | Search | Checks | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Nine earlier | 432 | 185 | 24 | 0 | 1,649.92 | 17.40 | 1,667.33 |
| Nine added | 1296 | 363 | 72 | 0 | 4,378.40 | 35.14 | 4,413.53 |

Each row includes both openings. Exits counts playback deadline exits and Late counts individual
late crossings on recorded finishes. Search includes traces, fixed playback and search, Checks
adds the starting time plus three times the finish time for each finish. The last three columns
are in millions of simulator steps. The two extra verification runtimes are separate.

The number of distinct planned windows per pair (frequency) was
16 (54).
Among the 1296 additional cells, 0 shared a scheduled eight-second sequence
with an earlier cell on that opening and 0 shared an applied history at the end
of playback. For the 216 cells in the reciprocal test those counts were 0
and 0. Coincidences are retained. The procedure checks for identical outcomes
on repeated histories.

The reduced [records and witnesses](../../../../results/research/acg-followup/layouts/) are separate.
The script reconstructs the tests by grouping successes by ending. A second calculation using
bit masks compares every admissible pair of windows from the reduced CSV rows.
