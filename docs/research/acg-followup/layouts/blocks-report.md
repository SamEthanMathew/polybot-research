# Moving the borrowed block to the other half on nine further tracks

This [follow-up](blocks-plan.md) used all 108 receivers from the [additional panel](protocol.md).
The earlier five-track comparison motivated this analysis. The final handoff is scheduled for
b + 8 seconds in each condition. O means own and B borrowed, four seconds at a time.
OB borrows late. BO borrows early. Each block uses its original ticks.

## Paired outcomes

The late minus early difference was +35.19 percentage points.
Summing across both receivers within each of 54 pairs, late produced more finishes in
30, early produced more in 2 and 22 tied.
Equal track weights gave +33.43 points. Leaving out one track at a time
gave +28.72 to +38.04. Weighting the 19 track-specific
Standard prefix groups equally gave +20.93 points.

| Track | N | OO | OB | BO | BB | Both | OB only | BO only | Neither | Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D2 | 16 | 16 | 4 | 0 | 0 | 0 | 4 | 0 | 12 | +25.0 |
| D4 | 14 | 14 | 11 | 0 | 0 | 0 | 11 | 0 | 3 | +78.6 |
| D5 | 12 | 9 | 7 | 2 | 2 | 1 | 6 | 1 | 4 | +41.7 |
| S1 | 6 | 6 | 3 | 0 | 0 | 0 | 3 | 0 | 3 | +50.0 |
| S2 | 16 | 16 | 4 | 0 | 0 | 0 | 4 | 0 | 12 | +25.0 |
| S3 | 14 | 14 | 5 | 1 | 1 | 0 | 5 | 1 | 8 | +28.6 |
| S6 | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 2 | +0.0 |
| W2 | 16 | 16 | 13 | 10 | 10 | 8 | 5 | 2 | 1 | +18.8 |
| W4 | 12 | 11 | 5 | 1 | 3 | 1 | 4 | 0 | 7 | +33.3 |

In every row Both through Neither partition outcomes of the two mixed orders. The first
two columns of finish counts in the next table refer to these orders. They sum across
the same receivers except in the last row. Same tape holds the scheduled mixture fixed
and switches receivers. Early cut retains openings of one or two seconds. Both changed
requires some difference in each block. The next three groups compare changed tick counts.
Full borrowed requires playing all borrowed ticks in both conditions. Full window requires
all eight seconds in both at a fixed receiver. Instead holding the planned tape fixed
and requiring complete playback on both receivers gives 46 and 14
finishes in a different group of 95 comparisons. These restrictions are post hoc.

| Group | N | OB | BO | Both | OB only | BO only | Neither | Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 108 | 52 | 14 | 10 | 42 | 4 | 52 | +35.2 |
| Standard | 54 | 29 | 6 | 5 | 24 | 1 | 24 | +42.6 |
| Once | 54 | 23 | 8 | 5 | 18 | 3 | 28 | +27.8 |
| Early cut | 100 | 52 | 14 | 10 | 42 | 4 | 44 | +38.0 |
| Both changed | 108 | 52 | 14 | 10 | 42 | 4 | 52 | +35.2 |
| More late | 54 | 18 | 1 | 1 | 17 | 0 | 36 | +31.5 |
| Equal | 0 | 0 | 0 | 0 | 0 | 0 | 0 | --- |
| More early | 54 | 34 | 13 | 9 | 25 | 4 | 16 | +38.9 |
| Full borrowed | 108 | 52 | 14 | 10 | 42 | 4 | 52 | +35.2 |
| Full window | 95 | 45 | 14 | 10 | 35 | 4 | 46 | +32.6 |
| Same tape | 108 | 52 | 14 | 10 | 42 | 4 | 52 | +35.2 |

## Costs and exposure

Exit is a playback stop. First and Later identify empty pools. Limit indicates a final timeout.
Fin counts all verified finishes. T counts improvements over the starting time. I and ms
give the count and summed improvement over the best compatible prior lap. Best permits
restarting and compares with all three earlier laps. Steps are millions of search ticks.

| Order | Exit | First | Later | Limit | Fin | T | I | ms | Best | Steps |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| OO | 0 | 0 | 3 | 2 | 103 | 5 | 33 | 751 | 4 | 676.67 |
| OB | 0 | 15 | 27 | 14 | 52 | 0 | 6 | 200 | 0 | 530.90 |
| BO | 13 | 49 | 28 | 4 | 14 | 0 | 4 | 72 | 0 | 224.68 |
| BB | 11 | 52 | 27 | 2 | 16 | 0 | 2 | 14 | 0 | 217.67 |

Full counts receivers executing 4,000 borrowed ticks. The next three columns describe
borrowed ticks. Same counts receivers executing no changed tick and the final four columns
summarize ticks actually changed relative to own playback. The full sensitivity and all
16 patterns of the four outcomes are in the
[summary](../../../../results/research/acg-followup/layouts/blocks/summary.json).

| Order | Full | Min | Median | Total | Same | Min | Median | Max | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| OB | 108 | 4000 | 4000.0 | 432,000 | 0 | 35 | 237.5 | 1380 | 31,872 |
| BO | 108 | 4000 | 4000.0 | 432,000 | 0 | 27 | 198.0 | 957 | 24,576 |

Collecting the 216 new attempts cost 755,579,479 steps plus 6,376,388
direct replay steps and 132 verifier calls. The number of successful recordings
with a strict checkpoint violation was 0. OO and BB are
reused outcomes from the same generation pairs. The fixed schedule does not hold the actual
keys, road geometry, intermediate states or compute costs constant.

See [the 108 receivers](../../../../results/research/acg-followup/layouts/block-cases.csv)
for stages, charges and the four outcome bits in OO, OB, BO, BB order.
