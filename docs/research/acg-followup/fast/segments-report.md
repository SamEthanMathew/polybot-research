# Predictions on unmeasured windows on Fresh

We knew the four original assignments on both openings on Fresh and all results on Nine.
The [plan](segments-plan.md) preceded the twelve additional windows on each opening on Fresh.
A tie fails either prediction. These are the same selected pairs and original search draws.

The primary prediction **passed**. The secondary prediction **passed**.

## Two equally sized searches

Require agreement in the last two of four two-second positions. Either lap can supply either shared
position. In Keep 1 each car must use its own position 1. In Keep 2 each must use its own position 2.
Each menu includes the same two previously measured windows on each opening. Their intersection
(Both own) keeps both initial positions own and allows all four endings. Coarse is AAAA, AABB, BBAA
and BBBB. Full tests all 16 per opening.

| Set | Windows | Trials | Joint | Fin | Added | Miss | Steps | Share |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fresh | Coarse | 552 | 31 | 99 | -- | 13 | 2,189.73 | 28.1 |
| Fresh | Both own | 552 | 39 | 107 | -- | 5 | 3,226.29 | 41.3 |
| Fresh | Keep 1 | 1104 | 43 | 111 | 4 | 1 | 5,548.35 | 71.1 |
| Fresh | Keep 2 | 1104 | 39 | 107 | 0 | 5 | 4,428.49 | 56.7 |
| Fresh | Full | 2208 | 44 | 112 | -- | 0 | 7,804.06 | 100.0 |

Joint gives pairs where both can finish out of 69. Fin counts the maximum individual finishes out
of 138. Added counts joint successes beyond Both own. Miss counts those lost relative to Full.
Steps are millions of charged simulator steps across every trial in a menu. Share is the percentage
of Full's steps. We count each scheduled opening and window once, including early exits. These
are sums over recorded trials, with no stopping after a success. They exclude the cost of getting
the two solutions and the internal steps of the game verifier.

Keep 1 permitted two finishes on 43 pairs, against 39 for Keep 2.
It gained 4, tied on 65 and lost 0. The full menu permitted both on
44. A witness for each maximum is in keep-menus.csv.

## Matched assignments with a fixed ending

Take F from the faster saved solution, A on a tie. Use ABFF on A and BAFF on B (Keep 1).
Swap these same two sequences for Keep 2. Fast instead gives each opening its own first half.
Retry 1 and Retry 2 retain all Fast successes and try the indicated assignment only for each
failure. All rules keep the same ending FF. No extra search stream is used.

| Set | Rule | Trials | Fin | Joint | Exits | Play | Borrow | Steps |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fresh | Fast | 138 | 88 | 22 | 0 | 1104.00 | 276.00 | 862.35 |
| Fresh | Keep 1 | 138 | 31 | 7 | 3 | 1099.93 | 550.86 | 582.79 |
| Fresh | Keep 2 | 138 | 9 | 3 | 18 | 1083.36 | 539.33 | 339.56 |
| Fresh | Retry 1 | 188 | 92 | 26 | 1 | 1502.86 | 562.86 | 986.55 |
| Fresh | Retry 2 | 188 | 89 | 23 | 10 | 1493.43 | 555.71 | 945.37 |

Fin counts individual finishes and Joint counts pairs finishing both. Exits counts trials ending
before all eight scheduled seconds elapsed. Play and Borrow give seconds of playback and seconds
with a different supplier. Steps include direct checks. A recovery after Fast counts both trials.
The tests with fixed sequences have no hindsight about search outcomes. Each unused alternative
is costed only for the rule that tries it.

The two swap assignments yielded 31 versus 9 finishes.
Among 138 receivers the paired counts were 5 both, 26 only Keep 1,
4 only Keep 2 and 103 neither. Keep 1 minus Keep 2 per pair gave
-2 (1), -1 (2), 0 (44), 1 (18), 2 (4), with frequencies in parentheses.
The retries added 4 and
1 individual finishes over Fast.

## Dependence on repeated openings

| Set | Test | Win | Tie | Loss | Pairs | Tracks | Prefixes | Low | High |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fresh | Menu | 4 | 65 | 0 | 5.8 | 5.2 | 4.1 | 0 | 3 |
| Fresh | Swap | 22 | 44 | 3 | 15.9 | 14.1 | 14.6 | -2 | 13 |
| New | Menu | 1 | 11 | 0 | 8.3 | 6.2 | 4.2 | 0 | 1 |
| New | Swap | 4 | 7 | 1 | 12.5 | 18.8 | 16.7 | 1 | 3 |

Win, Tie and Loss compare Keep 1 to Keep 2 within a pair. Menu counts feasibility of two
finishes and Swap counts individual successes. The next three columns give the difference in
percentage points with equal pair, track or Standard opening weights. Low and High sum the
minimum and maximum count differences in each group of identical Standard prefixes. They
are attainable extremes over one representative per group. The two rows use different units.

New is the subset of 12 pairs where neither opening appeared on Five or Nine. Their tracks were still familiar. The menus kept both on 7 and 6 pairs, and the two swap assignments gave 4 and 1 individual finishes.

| Track | N | Base | K1 | K2 | All | A1 | A2 | Fast | R1 | R2 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D1 | 6 | 6 | 6 | 6 | 6 | 1 | 0 | 8 | 8 | 8 |
| D2 | 7 | 4 | 4 | 4 | 4 | 1 | 1 | 10 | 10 | 10 |
| D4 | 7 | 5 | 7 | 5 | 7 | 6 | 0 | 10 | 11 | 10 |
| D5 | 3 | 2 | 2 | 2 | 2 | 0 | 0 | 3 | 3 | 3 |
| S1 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 4 | 4 | 4 |
| S2 | 8 | 3 | 3 | 3 | 3 | 1 | 0 | 9 | 9 | 9 |
| S3 | 6 | 2 | 3 | 2 | 3 | 2 | 0 | 7 | 8 | 7 |
| S5 | 6 | 6 | 6 | 6 | 6 | 8 | 3 | 10 | 10 | 10 |
| S6 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 1 |
| W2 | 7 | 7 | 7 | 7 | 7 | 9 | 5 | 13 | 14 | 14 |
| W4 | 6 | 2 | 2 | 2 | 3 | 1 | 0 | 7 | 7 | 7 |
| W5 | 6 | 2 | 3 | 2 | 3 | 2 | 0 | 6 | 7 | 6 |
| All | 69 | 39 | 43 | 39 | 44 | 31 | 9 | 88 | 92 | 89 |
| New | 12 | 6 | 7 | 6 | 8 | 4 | 1 | 16 | 17 | 16 |

N counts pairs. Base, K1, K2 and All give joint successes for Both own, Keep 1, Keep 2 and
Full. A1 and A2 then give individual successes with the two fixed reciprocal assignments.
R1 and R2 include the second attempt after a failed Fast trial.

| Omitted | Menu | Swap |
| --- | ---: | ---: |
| D1 | 4 | 21 |
| D2 | 4 | 22 |
| D4 | 2 | 16 |
| D5 | 4 | 22 |
| S1 | 4 | 22 |
| S2 | 4 | 21 |
| S3 | 3 | 20 |
| S5 | 4 | 17 |
| S6 | 4 | 22 |
| W2 | 4 | 18 |
| W4 | 4 | 21 |
| W5 | 3 | 20 |

Omit each represented track in turn and sum the remaining differences in counts.
These summaries describe repeated uses of the same attempts and histories.

## Where the two openings can agree

| Set | Share | Joint | Fin | Pairs | Tracks | Prefixes | Fast | Two |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fresh | 12 | 13 | 81 | 18.8 | 17.9 | 17.7 | 69 | 3 |
| Fresh | 13 | 15 | 83 | 21.7 | 20.6 | 19.6 | 70 | 4 |
| Fresh | 14 | 14 | 82 | 20.3 | 19.4 | 16.8 | 69 | 3 |
| Fresh | 23 | 35 | 103 | 50.7 | 48.4 | 53.0 | 79 | 13 |
| Fresh | 24 | 34 | 102 | 49.3 | 46.3 | 50.0 | 78 | 12 |
| Fresh | 34 | 44 | 112 | 63.8 | 59.3 | 62.2 | 88 | 22 |

Share gives the two required common positions. Joint gives pairs with two finishes, Fin the
individual maximum across 138 openings. The next three entries give Joint as a percentage
under the three weightings above. Fast and Two give individual and joint successes when the
faster saved lap supplies both shared positions and the other positions stay own.

| Share | Joint 4 | Joint 16 | Fin 4 | Fin 16 |
| --- | ---: | ---: | ---: | ---: |
| Free | 59 | 62 | 127 | 130 |
| 12 | 7 | 13 | 75 | 81 |
| 34 | 31 | 44 | 99 | 112 |
| 1234 | 7 | 10 | 75 | 78 |

The columns compare four coarse windows and 16 windows per opening. Free leaves all positions
unrestricted and 1234 requires a whole common window. Of 62 feasible pairs
10 can share a complete window. The distribution of the number of common
windows working on both openings, as count (frequency), is
0 (59), 1 (4), 3 (2), 4 (1), 5 (1), 7 (1), 10 (1).

| Set | Free | Full | Conflict | 1 | 2 | 3 | 4 | Any | Short |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fresh | 62 | 10 | 52 | 47 | 26 | 16 | 7 | 3 | 7 |

Full here means an entire common window. Conflict is Free minus Full. A position is mandatory
if every successful joint assignment differs there. The four position counts overlap. Any counts
conflicts without a mandatory position. Short lacks two individual successes. The direction of
each mandatory difference appears below. Own means A needed A and B needed B. Crossed reverses this.

| Position | Own | Crossed |
| --- | ---: | ---: |
| 1 | 47 | 0 |
| 2 | 26 | 0 |
| 3 | 16 | 0 |
| 4 | 7 | 0 |

## Changing one position at a time

| Set | Pos | Both | Own | Other | Fail | Gap | Equal | Win | Tie | Loss |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fresh | 1 | 31 | 359 | 28 | 686 | 30.0 | 27.9 | 66 | 2 | 1 |
| Fresh | 2 | 92 | 221 | 44 | 747 | 16.0 | 13.7 | 59 | 6 | 4 |
| Fresh | 3 | 106 | 177 | 60 | 761 | 10.6 | 10.0 | 54 | 8 | 7 |
| Fresh | 4 | 154 | 93 | 48 | 809 | 4.1 | 4.4 | 38 | 20 | 11 |

For each position change just the supplier, holding the other three positions and receiving
opening fixed. There are 1104 matched comparisons per position. Both, Own only, Other only
and Fail count comparisons. Gap gives the finish-rate difference in percentage points,
Equal weights Standard prefixes equally. The last three columns count pairs according to
the sign of the sum over the 16 comparisons. Earlier changes can propagate for longer.
The same attempt enters several contrasts.

## Inputs and work

| Set | Trials | Fin | Exits | Late | Search | Checks | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fresh earlier | 552 | 179 | 34 | 0 | 2,171.31 | 18.42 | 2,189.73 |
| Fresh added | 1656 | 270 | 118 | 0 | 5,583.51 | 30.82 | 5,614.33 |

Each row includes both openings. Exits counts playback deadline exits and Late counts individual
late crossings on recorded finishes. Search includes traces, fixed playback and search, Checks
adds the starting time plus three times the finish time for each finish. The last three columns
are in millions of simulator steps. The two extra verification runtimes are separate.

The number of distinct planned windows per pair (frequency) was
8 (1), 16 (68).
Among the 1656 additional cells, 8 shared a scheduled eight-second sequence
with an earlier cell on that opening and 10 shared an applied history at the end
of playback. For the 276 cells in the reciprocal test those counts were 4
and 4. Coincidences are retained. The procedure checks for identical outcomes
on repeated histories.

The reduced [records and witnesses](../../../../results/research/acg-followup/fast/) are separate.
The script reconstructs the tests by grouping successes by ending. A second calculation using
bit masks compares every admissible pair of windows from the reduced CSV rows.
