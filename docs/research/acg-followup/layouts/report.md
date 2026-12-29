# What changes when the planner follows a different lap?

This [exploratory extension](protocol.md) covers all nine remaining official layouts after
excluding the original five, Summer 4 and two follow-up pilots. These layouts were
already used in a scoring comparison. The pair-generation and recovery labels are new.
Eight generation streams per layout produced 144 attempted one-pass solutions.
All 72 pair attempts count in the eligibility flow. These results are kept separate
from the original cohort.

## Eligibility and whole replays

Std and Once count generation finishes. Both requires two. In gives the number of
eligible pairs, including cuts later than two seconds (Late). The cm column gives
median eligible separation at the cut. P1 and P2 count distinct prefixes within each
arm by layout, cut and input digest. Own and Swap give whole-continuation finishes
within two seconds of T, each out of twice In. Zero eligible pairs provide no
recovery rate. D, S and W denote Desert, Summer and Winter.

| Track | Pairs | Std | Once | Both | In | Late | cm | P1 | P2 | Own | Swap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D2 | 8 | 8 | 8 | 8 | 8 | 3 | 3.99 | 4 | 8 | 16 | 0 |
| D4 | 8 | 8 | 7 | 7 | 7 | 0 | 12.12 | 1 | 7 | 14 | 0 |
| D5 | 8 | 6 | 8 | 6 | 6 | 0 | 3.09 | 3 | 6 | 12 | 0 |
| S1 | 8 | 6 | 4 | 3 | 3 | 0 | 0.10 | 1 | 3 | 6 | 0 |
| S2 | 8 | 8 | 8 | 8 | 8 | 0 | 10.76 | 1 | 8 | 16 | 0 |
| S3 | 8 | 8 | 7 | 7 | 7 | 0 | 1.06 | 4 | 7 | 14 | 0 |
| S6 | 8 | 2 | 2 | 1 | 1 | 1 | 3.32 | 1 | 1 | 2 | 0 |
| W2 | 8 | 8 | 8 | 8 | 8 | 0 | 0.93 | 3 | 8 | 16 | 0 |
| W4 | 8 | 8 | 6 | 6 | 6 | 0 | 1.35 | 1 | 6 | 12 | 0 |
| All | 72 | 62 | 58 | 54 | 54 | 4 | 2.69 | 19 | 54 | 108 | 0 |

The exclusions, with overlaps allowed, were once_no_finish (14), standard_no_finish (10). The
[flow ledger](../../../../results/research/acg-followup/layouts/selection.csv) retains every attempt.
Eligible cut times in milliseconds (pair counts) were 1000 (26), 2000 (24), 3000 (3), 4000 (1).
Of 54 pairs, 54 were near at the cut by the original thresholds,
54 had the same checkpoint index and 0 had
identical exposed car-state digests. Median separation was
2.691 cm and median heading difference
0.229 degrees. Prefixes matched the starting lap
with Standard in 44, Once in 0 cases. Counting track, cut and inputs, the 19
Standard and 54 Once prefixes represent
17 and 54 different input
sequences, respectively. These observations describe selected pairs.
The qualifying originals represent 28 distinct Standard and
54 distinct Once laps, grouped by track, time and input digest.

The closest pair, selected after measuring the distances, was summer-1 replicate
7. At 1000 ms it differed by 0.284 mm and
0.00454 degrees after 8 different input ticks.
The next 1706 inputs agreed. Own times were
22062 and 22075 ms.
The exchanged laps were followed until completion or 24035 ms.
The [cut table](../../../../results/research/acg-followup/layouts/openings.csv) includes every eligible pair.

Among eligible pairs, 0 had identical suffixes after padding
with the last input through T + 2 s. In 108/108 whole swaps
the applied controls changed before the earlier of the run ending and the receiver's
original finish. Of 0 whole swaps finishing by T + 2 s,
0 also finished by T + 300 ms. Among the 108 near cases,
0 whole swaps finished. The whole replays impose no intermediate cutoff.

## Are the windows actually different?

Identical counts pairs with the same planned controls. Changed counts ticks whose
four-key patterns differ. Matches compare each arm's window with the starting lap.

| s | Identical | Median changed | Standard matches | Once matches |
| --- | ---: | ---: | ---: | ---: |
| 3 | 0 | 173.5 | 38 | 0 |
| 8 | 0 | 394.5 | 35 | 0 |

## Own and borrowed playback under a common guide

At each duration, apply the receiver's own or its partner's controls, then replan
using the named reference in all four prefix and window combinations. The guide
determines alignment, edit proposals and scoring jointly. All guides keep the same
source-based checkpoint times and final allowance of 300 ms. The two verified guides
contain privileged future information. Attempts stopped during playback retain all
three guide labels.

The primary comparison uses the starting lap (Source). N counts receivers, two per
eligible pair. D is the own-minus-borrowed gap in percentage points. Change is D(8)
minus D(3) in points. The last four rows show the two receiving directions and two
overlapping restrictions. Early cut means b at one or two seconds. Different requires
different windows at both durations.

| Group | N | Own 3 | Borr. 3 | D(3) | Own 8 | Borr. 8 | D(8) | Change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D2 | 16 | 16 | 11 | +31.2 | 16 | 0 | +100.0 | +68.8 |
| D4 | 14 | 14 | 6 | +57.1 | 14 | 0 | +100.0 | +42.9 |
| D5 | 12 | 7 | 5 | +16.7 | 9 | 2 | +58.3 | +41.7 |
| S1 | 6 | 6 | 0 | +100.0 | 6 | 0 | +100.0 | +0.0 |
| S2 | 16 | 16 | 0 | +100.0 | 16 | 0 | +100.0 | +0.0 |
| S3 | 14 | 14 | 12 | +14.3 | 14 | 1 | +92.9 | +78.6 |
| S6 | 2 | 0 | 0 | +0.0 | 1 | 0 | +50.0 | +50.0 |
| W2 | 16 | 16 | 16 | +0.0 | 16 | 10 | +37.5 | +37.5 |
| W4 | 12 | 11 | 11 | +0.0 | 11 | 3 | +66.7 | +66.7 |
| All | 108 | 100 | 61 | +36.1 | 103 | 16 | +80.6 | +44.4 |
| Standard | 54 | 50 | 36 | +25.9 | 51 | 10 | +75.9 | +50.0 |
| Once | 54 | 50 | 25 | +46.3 | 52 | 6 | +85.2 | +38.9 |
| Early cut | 100 | 94 | 58 | +36.0 | 96 | 16 | +80.0 | +44.0 |
| Different | 108 | 100 | 61 | +36.1 | 103 | 16 | +80.6 | +44.4 |

With a separate different-window filter at each duration, 108 and
108 receivers remained and the corresponding source gaps were
+36.1 and +80.6
points. Their denominators can differ.

### Three reference assignments

| Group | N | Own 3 | Borr. 3 | D(3) | Own 8 | Borr. 8 | D(8) | Change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Source | 108 | 100 | 61 | +36.1 | 103 | 16 | +80.6 | +44.4 |
| Standard | 108 | 103 | 60 | +39.8 | 103 | 16 | +80.6 | +40.7 |
| Once | 108 | 99 | 57 | +38.9 | 99 | 17 | +75.9 | +37.0 |

| Guide | s | N | Both | Own only | Borrowed only | Neither | Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Source | 3 | 108 | 57 | 43 | 4 | 4 | +36.1 |
| Source | 8 | 108 | 15 | 88 | 1 | 4 | +80.6 |
| Standard | 3 | 108 | 57 | 46 | 3 | 2 | +39.8 |
| Standard | 8 | 108 | 16 | 87 | 0 | 5 | +80.6 |
| Once | 3 | 108 | 54 | 45 | 3 | 6 | +38.9 |
| Once | 8 | 108 | 16 | 83 | 1 | 8 | +75.9 |

The Equal column gives each contributing layout the same weight. Min and Max are changes obtained by
omitting one contributing layout at a time, weighting retained pairs equally.

| Guide | Layouts | Pooled | Equal | Min | Max |
| --- | ---: | ---: | ---: | ---: | ---: |
| Source | 9 | +44.4 | +42.9 | +39.4 | +52.2 |
| Standard | 9 | +40.7 | +41.1 | +36.5 | +47.8 |
| Once | 9 | +37.0 | +27.1 | +27.7 | +44.6 |

### How often do guides coincide?

In 32 qualifying pairs Standard reproduced the starting
tape exactly. Once did so in 0. The table separates cases
with three different guide tapes from cases with only two distinct tapes. The split was
added after seeing the generation and qualification results. Other properties of the
pairs can differ as well.

| Group | N | Own 3 | Borr. 3 | D(3) | Own 8 | Borr. 8 | D(8) | Change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Three Source | 44 | 37 | 22 | +34.1 | 40 | 7 | +75.0 | +40.9 |
| Three Standard | 44 | 40 | 21 | +43.2 | 40 | 7 | +75.0 | +31.8 |
| Three Once | 44 | 37 | 18 | +43.2 | 36 | 8 | +63.6 | +20.5 |
| Two Source | 64 | 63 | 39 | +37.5 | 63 | 9 | +84.4 | +46.9 |
| Two Standard | 64 | 63 | 39 | +37.5 | 63 | 9 | +84.4 | +46.9 |
| Two Once | 64 | 62 | 39 | +35.9 | 63 | 9 | +84.4 | +48.4 |

## Identical handoff, different guide

Match uses the verified lap that supplied the fixed window. Other uses the remaining
verified lap. For borrowed playback this is donor versus receiver, the primary crossed
comparison. For own playback the roles reverse. Gap is Match minus Other, in points.
M only and O only count discordant pairs. Any counts a change across any of the
three guides, including Source, at fixed assigned handoff.

| Window | s | N | Match | Other | Both | M only | O only | Neither | Gap | Any |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Own | 3 | 108 | 101 | 101 | 95 | 6 | 6 | 1 | +0.0 | 12 |
| Own | 8 | 108 | 101 | 101 | 96 | 5 | 5 | 2 | +0.0 | 14 |
| Borrowed | 3 | 108 | 59 | 58 | 50 | 9 | 8 | 41 | +0.9 | 20 |
| Borrowed | 8 | 108 | 17 | 16 | 14 | 3 | 2 | 89 | +0.9 | 6 |

Across 432 scheduled assignments, 52 changed finish status
under at least one guide. 11 were stopped early and
0 finished during playback, before any opportunity for
the guide to act. The [handoff table](../../../../results/research/acg-followup/layouts/handoffs.csv)
preserves those assignments. Matching handoff digests and draws do not establish
equality of every hidden simulation state. Post-hoc selection of a successful guide
would require knowing its outcome.

| Window | s | Comparison | Both | First only | Second only | Neither | Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Own | 3 | matching vs other | 95 | 6 | 6 | 1 | +0.0 |
| Own | 3 | standard vs once | 95 | 8 | 4 | 1 | +3.7 |
| Own | 3 | standard vs source | 99 | 4 | 1 | 4 | +2.8 |
| Own | 3 | once vs source | 96 | 3 | 4 | 5 | -0.9 |
| Own | 3 | matching vs source | 98 | 3 | 2 | 5 | +0.9 |
| Own | 3 | other vs source | 97 | 4 | 3 | 4 | +0.9 |
| Own | 8 | matching vs other | 96 | 5 | 5 | 2 | +0.0 |
| Own | 8 | standard vs once | 96 | 7 | 3 | 2 | +3.7 |
| Own | 8 | standard vs source | 100 | 3 | 3 | 2 | +0.0 |
| Own | 8 | once vs source | 95 | 4 | 8 | 1 | -3.7 |
| Own | 8 | matching vs source | 97 | 4 | 6 | 1 | -1.9 |
| Own | 8 | other vs source | 98 | 3 | 5 | 2 | -1.9 |
| Borrowed | 3 | matching vs other | 50 | 9 | 8 | 41 | +0.9 |
| Borrowed | 3 | standard vs once | 50 | 10 | 7 | 41 | +2.8 |
| Borrowed | 3 | standard vs source | 55 | 5 | 6 | 42 | -0.9 |
| Borrowed | 3 | once vs source | 53 | 4 | 8 | 43 | -3.7 |
| Borrowed | 3 | matching vs source | 54 | 5 | 7 | 42 | -1.9 |
| Borrowed | 3 | other vs source | 54 | 4 | 7 | 43 | -2.8 |
| Borrowed | 8 | matching vs other | 14 | 3 | 2 | 89 | +0.9 |
| Borrowed | 8 | standard vs once | 14 | 2 | 3 | 89 | -0.9 |
| Borrowed | 8 | standard vs source | 15 | 1 | 1 | 91 | +0.0 |
| Borrowed | 8 | once vs source | 14 | 3 | 2 | 89 | +0.9 |
| Borrowed | 8 | matching vs source | 15 | 2 | 1 | 90 | +0.9 |
| Borrowed | 8 | other vs source | 14 | 2 | 2 | 90 | +0.0 |

## Search stages, gains and work

Early and Play refer to a deadline stop or finish during playback. First and Later
are an empty first or subsequent pool. Limit is an unfinished pass at the final cap.
End is a finish under newly chosen controls. These six columns partition each row.
Wins count finishes faster than T. Gain in ms sums savings with failures and all
non-improvements counted as zero.

| Guide | s | Window | Early | Play | First | Later | Limit | End | Wins | ms | Steps |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Source | 3 | Own | 0 | 0 | 0 | 5 | 3 | 100 | 6 | 23 | 952,298,457 |
| Source | 3 | Borrowed | 0 | 0 | 3 | 34 | 10 | 61 | 1 | 2 | 813,595,371 |
| Source | 8 | Own | 0 | 0 | 0 | 3 | 2 | 103 | 5 | 26 | 676,670,329 |
| Source | 8 | Borrowed | 11 | 0 | 52 | 27 | 2 | 16 | 0 | 0 | 217,674,998 |
| Standard | 3 | Own | 0 | 0 | 0 | 1 | 4 | 103 | 6 | 40 | 958,315,689 |
| Standard | 3 | Borrowed | 0 | 0 | 3 | 32 | 13 | 60 | 0 | 0 | 820,345,188 |
| Standard | 8 | Own | 0 | 0 | 0 | 2 | 3 | 103 | 6 | 38 | 678,163,159 |
| Standard | 8 | Borrowed | 11 | 0 | 52 | 27 | 2 | 16 | 0 | 0 | 217,778,127 |
| Once | 3 | Own | 0 | 0 | 0 | 9 | 0 | 99 | 3 | 27 | 945,107,790 |
| Once | 3 | Borrowed | 0 | 0 | 3 | 37 | 11 | 57 | 2 | 8 | 814,513,737 |
| Once | 8 | Own | 0 | 0 | 0 | 6 | 3 | 99 | 3 | 27 | 673,060,827 |
| Once | 8 | Borrowed | 11 | 0 | 52 | 24 | 4 | 17 | 0 | 0 | 224,912,437 |

Act requires at least one new commitment. Tape is equality between the planned window
and the guide at those ticks. Prefix requires a reached handoff and a match from tick
zero. No search counts missing handoffs. Short counts guides whose last point is more
than four seconds before the final limit. The audit found 0
decision pools beyond the last possible guide match, of which
0 were empty.

| Guide | s | Window | N | Act | Tape | Prefix | No search | Short |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Source | 3 | Own | 108 | 108 | 38 | 38 | 0 | 0 |
| Source | 3 | Borrowed | 108 | 105 | 38 | 0 | 0 | 0 |
| Source | 8 | Own | 108 | 108 | 35 | 35 | 0 | 0 |
| Source | 8 | Borrowed | 108 | 45 | 35 | 0 | 11 | 0 |
| Standard | 3 | Own | 108 | 108 | 54 | 54 | 0 | 0 |
| Standard | 3 | Borrowed | 108 | 105 | 54 | 0 | 0 | 0 |
| Standard | 8 | Own | 108 | 108 | 54 | 54 | 0 | 0 |
| Standard | 8 | Borrowed | 108 | 45 | 54 | 0 | 11 | 0 |
| Once | 3 | Own | 108 | 108 | 54 | 54 | 0 | 0 |
| Once | 3 | Borrowed | 108 | 105 | 54 | 0 | 0 | 0 |
| Once | 8 | Own | 108 | 108 | 54 | 54 | 0 | 0 |
| Once | 8 | Borrowed | 108 | 45 | 54 | 0 | 11 | 0 |

### Separate accounting for the three phases

The first Calls and Replay columns count the original verification requests and the
explicit replay steps at acquisition. The second pair records the extra independent
processes using the same engine. Late counts successful recordings with any strict
source checkpoint deadline violation. Whole playback used no such deadline.

| Stage | Jobs | Metered | Calls | Replay | Calls | Replay | Late |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Generation | 144 | 1,687,016,812 | 120 | 2,797,799 | 120 | 8,389,000 | 0 |
| Qualification | 72 | 5,379,742 | 108 | 2,496,834 | 108 | 7,486,576 | 0 |
| Recovery | 1296 | 7,992,436,109 | 834 | 19,352,276 | 834 | 58,016,224 | 0 |

Recovery used 89,838,912 steps to construct all three traces,
9,186,948 to play the assigned inputs and 7,893,410,249
for proposals and commitments. The maximum charged attempt used 14,973,699
of 20 million steps. Game-verifier internals and nonphysics costs are outside
the meter. See the [summary](../../../../results/research/acg-followup/layouts/summary.json)
for every direction and layout, exclusions, exact paired outcomes, sensitivity and
crossing counts. [Independent checks](independent-review.md) describe the reduced evidence.
This is a conditional comparison within a single offline game and selection mechanism.
It cannot establish an optimal guide or general transfer threshold.
