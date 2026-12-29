# Changing the recovery stream after the same inputs

This [supplementary experiment](streams-plan.md) followed the original [Fastest results](report.md).
Each round uses the same 69 selected pairs, eight assignments per pair and starting guide. The only
change is the common stream of proposals used for replanning within a pair. Round 0 is the earlier search.
The other rounds test three new streams. Every scheduled cell remains, including playback exits.

## Two predictions

The prediction that Last would lead First in every additional round was
**supported**. The predicted positive margin for one fixed Last
assignment per pair against a stream-specific First assignment was
**supported**. Its sum was 9 finishes over all four rounds and
14 using just the additional rounds. The latter calculation is supplementary.

OO, OB, BO and BB keep both blocks own, borrow late, borrow early or borrow both, respectively.
Free, Both, First and Last are the best finish counts in hindsight out of 138 receiving cases.
The next three columns compare Last with First by pair. Gap is their difference in percentage points.

| Round | OO | OB | BO | BB | Free | Both | First | Last | L wins | Tie | F wins | Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 122 | 44 | 5 | 8 | 127 | 75 | 75 | 99 | 24 | 45 | 0 | 17.39 |
| 1 | 120 | 46 | 6 | 6 | 126 | 73 | 73 | 97 | 24 | 45 | 0 | 17.39 |
| 2 | 124 | 47 | 6 | 8 | 129 | 76 | 76 | 100 | 24 | 45 | 0 | 17.39 |
| 3 | 123 | 38 | 4 | 7 | 127 | 72 | 72 | 93 | 21 | 48 | 0 | 15.22 |

## What the fixed rules did

Use the original [donor choices](../../../../results/research/acg-followup/fast/decisions.json) in every
round. Rescue counts pairs where Last permits two finishes, First does not and Fast attains two.
Coin is the exact fair-coin expectation. Costs are in millions of steps, including direct checks of
the selected finishes. Each use of Probe pays the full cost of both original probes. Each round is
priced separately. The three rounds did not require rerunning the physical probes.

| Round | Own | Coin | Fast | Probe | Rescue | Own cost | Fast cost | Probe cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 122 | 83 | 88 | 82 | 17 | 984.59 | 862.35 | 851.74 |
| 1 | 120 | 83 | 83 | 90 | 14 | 994.96 | 900.85 | 927.78 |
| 2 | 124 | 85.5 | 90 | 86 | 18 | 996.18 | 912.41 | 920.51 |
| 3 | 123 | 80.5 | 81 | 83 | 12 | 991.24 | 883.26 | 891.29 |

## Unknown stream and a fixed assignment

For each pair choose a joint assignment after seeing the whole specified set of rounds. Keep the same
two windows even in the round least favourable to this assignment compared with the best reply for
that round. Maximise this worst difference. The reply can vary by round. The Fast and Probe rows use
the previously fixed choices instead of maximising. The middle five columns count pairs at each margin.

| Rounds | Fixed | Reply | -2 | -1 | 0 | 1 | 2 | Sum |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0–3 | Last | First | 0 | 4 | 52 | 13 | 0 | 9 |
| 0–3 | First | Last | 0 | 34 | 35 | 0 | 0 | -34 |
| 0–3 | Fast | First | 0 | 8 | 55 | 6 | 0 | -2 |
| 0–3 | Probe | First | 1 | 10 | 50 | 8 | 0 | -4 |
| 1–3 | Last | First | 0 | 2 | 51 | 16 | 0 | 14 |
| 1–3 | First | Last | 0 | 31 | 38 | 0 | 0 | -31 |
| 1–3 | Fast | First | 0 | 7 | 54 | 8 | 0 | 1 |
| 1–3 | Probe | First | 0 | 10 | 47 | 12 | 0 | 2 |

The summed margin is exact if each pair can face its own adverse round. To see this, fix the assignments.
Each pair can reach its own minimum simultaneously. The worst total is the sum of the minima. Each fixed
assignment can then maximise its own minimum without restricting any other pair. This proves the result
by taking those maximisers together. Last and First use hindsight about the set of rounds. The bound
does not extend to other random streams or imply a single difficult round for all cases.

## Transferring the choices from round 0

F2 and L2 count choices that finish both out of 552 possible joint choices for each constraint. Uniform
gives the sum of expected individual finishes when sampling a legal assignment uniformly within each
pair. This mean agrees for both constraints. F kept and L kept use a uniform draw from the original
maximisers on each pair, with no access to the new outcomes. Each gap is the difference from maximising
anew in that round. Values here are rounded. The case file retains exact fractions.

| Round | F2 | L2 | Uniform | F kept | L kept | F gap | L gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 22 | 52 | 44.75 | 75.00 | 99.00 | 0.00 | 0.00 |
| 1 | 17 | 49 | 44.50 | 64.67 | 85.25 | 8.33 | 11.75 |
| 2 | 23 | 55 | 46.25 | 67.33 | 90.83 | 8.67 | 9.17 |
| 3 | 17 | 45 | 43.00 | 63.75 | 86.00 | 8.25 | 7.00 |

The [additional decomposition](../layouts/sharing-counts-note.md) was specified during collection.
Where only Last can finish both, the first blocks must be either both own or both crossed. Among Own,
both endings may work or exactly one works. Fast and Probe here count correct choices only in the latter
subset. Plus minus Minus equals L2 minus F2 by the [product identity](../layouts/sharing-counts-report.md).

| Round | Last wins | Own | Cross | Either | One | Fast | Probe | Plus | Minus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 24 | 24 | 0 | 5 | 19 | 12 | 9 | 31 | 1 |
| 1 | 24 | 24 | 0 | 8 | 16 | 6 | 13 | 33 | 1 |
| 2 | 24 | 24 | 0 | 9 | 15 | 9 | 9 | 33 | 1 |
| 3 | 21 | 21 | 0 | 6 | 15 | 6 | 9 | 28 | 0 |

## Stability

The numbers of cells with 0, 1, 2, 3 and 4 successes were 335, 23, 29, 27, 138.
Of 552 cells, 79 changed success status. The direction of the comparison changed in
15 pairs including shifts to or from ties. Of these, 0 had a strict
win for each constraint at least once.

R0 to R3 are differences in optimal counts, Last minus First. The next four columns are each track's
contribution to the fixed margins using all four rounds. The last two columns count changed cells and
changed pair directions. Only represented tracks enter this table.

| Track | Pairs | R0 | R1 | R2 | R3 | Last | First | Fast | Probe | Cells | Pairs changed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D1 | 6 | 1 | 1 | 1 | 2 | 0 | -2 | 0 | -2 | 7 | 2 |
| D2 | 7 | 2 | 2 | 4 | 3 | 0 | -5 | -2 | -2 | 19 | 5 |
| D4 | 7 | 4 | 5 | 5 | 4 | 4 | -5 | 2 | 2 | 3 | 1 |
| D5 | 3 | 1 | 1 | 1 | 0 | -3 | -3 | -3 | -3 | 10 | 2 |
| S1 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 |
| S2 | 8 | 3 | 3 | 3 | 3 | 3 | -3 | 1 | 2 | 0 | 0 |
| S3 | 6 | 2 | 1 | 1 | 1 | 1 | -2 | 0 | 1 | 1 | 1 |
| S5 | 6 | 6 | 6 | 6 | 5 | 3 | -6 | 2 | 1 | 9 | 1 |
| S6 | 3 | 0 | 1 | 0 | 0 | -1 | -2 | -1 | -1 | 9 | 1 |
| W2 | 7 | 3 | 3 | 3 | 3 | 2 | -4 | 0 | 1 | 14 | 0 |
| W4 | 6 | 1 | 1 | 0 | 0 | 0 | -1 | -1 | -2 | 4 | 1 |
| W5 | 6 | 1 | 0 | 0 | 0 | 0 | -1 | 0 | -1 | 2 | 1 |
| All | 69 | 24 | 24 | 24 | 21 | 9 | -34 | -2 | -4 | 79 | 15 |

## Collection and checks

The 1,656 additional jobs included 102 playback exits. There were 535
finishes with 0 late checkpoint crossings on successes. Directly charged work was
6,742,174,868 steps including 55,784,341 steps for explicit checks. The reserve was
12,364,247,928. All handoffs and source-guide scores were checked against the original assignments.
The game verifier's internal steps are outside the meter. Rechecking the same inputs under the same
game logic cannot validate a claim about different states or independently sampled tracks.

The reduced files include [individual assignments](../../../../results/research/acg-followup/fast/streams-cells.csv),
[pair and round data](../../../../results/research/acg-followup/fast/streams-cases.csv) and
[worst cases](../../../../results/research/acg-followup/fast/streams-witnesses.csv).
In those files the two letters of a window give the absolute suppliers. A slash separates the
assignment on A from that on B. The eight binary digits in each mask follow AA, AB, BA, BB
for opening A and then the same order on B. Margin ties use lexical assignment order and the earliest
adverse round. These 69 pairs reuse the original 18 Standard and 69 Once prefixes.
