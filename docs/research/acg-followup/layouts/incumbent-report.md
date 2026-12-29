# Editing one lap while keeping the previous solution

[Plan](incumbent-plan.md) · [Predictions](../../../../results/research/acg-followup/layouts/incumbent-policy.json)
· [Outcomes](../../../../results/research/acg-followup/layouts/incumbent-attempts.csv)

## Three-second result on the additional panel

Across 108 receiving cases the rule that tests both windows changed total improvement by +101 ms
versus immediate replanning. Per receiver the retained time was better on 16, unchanged on 71
and worse on 21. Using the borrowed probe changed 4 choices and total improvement by
+11 ms versus testing only the receiver's own window. These comparisons were fixed before
observing the new outcomes. The original five tracks informed the design.

## Which edit was attempted?

At the split retain the best known finish compatible with the existing prefix. A failed or slower edit cannot hurt
that time. Each rule can try one pass. Now, Own and Borrow simply try the named pass. Own probe can switch from
immediate replanning to playing the own controls first if their estimated time beats the saved lap. Two probes
tests that window and its partner, choosing the lowest estimate below the incumbent or using Now if neither
qualifies. Own wins ties between windows. The probe scores are computed before the search. Hindsight credits the
best improvement from the three attempts, which the one-pass rule cannot observe.

Fin counts raw finishes and Win counts improvements. Gain sums saved milliseconds, with a zero for every failed or
non-improving attempt. The next column subtracts Now's gain. Restart credits only improvements over all three
prior laps. The same Now attempts appear for both durations. Five and Nine name the attempted layout sets,
including any tracks with no qualifying pair. Keep the results for these sets separate.

| Layouts | s | Rule | N | Fin | Win | Gain | vs Now | Restart | Steps |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | 3 | Now | 244 | 212 | 42 | 1472 | 0 | 84 | 4,125,290,660 |
| Five | 3 | Own | 244 | 211 | 46 | 1933 | 461 | 72 | 3,740,523,979 |
| Five | 3 | Borrow | 244 | 137 | 33 | 1525 | 53 | 107 | 3,165,243,613 |
| Five | 3 | Own probe | 244 | 210 | 46 | 1922 | 450 | 69 | 3,964,092,149 |
| Five | 3 | Two probes | 244 | 206 | 45 | 1914 | 442 | 69 | 3,972,339,047 |
| Five | 3 | Hindsight | 244 | — | 76 | 3436 | — | — | — |
| Five | 8 | Now | 244 | 212 | 42 | 1472 | 0 | 84 | 4,125,290,660 |
| Five | 8 | Own | 244 | 220 | 51 | 1683 | 211 | 84 | 3,115,581,951 |
| Five | 8 | Borrow | 244 | 23 | 2 | 15 | -1457 | 0 | 700,439,956 |
| Five | 8 | Own probe | 244 | 216 | 50 | 1873 | 401 | 104 | 3,738,231,404 |
| Five | 8 | Two probes | 244 | 216 | 50 | 1873 | 401 | 104 | 3,740,427,008 |
| Five | 8 | Hindsight | 244 | — | 71 | 2659 | — | — | — |
| Nine | 3 | Now | 108 | 101 | 33 | 1046 | 0 | 5 | 1,133,509,552 |
| Nine | 3 | Own | 108 | 100 | 37 | 1114 | 68 | 16 | 961,327,493 |
| Nine | 3 | Borrow | 108 | 61 | 16 | 567 | -479 | 2 | 819,476,845 |
| Nine | 3 | Own probe | 108 | 105 | 38 | 1136 | 90 | 15 | 1,051,995,516 |
| Nine | 3 | Two probes | 108 | 104 | 38 | 1147 | 101 | 15 | 1,048,812,528 |
| Nine | 3 | Hindsight | 108 | — | 44 | 1553 | — | — | — |
| Nine | 8 | Now | 108 | 101 | 33 | 1046 | 0 | 5 | 1,133,509,552 |
| Nine | 8 | Own | 108 | 103 | 33 | 751 | -295 | 8 | 686,079,341 |
| Nine | 8 | Borrow | 108 | 16 | 2 | 14 | -1032 | 0 | 219,292,519 |
| Nine | 8 | Own probe | 108 | 104 | 32 | 809 | -237 | 5 | 909,220,040 |
| Nine | 8 | Two probes | 108 | 104 | 32 | 809 | -237 | 5 | 906,087,457 |
| Nine | 8 | Hindsight | 108 | — | 45 | 1429 | — | — | — |

The standardised ceiling is 26,500,000 simulator steps per decision. Steps include three trace lengths and a
direct-check charge of T + 3F on a finish, plus fresh playback from zero for each probe. This accounts for work
even when a probe leads to no change of plan. It excludes opaque checks, trace acquisition, process overhead and
untried options. The earlier generation trials used 6,161,391,358 steps across 400 passes,
the additional generation trials 1,687,016,812 across 144. Deployment assumes these
solutions already exist. The two conditional rules use independent lookups in the sealed records. The work needed
to measure all possible outcomes is larger.

## Per-layout comparison of the two-probe rule

The three choice columns partition N, as do the three comparisons with immediate replanning after retention. The
final columns compare total retained milliseconds gained with Now and the Own-only rule. A zero for N means no
assigned receivers on that track.

| Layout | s | N | Now | Own | Borrow | Better | Equal | Worse | vs Now | vs one |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Desert 1 | 3 | 60 | 36 | 20 | 4 | 10 | 43 | 7 | -183 | -8 |
| Summer 5 | 3 | 76 | 46 | 30 | 0 | 12 | 56 | 8 | 490 | 0 |
| Summer 7 | 3 | 48 | 24 | 20 | 4 | 4 | 39 | 5 | 222 | 0 |
| Winter 3 | 3 | 46 | 29 | 17 | 0 | 7 | 35 | 4 | -35 | 0 |
| Winter 5 | 3 | 14 | 9 | 4 | 1 | 0 | 13 | 1 | -52 | 0 |
| Desert 1 | 8 | 60 | 41 | 19 | 0 | 7 | 48 | 5 | -150 | 0 |
| Summer 5 | 8 | 76 | 47 | 29 | 0 | 14 | 55 | 7 | 482 | 0 |
| Summer 7 | 8 | 48 | 21 | 27 | 0 | 3 | 41 | 4 | 9 | 0 |
| Winter 3 | 8 | 46 | 34 | 12 | 0 | 5 | 39 | 2 | 112 | 0 |
| Winter 5 | 8 | 14 | 7 | 7 | 0 | 0 | 13 | 1 | -52 | 0 |
| Desert 2 | 3 | 16 | 10 | 6 | 0 | 1 | 11 | 4 | -26 | 0 |
| Desert 4 | 3 | 14 | 8 | 6 | 0 | 2 | 10 | 2 | 14 | 0 |
| Desert 5 | 3 | 12 | 6 | 5 | 1 | 2 | 9 | 1 | 6 | 0 |
| Summer 1 | 3 | 6 | 3 | 2 | 1 | 0 | 4 | 2 | -17 | -2 |
| Summer 2 | 3 | 16 | 9 | 7 | 0 | 1 | 11 | 4 | -103 | 0 |
| Summer 3 | 3 | 14 | 4 | 8 | 2 | 5 | 5 | 4 | 87 | 13 |
| Summer 6 | 3 | 2 | 1 | 1 | 0 | 0 | 2 | 0 | 0 | 0 |
| Winter 2 | 3 | 16 | 7 | 9 | 0 | 2 | 11 | 3 | -41 | 0 |
| Winter 4 | 3 | 12 | 6 | 6 | 0 | 3 | 8 | 1 | 181 | 0 |
| Desert 2 | 8 | 16 | 13 | 3 | 0 | 1 | 14 | 1 | -4 | 0 |
| Desert 4 | 8 | 14 | 8 | 6 | 0 | 3 | 11 | 0 | 42 | 0 |
| Desert 5 | 8 | 12 | 1 | 10 | 1 | 3 | 7 | 2 | 65 | 0 |
| Summer 1 | 8 | 6 | 3 | 3 | 0 | 0 | 4 | 2 | -62 | 0 |
| Summer 2 | 8 | 16 | 9 | 7 | 0 | 3 | 10 | 3 | -125 | 0 |
| Summer 3 | 8 | 14 | 4 | 10 | 0 | 1 | 8 | 5 | -118 | 0 |
| Summer 6 | 8 | 2 | 1 | 1 | 0 | 0 | 2 | 0 | 0 | 0 |
| Winter 2 | 8 | 16 | 6 | 10 | 0 | 1 | 10 | 5 | -99 | 0 |
| Winter 4 | 8 | 12 | 7 | 5 | 0 | 2 | 8 | 2 | 64 | 0 |

The labels and source laps are reused. Both receiving directions in a pair are dependent. A decision made at the
split can retain an earlier solution. After executing different controls, the same solution may cease to be
available. These results concern offline editing with a common ceiling and unequal realised work.
