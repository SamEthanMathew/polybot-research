# Moving four borrowed seconds within a fixed eight-second window

All comparisons were scheduled for release at b + 8 s with the same reference, stream,
checkpoint schedule and finish limit. O means the receiver's controls, B the other car's,
at the original ticks. Each letter covers four seconds. OB borrows late, BO early.
We ran 488 new mixed windows on the 244 original receiving prefixes and used their 488
archived OO and BB controls. Before running any mixed window, 20 historical checks
reproduced the recorded paths, charges, outcomes and handoff measures.

## Does placement matter under the same scheduled time to search?

The main OB minus BO difference was +62.70 percentage points.
Tracks weighted equally gave +56.67 points.
Omitting any one track gave +58.33 to +65.82.
Each row gives counts, with a gap in percentage points. The last four counts partition
the same receivers by whether OB and BO finished. Each of the 244 receivers
had at least one different control tick in each block. We added the last three groups
after seeing the results. They compare the number of changed ticks in the two blocks.
A tick counts once if any key differs. They regroup the same assignments.
A further post-hoc check gave equal weight to the seven track-specific Standard
prefix groups, retaining both receivers in every pair. It gave +51.68 points.
The groups use track, tick and input digest. Ignoring track leaves
6 different Standard control sequences.

| Group | N | OO | OB | BO | BB | Both | OB only | BO only | Neither | Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Desert 1 | 60 | 60 | 45 | 6 | 7 | 4 | 41 | 2 | 13 | +65.0 |
| Summer 5 | 76 | 76 | 60 | 5 | 3 | 5 | 55 | 0 | 16 | +72.4 |
| Summer 7 | 48 | 39 | 35 | 11 | 12 | 8 | 27 | 3 | 10 | +50.0 |
| Winter 3 | 46 | 38 | 31 | 0 | 0 | 0 | 31 | 0 | 15 | +67.4 |
| Winter 5 | 14 | 7 | 5 | 1 | 1 | 1 | 4 | 0 | 9 | +28.6 |
| Standard | 122 | 116 | 89 | 14 | 13 | 10 | 79 | 4 | 29 | +61.5 |
| Once | 122 | 104 | 87 | 9 | 10 | 8 | 79 | 1 | 34 | +63.9 |
| All | 244 | 220 | 176 | 23 | 23 | 18 | 158 | 5 | 63 | +62.7 |
| More late | 166 | 151 | 120 | 20 | 19 | 15 | 105 | 5 | 41 | +60.2 |
| Same count | 2 | 2 | 1 | 0 | 0 | 0 | 1 | 0 | 1 | +50.0 |
| More early | 76 | 67 | 55 | 3 | 4 | 3 | 52 | 0 | 21 | +68.4 |

The [secondary contrasts](additional-comparisons.md) also hold the planned tape fixed
and interchange prefixes. Under this regrouping 19 finished in both conditions,
157 only in OB, 4 only in BO and 64 in neither.
Both groupings have the same marginal rates. Summing the two directions in each of the
122 pairs, OB finished more often in
102 pairs and BO in 0. There were
20 ties. These are dependent contrasts on the same pairs.

## What actually changed?

Planned controls differed on a median of 157.5 ticks in the early block and
249 ticks in the late block across 122 pairs. The respective ranges
were 9 to 1073 and 15 to 2240.
The two mixed tapes within a pair each occur in both assignments. A deadline can
still truncate actual playback. An identical-block control is preserved wherever
present. We verified 0 redundant assignments with identical
planned window and prefix against an earlier cell in the same set of four.

Full counts receivers who executed all 4,000 borrowed ticks. The following three
columns give total, minimum and median borrowed ticks. The next three summarize
executed ticks differing from the original receiver controls. Source counts planned
windows identical to the original starting lap.

| Order | Full | Ticks | Min | Median | Unchanged | Median changed | Changes | Source |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BO | 244 | 976,000 | 4000 | 4000.0 | 0 | 157.5 | 42,828 | 0 |
| OB | 244 | 976,000 | 4000 | 4000.0 | 0 | 249.0 | 87,816 | 0 |

## Finishing, time gain and work

Early is a playback deadline stop. First and Later are empty pools. Limit is a final
timeout. In play covers finishes up to and including the planned release. In search counts later finishes.
Wins count faster laps than T. The ms column sums retained gains with zeros for
slower laps, ties and failures. Steps include reference, playback, proposals and
commitment physics. A finish may escape the legacy rule if a checkpoint is crossed
on the first late tick. We checked successful recordings separately for this.

| Order | Early | First | Later | Limit | In play | In search | Wins | ms | Steps |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| OO | 0 | 0 | 13 | 11 | 0 | 220 | 16 | 122 | 3,066,523,167 |
| OB | 0 | 10 | 34 | 24 | 0 | 176 | 11 | 123 | 2,719,761,310 |
| BO | 5 | 143 | 48 | 25 | 0 | 23 | 0 | 0 | 691,057,821 |
| BB | 6 | 140 | 49 | 26 | 0 | 23 | 0 | 0 | 680,296,344 |

If the offline researcher can keep an earlier lap before the intervention, improving
the receiver's known solution and improving the fastest of T and both solutions give
the following counts. An earlier lap may be incompatible once new inputs are executed.

| Order | Beats own | Beats best prior |
| --- | ---: | ---: |
| OO | 88 | 13 |
| OB | 64 | 9 |
| BO | 5 | 0 |
| BB | 3 | 0 |

## Joint outcomes

Each bit is a finish in order OO, OB, BO, BB.

| Pattern | N | Pattern | N | Pattern | N | Pattern | N |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0000 | 10 | 0100 | 12 | 1000 | 51 | 1100 | 138 |
| 0001 | 0 | 0101 | 2 | 1001 | 2 | 1101 | 6 |
| 0010 | 0 | 0110 | 0 | 1010 | 2 | 1110 | 8 |
| 0011 | 0 | 0111 | 0 | 1011 | 3 | 1111 | 10 |

One-block changes, with the double change and placement contrast for reference.
Each row holds the receiver fixed. Gaps are percentage points for first minus second.

| Contrast | Both | First only | Second only | Neither | Gap |
| --- | ---: | ---: | ---: | ---: | ---: |
| BO-OO | 23 | 0 | 197 | 24 | -80.7 |
| BB-OB | 18 | 5 | 158 | 63 | -62.7 |
| OB-OO | 162 | 14 | 58 | 10 | -18.0 |
| BB-BO | 13 | 10 | 10 | 211 | +0.0 |
| OB-BO | 18 | 158 | 5 | 63 | +62.7 |
| BB-OO | 21 | 2 | 199 | 22 | -80.7 |

On the observed finish-rate scale the interaction BB − OB − BO + OO was
+18.03 percentage points. This arithmetic contrast
does not isolate a physical effect. The controls, road segment and intermediate states
change with placement. The early and late blocks can differ in the number of changed
keys although the schedule assigns exactly four seconds to each.

## Checks

The 20 repeated controls used 131,884,690 metered steps and the 488 mixed windows
used 3,410,819,131, excluding generation, verification and overhead. All
199 new mixed-window finishes were verified twice in the same
engine, once in a fresh process. The extra verification replay used
21,403,880 steps. The game verifier's own cost is opaque. We did
not independently validate every rejected rollout. Controls add no cases. All 244
receivers were kept even when the car stopped before release. No population sampling
or equal-work advantage is assumed.

The [protocol](protocol.md), [independent checks](independent-review.md),
[per-receiver data](../../../../results/research/acg-followup/placement/receivers.csv) and
[summary](../../../../results/research/acg-followup/placement/summary.json) document the
study. It used the offline worker only.
