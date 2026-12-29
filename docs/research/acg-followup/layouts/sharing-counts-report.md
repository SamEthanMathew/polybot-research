# Counting successful assignments and informative time comparisons

This [supplementary check](sharing-counts-note.md) followed the original observations. The three Nine
rows reuse the same pairs with different guiding laps. Fastest uses the previously selected 69 pairs and
the original stream only.

## The number of successes and the chance of two

Every opening–window outcome appears twice among the eight joint choices under each constraint. Mean is
the expected number of finishes **per pair** using a uniform draw, identical under First and Last. F0 and
F2 count joint choices finishing neither or both cars under First. L0 and L2 are the corresponding totals
under Last. An extra double success implies an extra double failure. Plus and Minus count positive and
negative products of the own versus borrowed contrast on one opening and the late versus early contrast
on its partner. Their difference is L2 minus F2, also L0 minus F0.

| Set | Guide | Pairs | Choices | F0 | F2 | L0 | L2 | Mean | Plus | Minus |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | Start | 122 | 976 | 171 | 79 | 298 | 206 | 0.906 | 131 | 4 |
| Nine | Start | 54 | 432 | 111 | 49 | 146 | 84 | 0.856 | 36 | 1 |
| Nine | Std | 54 | 432 | 109 | 51 | 144 | 86 | 0.866 | 36 | 1 |
| Nine | Once | 54 | 432 | 120 | 46 | 150 | 76 | 0.829 | 32 | 2 |
| Fastest | Start | 69 | 552 | 216 | 22 | 246 | 52 | 0.649 | 31 | 1 |

## When only Last allows both cars to finish

On these pairs, Own means that both cars require their own first blocks and Cross means they both require
the other's first block. Within Own we count whether either ending serves both, or only one does. In the
latter subset Fast and Probe count how often the rule chose that ending. These subsets depend on the
outcomes. The rules were applied to all pairs.

| Set | Guide | Last wins | Own | Cross | Either | One | Fast | Probe |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | Start | 79 | 79 | 0 | 39 | 40 | 21 | 22 |
| Nine | Start | 22 | 22 | 0 | 10 | 12 | 4 | 10 |
| Nine | Std | 23 | 23 | 0 | 11 | 12 | 4 | 10 |
| Nine | Once | 18 | 18 | 0 | 10 | 8 | 3 | 7 |
| Fastest | Start | 24 | 24 | 0 | 5 | 19 | 12 | 9 |

## When preserving both times is a real restriction

If First cannot finish both cars, Last can match every First assignment by keeping a successful car's
window, if any. Auto L counts these automatic matches. Auto F counts the reverse. Joint restricts to
pairs where both constraints separately permit two successes. L and F then count how often each matches
the other at zero delay on this same subset. Adding each automatic count to its respective restricted
count recovers the [full number of matches](sharing-times-report.md).

| Set | Guide | Pairs | Auto L | Auto F | Joint | L | F |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | Start | 122 | 92 | 13 | 30 | 23 | 11 |
| Nine | Start | 54 | 39 | 17 | 15 | 12 | 7 |
| Nine | Std | 54 | 41 | 18 | 13 | 9 | 5 |
| Nine | Once | 54 | 39 | 22 | 14 | 10 | 5 |
| Fastest | Start | 69 | 62 | 38 | 7 | 5 | 5 |
