# What if each Standard opening counted once?

Take [one pair per Standard prefix](representatives-note.md), separately within each row. Identify an opening by track, cut tick and digest of the controls. R0 is the first Fastest round. Other restricts it and the repeats to pairs with neither prefix seen on Five or Nine. The number of selections is the product of the group sizes.

| Set | Pairs | Prefixes | Selections | Last − First | Coin − First | Fast − First | Probe − Fast |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | 122 | 7 | 8006208 | +1 to +7 | -2.5 to +5.5 | -5 to +5 | -4 to +7 |
| Nine | 54 | 19 | 483840 | +2 to +9 | -4.5 to +5 | -5 to +5 | -2 to +8 |
| R0 | 69 | 18 | 1300561920 | +3 to +12 | -3.5 to +8 | -2 to +10 | -9 to +4 |
| R0 other | 12 | 6 | 32 | +2 to +3 | 0 to +1.5 | +1 to +3 | -1 to -1 |
| R1 | 69 | 18 | 1300561920 | +1 to +10 | -3.5 to +7 | -2 to +6 | -4 to +8 |
| R1 other | 12 | 6 | 32 | 0 to +1 | -1 to +0.5 | -1 to +1 | 0 to 0 |
| R2 | 69 | 18 | 1300561920 | +2 to +10 | -3.5 to +7 | -2 to +9 | -7 to +4 |
| R2 other | 12 | 6 | 32 | +1 to +2 | -1 to +1 | -1 to +2 | -1 to 0 |
| R3 | 69 | 18 | 1300561920 | +1 to +9 | -2.5 to +5.5 | -2 to +7 | -2 to +4 |
| R3 other | 12 | 6 | 32 | +1 to +2 | -0.5 to +0.5 | -1 to +1 | 0 to 0 |

The units are extra finishes across the selected pairs. Coin gives its exact expectation. Within each column, add the smallest difference from each group to attain the lower endpoint. Taking each largest difference attains the upper endpoint. Every selection lies inside. Different endpoints can use different selections, even within a row.

## One assignment over four rounds

For the [fixed choices](streams-plan.md), compute each pair's margin first. This holds the pair fixed through all four rounds. Last, Fast and Probe face an adaptive First. First faces an adaptive Last. Take one pair per Standard prefix as before.

| Set | Pairs | Prefixes | Selections | Last | First | Fast | Probe |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fixed | 69 | 18 | 1300561920 | -2 to +4 | -14 to -5 | -5 to +2 | -9 to +3 |
| Fixed other | 12 | 6 | 32 | 0 to 0 | -4 to -3 | -2 to -1 | -2 to -1 |

## Reusing the original winners against a new search

After seeing the new results we compared the [tie bounds](recipient-report.md) to a stronger opponent. Let the First choice adapt to the new round and require Last to use a maximiser from round 0. Low and high are totals for Last across 69 pairs. The gap subtracts the new First maximum from Last low. The final column ranges this gap over one pair per Standard opening, keeping the worst original tie choices in the given round. Each round can use different extremes.

| Round | Last low | Last high | First | Gap | One per prefix |
| --- | ---: | ---: | ---: | ---: | ---: |
| R0 | 99 | 99 | 75 | 24 | +3 to +12 |
| R1 | 81 | 91 | 73 | 8 | -5 to +6 |
| R2 | 84 | 98 | 76 | 8 | -4 to +4 |
| R3 | 79 | 92 | 72 | 7 | -4 to +6 |

If each pair can face a different adverse round the lower bound changes. For each round-0 Last winner, take its smallest difference against First over the four rounds. Choose the worst or best of those margins within each pair. Any Last is the planned maximum over all assignments. The two checks restricted to round-0 winners were added after inspecting the repeats. These counts use all 69 pairs.

| Assignment | −2 | −1 | 0 | +1 | +2 | Sum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Worst tie | 1 | 14 | 44 | 10 | 0 | -6 |
| Best tie | 0 | 4 | 52 | 13 | 0 | 9 |
| Any Last | 0 | 4 | 52 | 13 | 0 | 9 |

These are descriptive selection ranges on the observed tracks. The counts of selections are combinatorial. They do not quantify uncertainty on new tracks or make the chosen pairs independent. The [numerical record](../../../../results/research/acg-followup/fast/representatives.json) gives each attainable total and how many selections attain it. Its mean over all selections gives each Standard group equal weight.
