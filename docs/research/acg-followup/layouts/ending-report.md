# Choosing a common ending before replanning

These are paired exploratory comparisons on previously inspected layouts. The [plan](ending-plan.md) and 176 decisions were fixed before calculating Probe's results. The original outcomes on both panels were already known. All guides reuse exactly the same decisions.

## Attempts and bounds

Keep both first blocks own. Choose a common ending from Standard (A), Once (B), the faster saved lap (Fast), or the donor whose ending led to a smaller starting-lap score on the other opening (Probe). The last two choices use only information available before replanning. Own keeps both whole windows. N counts receivers. Low and High select the worse or better common ending in hindsight with own first blocks. First and Last each maximise finishes with only the named block held common. Diff includes only the 22 pairs with all guides distinct.

The fixed A, fixed B and fair-coin baselines were added during review. The coin selects a single ending with equal probability per pair. Its exact expected count is half of A plus B, also half of Own plus borrowing late on both receivers. This calculation needs no sampling.

| Set | Guide | N | Own | A | B | Coin | Fast | Probe | Low | High | First | Last |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | Start | 244 | 220 | 203 | 193 | 198 | 202 | 207 | 167 | 229 | 151 | 230 |
| Nine | Start | 108 | 103 | 74 | 81 | 77.5 | 76 | 83 | 67 | 88 | 69 | 91 |
| Diff | Start | 44 | 40 | 26 | 30 | 28 | 28 | 31 | 21 | 35 | 29 | 36 |
| Nine | Std | 108 | 103 | 78 | 79 | 78.5 | 76 | 83 | 71 | 86 | 66 | 89 |
| Diff | Std | 44 | 40 | 30 | 28 | 29 | 28 | 31 | 25 | 33 | 26 | 34 |
| Nine | Once | 108 | 99 | 74 | 74 | 74 | 69 | 78 | 64 | 84 | 69 | 86 |
| Diff | Once | 44 | 36 | 26 | 23 | 24.5 | 21 | 26 | 19 | 30 | 28 | 31 |

## Starting guide by track

Diff counts pairs with a changed donor. Win, Tie and Loss compare the number of Probe and Fast finishes in each pair. Add and Drop count finishes gained and lost against Own. Only one receiver changes against Own.

| Set | Track | N | Own | Fast | Probe | Diff | Win | Tie | Loss | Add | Drop |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | D1 | 60 | 60 | 53 | 55 | 18 | 5 | 22 | 3 | 0 | 5 |
| Five | S5 | 76 | 76 | 68 | 68 | 23 | 3 | 32 | 3 | 0 | 8 |
| Five | S7 | 48 | 39 | 37 | 40 | 7 | 2 | 22 | 0 | 5 | 4 |
| Five | W3 | 46 | 38 | 34 | 35 | 11 | 3 | 17 | 3 | 2 | 5 |
| Five | W5 | 14 | 7 | 10 | 9 | 1 | 0 | 6 | 1 | 2 | 0 |
| Five | All | 244 | 220 | 202 | 207 | 60 | 13 | 99 | 10 | 9 | 22 |
| Nine | D2 | 16 | 16 | 10 | 11 | 5 | 1 | 7 | 0 | 0 | 5 |
| Nine | D4 | 14 | 14 | 12 | 13 | 6 | 1 | 6 | 0 | 0 | 1 |
| Nine | D5 | 12 | 9 | 9 | 9 | 3 | 2 | 3 | 1 | 2 | 2 |
| Nine | S1 | 6 | 6 | 4 | 5 | 3 | 1 | 2 | 0 | 0 | 1 |
| Nine | S2 | 16 | 16 | 9 | 11 | 7 | 2 | 6 | 0 | 0 | 5 |
| Nine | S3 | 14 | 14 | 10 | 11 | 3 | 1 | 6 | 0 | 0 | 3 |
| Nine | S6 | 2 | 1 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 1 |
| Nine | W2 | 16 | 16 | 14 | 15 | 4 | 1 | 7 | 0 | 0 | 1 |
| Nine | W4 | 12 | 11 | 8 | 8 | 4 | 1 | 4 | 1 | 0 | 3 |
| Nine | All | 108 | 103 | 76 | 83 | 35 | 10 | 42 | 2 | 2 | 22 |

Five tracks. Probe gained 15 and lost 10 finishes on net-winning and net-losing pairs respectively against Fast. There were 0 score ties. Weighting pairs, tracks and distinct track-specific Standard prefixes equally in turn, Probe minus Fast was +2.05, +0.92 and +4.01 percentage points. Against Own, Fast gained 9 finishes and lost 27.

Coin minus First under those same weights was +19.26, +12.64 and +14.55 points. An independent fair choice per pair would exceed First on 100.0000% of configurations and reach or exceed Probe on 2.36%. These fractions describe policy randomness on fixed outcomes, without a model of independent tracks.

Nine tracks. Probe gained 10 and lost 3 finishes on net-winning and net-losing pairs respectively against Fast. There were 0 score ties. Weighting pairs, tracks and distinct track-specific Standard prefixes equally in turn, Probe minus Fast was +6.48, +6.22 and +5.73 percentage points. Against Own, Fast gained 2 finishes and lost 29.

Coin minus First under those same weights was +7.87, +5.44 and +0.71 points. An independent fair choice per pair would exceed First on 99.9702% of configurations and reach or exceed Probe on 2.11%. These fractions describe policy randomness on fixed outcomes, without a model of independent tracks.

## Cost and retention under the starting guide

All work columns count millions of simulator steps. Search includes traces, playback and replanning on both selected branches. Test charges both probes again from zero, reusing the starting trace. Check charges T + 3F per finish at F. Round each total separately. Charges omit obtaining saved laps, hidden verifier work and computing alternatives for the analysis. No equal-work comparison is implied.

Better, Equal and Slower refer to the receiver's saved time. Gain sums only positive improvements in milliseconds. Retaining a better original leaves a valid finish even when an attempt fails.

| Set | Rule | Fin | Better | Equal | Slower | Fail | Gain | Search | Test | Check | Total |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | Own | 220 | 88 | 18 | 114 | 24 | 3706 | 3066.52 | 0.00 | 31.79 | 3098.32 |
| Five | A | 203 | 77 | 16 | 110 | 41 | 3506 | 2879.77 | 0.00 | 28.66 | 2908.43 |
| Five | B | 193 | 75 | 4 | 114 | 51 | 3439 | 2906.51 | 0.00 | 28.62 | 2935.14 |
| Five | Fast | 202 | 78 | 13 | 111 | 42 | 3222 | 2922.12 | 0.00 | 28.92 | 2951.04 |
| Five | Probe | 207 | 74 | 14 | 119 | 37 | 3299 | 2940.31 | 2.20 | 29.56 | 2972.07 |
| Nine | Own | 103 | 40 | 29 | 34 | 5 | 1074 | 676.67 | 0.00 | 9.41 | 686.08 |
| Nine | A | 74 | 16 | 29 | 29 | 34 | 575 | 594.81 | 0.00 | 6.83 | 601.65 |
| Nine | B | 81 | 33 | 1 | 47 | 27 | 737 | 612.75 | 0.00 | 7.49 | 620.24 |
| Nine | Fast | 76 | 14 | 29 | 33 | 32 | 341 | 585.44 | 0.00 | 7.04 | 592.48 |
| Nine | Probe | 83 | 29 | 9 | 45 | 25 | 687 | 627.34 | 1.04 | 7.64 | 636.02 |

See the machine-readable summary for all track, guide and time comparisons. The decision file holds the two unrounded scores and saved times, separately from the outcome file. These results measure attempts under a common-ending requirement. They do not demonstrate an improved editing algorithm for unrestricted use.
