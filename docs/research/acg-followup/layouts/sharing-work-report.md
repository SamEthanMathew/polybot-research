# Work required for both openings to finish

This [sensitivity analysis](sharing-work-plan.md) uses the starting guide and the four evaluated windows on
each opening. All counts here refer to pairs. One finish alone never meets the target. The task concerns
new attempts. Each opening already has a saved solution.

## Which choice to keep separate

| Set | Conflicts | Free first | Free last | Either | Neither | Maximum extra (%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | 86 | 82 | 3 | 3 | 4 | 0.60090 |
| Nine | 37 | 22 | 0 | 0 | 15 | 0.79095 |
| Fastest | 52 | 24 | 0 | 0 | 28 | 2.05374 |

Conflicts are pairs where two finishes are possible, yet no common eight-second window produces two.
Free first allows the first blocks to differ and keeps the last block common (Last). Free last does the
reverse (First). Either counts the overlap. Neither means each choice alone still loses one finish.
The result can also be obtained by subtracting Both from Last and First in the next table.
The final column uses all finite First and Last costs, including pairs without a conflict.
It gives the largest percentage increase above Free for either constraint.

## Least cost with hindsight

For a common block value, take each opening's cheapest success using that value. Add the two costs and
minimise over common values. An empty set of successful choices has infinite cost. This is equivalent to
checking all 16 combinations of two windows. Each selected attempt costs its recorded steps and direct
checks of T + 3F for a verified finish at F. All other trials and opaque verification costs are outside the
bound. F in the column headings denotes First and L denotes Last.

| Set | Pairs | Free | First | Last | Both | F only | L only | Neither | F less | Tie | L less |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | 122 | 113 | 30 | 109 | 27 | 0 | 79 | 13 | 5 | 5 | 20 |
| Nine | 54 | 52 | 15 | 37 | 15 | 0 | 22 | 17 | 2 | 5 | 8 |
| Fastest | 69 | 59 | 7 | 31 | 7 | 0 | 24 | 38 | 3 | 2 | 2 |

F only and L only identify the pairs allowing two successes under just one of the constraints. Neither
includes cases infeasible even without sharing. The last three columns compare minimum costs when each
constraint permits two successes. Both requires agreement on the full window. Some pairs may admit First
and Last separately without admitting Both.

## Caps on two selected branches per pair

| Set | Free F | Free L | Own wins | Own F | Own L | Min | Max | Rel. min | Rel. max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | 7 | 56 | 99 | 13 | 58 | 0 | 79 | 0 | 83 |
| Nine | 3 | 15 | 49 | 4 | 12 | 0 | 22 | 0 | 22 |
| Fastest | 2 | 11 | 55 | 3 | 9 | 0 | 24 | 0 | 24 |

Free F and Free L require the minimum possible work for two finishes without sharing to suffice under First
or Last. Pairs infeasible under Free remain failures and have no cost ratio. Own wins counts pairs
finishing both branches under Own. Own F and Own L cap work at the actual Own charge for that pair,
including failures. An early failure can make that cap small. The last four columns give the range of Last
minus First across all common step caps, then all common multiples of each pair's Free minimum. The ranges
include zero before the first success. These are counts of pairs.

Intervals where First serves more pairs than Last include their left end and exclude their right end. A
fraction gives the exact multiplier.

| Set | Scale | Intervals favouring First |
| --- | --- | --- |
| Five | steps | None |
| Five | multiple | None |
| Nine | steps | None |
| Nine | multiple | None |
| Fastest | steps | None |
| Fastest | multiple | None |

## Choosing before the new searches

| Set | Rule | Pairs | Won both | Impossible | Dearer | Within |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Five | Fast | 122 | 83 | 60 | 15 | 8 |
| Five | Probe | 122 | 86 | 61 | 8 | 17 |
| Nine | Fast | 54 | 23 | 14 | 5 | 4 |
| Nine | Probe | 54 | 32 | 20 | 2 | 10 |
| Fastest | Fast | 69 | 22 | 17 | 2 | 3 |
| Fastest | Probe | 69 | 18 | 14 | 0 | 4 |

Fast and Probe share an ending after keeping each first block own. Won both counts pairs with two finishes
under that rule. The three final columns partition those pairs according to First. Impossible means no
common first block can do this on the tested menu. Dearer means any successful First choice would require
more work than this rule spent, including the two probes when applicable. Within includes exact cost ties.
Probe repeats playback charges on earlier data, reusing the starting trace, and pays all trace and replay
charges on the fastest starting laps.

The comparison gives hindsight free information about all outcomes. It cannot tell an editor which
alternative to select, how to save work compared with keeping both laps or what would happen on a new
stream. Costs include the measured traces and planning steps. The original five tracks built one reference
trace per attempt. The later sets built three.
