# Keeping each first block and testing just two endings

2 January 2027. Retrospective analysis of known results. The input is the same set of eight trials per pair used for First and Last. No additional driving runs entered this comparison. R1 to R3 change only the replanning draws on the same 69 pairs as Fresh R0. Keep the rounds separate.

## Pairs in which both cars finish

First and Last use all eight trials and choose the best assignment under their respective agreement rules. Gain and Loss refer to the switch from First to Last. Keep requires each car's first block to come from its own lap. It compares the two endings in hindsight. Coin, Fast and Probe choose between those endings before replanning. Coin gives the exact expectation under an equal chance of either ending. Own keeps both original windows and imposes no agreement.

| Set | Pairs | First | Last | Gain | Loss | Keep | Coin | Fast | Probe | Own |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | 122 | 30 | 109 | 79 | 0 | 108 | 81.5 | 83 | 86 | 99 |
| Nine | 54 | 15 | 37 | 22 | 0 | 34 | 25.5 | 23 | 32 | 49 |
| Fresh R0 | 69 | 7 | 31 | 24 | 0 | 30 | 19 | 22 | 18 | 55 |
| Fresh R1 | 69 | 6 | 30 | 24 | 0 | 29 | 20 | 19 | 25 | 55 |
| Fresh R2 | 69 | 7 | 31 | 24 | 0 | 30 | 20.5 | 22 | 21 | 58 |
| Fresh R3 | 69 | 6 | 27 | 21 | 0 | 26 | 16.5 | 16 | 18 | 57 |

## Individual finishes and cost of exhaustive evaluation

Each pair can supply up to two finishes. The full search pays for eight trials and Keep pays for four per pair. The latter are AA and AB for opening A and BA and BB for opening B. Compare (AA, BA) with (AB, BB) to find the better shared ending. A trial counts even if playback exits early. Charge its recorded simulator steps plus T + 3F direct checks on a finish at time F in milliseconds. Share gives Keep's percentage of All steps, without rounding either input.

| Set | Last | Keep | All steps | Keep steps | Share |
| --- | ---: | ---: | ---: | ---: | ---: |
| Five | 230 | 229 | 7,220,851,828 | 5,843,570,810 | 80.9 |
| Nine | 91 | 88 | 1,667,327,727 | 1,221,890,204 | 73.3 |
| Fresh R0 | 99 | 98 | 2,189,730,980 | 1,681,460,782 | 76.8 |
| Fresh R1 | 97 | 95 | 2,267,169,842 | 1,762,064,117 | 77.7 |
| Fresh R2 | 100 | 99 | 2,256,576,604 | 1,755,152,938 | 77.8 |
| Fresh R3 | 93 | 92 | 2,218,428,422 | 1,706,548,212 | 76.9 |

The four retained trials can cost over half the work because failures in the omitted trials can come early. These are costs of evaluating complete menus on the recorded pairs. A procedure that stops once both cars finish pays a different amount. The numbers do not measure elapsed time.

Run python3 -B tools/acg_joint_finishes.py from the repository root. The pair rows in results/research/acg-followup/layouts/joint-finishes.csv record the two possible coin outcomes as a count in coin_halves. Divide by two for the expected contribution of a pair.
