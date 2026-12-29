# Could both openings keep their lap times?

This [supplementary comparison](sharing-times-plan.md) holds the trials and game deadlines fixed. It
asks whether changing which four seconds both openings must share can sacrifice speed even when no
finish has to be lost. The earlier search outcomes were known. The faster starting laps, when
included, are a separate set. The alternative guides reuse the same nine-track cases.

## Preserving finishes

For every assignment sharing the first block, can one sharing the last retain every finish on the
same opening? Any single successful opening can be retained by giving it the identical window and
giving the other opening the required common block. Only joint success can distinguish the
constraints. Last only indicates that replacement works in that direction alone. Equal means it
works in both directions.

| Set | Guide | Pairs | Last only | Equal | First only | Neither |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Five | Start | 122 | 79 | 43 | 0 | 0 |
| Nine | Start | 54 | 22 | 32 | 0 | 0 |
| Nine | Std | 54 | 23 | 31 | 0 | 0 |
| Nine | Once | 54 | 18 | 35 | 1 | 0 |
| Fastest | Start | 69 | 24 | 45 | 0 | 0 |

## Preserving times

Now a replacement must also be at least as fast on every opening that finished. L only means Last
can replace every First outcome, while First cannot do the converse. Neither means each leaves at
least one target pair that the other cannot reach. Equal permits replacement in both directions.
Free counts pairs with any finish on both openings. Among these, First and Last count how often a
shared block can give both openings their individual fastest times in this experiment.

| Set | Guide | Pairs | L only | Equal | F only | Neither | Free | First | Last |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | Start | 122 | 95 | 20 | 4 | 3 | 113 | 10 | 53 |
| Nine | Start | 54 | 30 | 21 | 3 | 0 | 52 | 4 | 15 |
| Nine | Std | 54 | 30 | 20 | 3 | 1 | 52 | 4 | 11 |
| Nine | Once | 54 | 25 | 24 | 3 | 2 | 48 | 4 | 13 |
| Fastest | Start | 69 | 25 | 42 | 1 | 1 | 59 | 3 | 11 |

## Allowing a delay

For each source choice minimise the worst delay over the replacements. Then take the largest such
delay over source choices. The first four numbers replace First by Last, then the reverse. Later
counts pairs needing a strictly positive finite delay, Lost counts those requiring loss of a finish.
Max is the largest finite delay in ms. Ties cost zero. In the case file a blank delay means a lost
finish.

| Set | Guide | L zero | Later | Lost | Max | F zero | Later | Lost | Max |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | Start | 115 | 7 | 0 | 130 | 24 | 19 | 79 | 260 |
| Nine | Start | 51 | 3 | 0 | 72 | 24 | 8 | 22 | 84 |
| Nine | Std | 50 | 4 | 0 | 72 | 23 | 8 | 23 | 166 |
| Nine | Once | 49 | 4 | 1 | 28 | 27 | 9 | 18 | 58 |
| Fastest | Start | 67 | 2 | 0 | 59 | 43 | 2 | 24 | 49 |

For either supplier of the shared block, minimise separately on each opening. This gives two time
vectors per constraint. Comparing those vectors gives the same delays as all eight assignments per
constraint. A replacement can depend on the entire pair and the outcome being matched. There is no
common decision across pairs, no charge for knowing all results and no change to the search. This
cannot establish a time saving over keeping the two previously verified laps.
