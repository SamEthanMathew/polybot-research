# The opening that takes the faster lap's controls

This [supplementary description](recipient-note.md) followed all original results. We recorded it
during collection of the later rounds, before inspecting their outcomes. No additional laps or
searches enter. The [recipients](../../../../results/research/acg-followup/fast/recipient-cases.csv)
are selected by the two previously saved times. R0 through R3 use the same 69 Fastest pairs.

## Which attempt finishes?

The faster solution (A on ties) donates a block. Donor counts its finishes keeping both blocks own.
Only the other opening is compared in the remaining columns. It can keep both blocks own, take
the donor's first four seconds (Early) or the donor's last four (Late). The last four columns
show wins and losses for Late against Early and against Own. Each discordant pair counts once
in its comparison. The donor's contribution cancels.

| Set | N | Donor | Own | Early | Late | L only | E only | L vs O | O vs L |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | 122 | 113 | 107 | 9 | 89 | 82 | 2 | 9 | 27 |
| Nine | 54 | 52 | 51 | 8 | 24 | 18 | 2 | 2 | 29 |
| R0 | 69 | 66 | 56 | 3 | 22 | 20 | 1 | 4 | 38 |
| R1 | 69 | 61 | 59 | 4 | 22 | 20 | 2 | 2 | 39 |
| R2 | 69 | 64 | 60 | 4 | 26 | 23 | 1 | 4 | 38 |
| R3 | 69 | 65 | 58 | 1 | 16 | 15 | 0 | 3 | 45 |

## Is a finish useful to the editor?

Improve, Pair and Extra count finishes beating successively stronger targets. Improve beats the
recipient's saved time. Pair beats both saved times. Extra also beats any finish after keeping
both recipient blocks and replanning. In each case ms sums the positive improvements against
that target. Column T is a separate check of how often the recipient beat the starting lap.
This last comparison was added after inspecting the original recipient results. Its starting
lap need not share the chosen opening. The pair's best saved time need not be the best known
time on the track. Cost charges just the recipient attempt, including direct replay checks,
in millions of steps. Trying Own and a substitution incurs both charges.

| Set | Trial | Fin | Improve | ms | Pair | ms | Extra | ms | T | Cost |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | Own | 107 | 55 | 3109 | 28 | 689 | 0 | 0 | 7 | 1552.08 |
| Five | Early | 9 | 2 | 65 | 0 | 0 | 0 | 0 | 0 | 335.24 |
| Five | Late | 89 | 45 | 2625 | 16 | 388 | 10 | 222 | 3 | 1404.80 |
| Nine | Own | 51 | 33 | 958 | 5 | 119 | 0 | 0 | 2 | 342.66 |
| Nine | Early | 8 | 3 | 48 | 0 | 0 | 0 | 0 | 0 | 106.96 |
| Nine | Late | 24 | 7 | 225 | 1 | 1 | 1 | 1 | 0 | 249.05 |
| R0 | Own | 56 | 28 | 1336 | 2 | 58 | 0 | 0 | 0 | 487.48 |
| R0 | Early | 3 | 1 | 35 | 0 | 0 | 0 | 0 | 0 | 123.59 |
| R0 | Late | 22 | 9 | 838 | 2 | 99 | 2 | 66 | 0 | 365.24 |
| R1 | Own | 59 | 31 | 1247 | 4 | 112 | 0 | 0 | 0 | 500.62 |
| R1 | Early | 4 | 2 | 179 | 0 | 0 | 0 | 0 | 0 | 122.58 |
| R1 | Late | 22 | 9 | 825 | 4 | 141 | 3 | 66 | 0 | 406.51 |
| R2 | Own | 60 | 33 | 1609 | 0 | 0 | 0 | 0 | 0 | 499.26 |
| R2 | Early | 4 | 2 | 60 | 1 | 9 | 1 | 9 | 0 | 122.03 |
| R2 | Late | 26 | 11 | 564 | 3 | 119 | 3 | 119 | 0 | 415.49 |
| R3 | Own | 58 | 32 | 1385 | 2 | 19 | 0 | 0 | 0 | 488.15 |
| R3 | Early | 1 | 1 | 14 | 0 | 0 | 0 | 0 | 0 | 122.67 |
| R3 | Late | 16 | 4 | 233 | 1 | 6 | 1 | 6 | 0 | 380.17 |

## Did the earlier winners carry over?

Choose uniformly among each pair's original winners on that side. Compare the exact expected
finish counts for Last and First by pair. L wins, Ties and F wins sum to 69. For each side
take the worst and best number of finishes available from the original ties in this round,
summing over pairs. Low subtracts the maximum for First from the minimum for Last. High
reverses the endpoints. These bounds include every tie choice. Picking the extreme values can
require seeing the outcomes and changing the tie choices between rounds.

| Round | L wins | Ties | F wins | F min | F max | L min | L max | Low | High |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 24 | 45 | 0 | 75 | 75 | 99 | 99 | 24 | 24 |
| 1 | 28 | 39 | 2 | 57 | 70 | 81 | 91 | 11 | 34 |
| 2 | 31 | 38 | 0 | 59 | 73 | 84 | 98 | 11 | 39 |
| 3 | 30 | 39 | 0 | 53 | 71 | 79 | 92 | 8 | 39 |

## Overlap in openings

Match track, cut tick and digest of applied controls against all openings on Five and Nine
regardless of role. Of 18 Standard and 69 Once
openings in the Fastest study, 12 and 0 respectively
had an earlier match. Repeated includes every pair with a match on either opening. R0 through
R3 show the difference in allowable finishes, Last minus First in each round. Both groups
reuse known tracks.

| History | Pairs | R0 | R1 | R2 | R3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Repeated | 57 | 21 | 23 | 22 | 19 |
| Other | 12 | 3 | 1 | 2 | 2 |

All four comparisons reuse measured outcomes. They give no sampling distribution for other
tracks and no assurance of savings in real search time.
