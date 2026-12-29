# Independent check of two-finish work and lap times

29 December 2026. The [Fastest protocol](../fast/protocol.md) fixed the primary finish-count comparison before generation on the same 14 layouts, using the fastest archived starting laps and new search streams. Of 112 attempted pairs, 69 qualified across 12 layouts. Under starting guidance the Last ceiling was 99 finishes against 75 for First among 138 openings. Last gained one on 24 pairs, tied on 45 and lost on none. The predicted advantage of Probe over Fast did not recur. Probe gave 82 attempted finishes against 88 for Fast.

The [work](sharing-work-plan.md) and [lap-time](sharing-times-plan.md) questions were supplementary. Their plans were recorded during Fastest generation, with the earlier outcomes known and before using Fastest results for these questions. This is an internal prospective check of the original predictions on familiar layouts. The supplementary outcomes reuse those trials.

## Reconstruction

[The work audit](../../../../tools/acg_sharing_work_audit.py) reads reduced ledgers and frozen decisions independently of the analysis code. I checked eligibility, openings, streams, draw alignment and donor identities. On the Once opening both relative donor bits reverse. Within each pair identical assigned inputs on the same opening had to agree on success and measured work.

For each constraint I found the least cost of **two successes** by enumerating all 16 assignments and separately adding the two cheapest eligible successes per common supplier. Both methods agreed. The uncapped finish ceiling per pair is the sum of two indicators, any success on either opening and two successes under the constraint. The raw Last minus First finish gap therefore equals the gap in counts of pairs permitting two finishes.

I recounted feasible pairs at every distinct finite cap, admitting tied costs together and including equality. All 245 pair rows, 519 cap intervals and the summary matched. Absolute caps cover all pairs. Relative caps use the exact ratio to each pair's Free minimum. The ratio populations are 113, 52 and 59 pairs. The remaining 9, 2 and 10 have no finite Free cost. Dividing the same counts by all pairs would give lower percentages without changing the count gaps.

## Charges

Recorded work equals reference traces plus actual playback plus the decision step counts. Subtracting commitments from each decision also recovers work as traces plus the actual end tick plus proposal steps. Proposal totals respected the bounds for 129 candidates and the remaining horizon. Five built the starting trace alone. Nine and Fastest also built both saved solution traces.

| Panel and assignments | Attempts | Finishes | Recorded search steps | Standardised direct checks |
| --- | ---: | ---: | ---: | ---: |
| Five intact | 488 | 243 | 3,746,819,511 | 34,669,452 |
| Five mixed | 488 | 199 | 3,410,819,131 | 28,543,734 |
| Nine intact | 216 | 119 | 894,345,327 | 11,026,533 |
| Nine mixed | 216 | 66 | 755,579,479 | 6,376,388 |
| Fastest intact | 276 | 130 | 1,233,750,605 | 12,845,367 |
| Fastest mixed | 276 | 49 | 937,563,350 | 5,571,658 |

Five intact records successful verification but omits separate replay counters. Its direct checks are the stipulated T + 3F per finish. All 20 placement repeats matched the original outcomes, paths and search work. I excluded them from the menu. Their explicit replay counters and those in the other five rows gave F at acquisition plus T + 2F on fresh verification. Failed attempts retain their actual search work in Own, Fast and Probe and receive zero direct checks.

## Feasibility and cost

| Panel | Pairs | Free | First | Last | Both | Last minus First, steps | Last minus First, multiples |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | 122 | 113 | 30 | 109 | 27 | 0 to 79 | 0 to 83 |
| Nine | 54 | 52 | 15 | 37 | 15 | 0 to 22 | 0 to 22 |
| Fastest | 69 | 59 | 7 | 31 | 7 | 0 to 24 | 0 to 24 |

Last served at least as many pairs at every aggregate cap on both scales. Among pairs allowing two finishes under either single-block constraint separately, First was cheaper, tied or dearer in 5, 5 and 20 cases on Five, 2, 5 and 8 on Nine, and 3, 2 and 2 on Fastest. For example, Fastest Winter 2 replicate 0 required 17,117,568 steps for First and 17,119,266 for Last. Only First worked between those costs, including the lower endpoint.

Among the 86, 37 and 52 pairs where Free worked and Both failed, allowing different first blocks restored two finishes in 82, 22 and 24. Allowing different last blocks restored them in 3, 0 and 0. All three on Five also worked with different first blocks.

For each panel I maximised the exact fraction (constrained cost minus Free cost) divided by Free cost over **all finite First and Last minima**, including pairs admitting Both. These small premiums describe only the feasible assignments.

| Panel | Maximising case | Constraint | Extra steps / Free steps | Extra (%) |
| --- | --- | --- | ---: | ---: |
| Five | Desert 1, seed 11, worker 2 | First | 93,156 / 15,502,767 | 0.60090 |
| Nine | Desert 4, replicate 4 | Last | 86,161 / 10,893,383 | 0.79095 |
| Fastest | Summer 2, replicate 6 | Last | 84,061 / 4,093,073 | 2.05374 |

At the Free minimum, First and Last served 7 and 56 pairs on Five, 3 and 15 on Nine, and 2 and 11 on Fastest. At the measured cost of Own, including its failures, they served 13 and 58, 4 and 12, and 3 and 9. Own itself finished both on 99, 49 and 55 pairs.

## Fixed choices

Saved times and unrounded probe comparisons reproduced all frozen choices. Historical probe playback added 2,202,000 and 1,038,000 steps using existing traces. The 138 prospective probes matched the corresponding handoffs. They cost 1,360,000 playback and 10,426,198 trace steps. The final three columns partition each rule's dual successes by what First could achieve on the same pair. Within includes exact ties.

| Panel | Rule | All pairs | Both finished | First impossible | First strictly dearer | First within budget |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Five | Fast | 122 | 83 | 60 | 15 | 8 |
| Five | Probe | 122 | 86 | 61 | 8 | 17 |
| Nine | Fast | 54 | 23 | 14 | 5 | 4 |
| Nine | Probe | 54 | 32 | 20 | 2 | 10 |
| Fastest | Fast | 69 | 22 | 17 | 2 | 3 |
| Fastest | Probe | 69 | 18 | 14 | 0 | 4 |

## Lap-time check

[The timing audit](../../../../tools/acg_sharing_times_audit.py) tested every attainable delay threshold against all eight assignments per constraint. A replacement may depend on the target and must preserve each opening's finishes. Allowing a faster time on one opening cannot offset a slower one on the other. All 353 records matched, including the two alternative guides on the same Nine pairs.

Under starting guidance Last could replace every First choice without delay on 115 of 122 pairs on Five, 51 of 54 on Nine and 67 of 69 on Fastest. The other Fastest pairs were Winter 2 replicates 0 and 1, needing 9 and 59 ms respectively. In reverse, 43 Fastest pairs needed no delay, two needed up to 49 ms and 24 lost a finish. Only 3 and 11 of the 59 Free-feasible Fastest pairs retained both individual fastest times under First and Last respectively. With the Once guide on Nine, Last lost a finish on Desert 5 replicate 1.

These bounds give hindsight the observed outcomes. A cap filters completed jobs. It does not tell a planner which branch to choose or whether it can save work against keeping the two existing laps. Acquisition of saved solutions, unselected alternatives and opaque verifier work are outside the policy charges.

## Reproduction

Run `python3 -BS tools/acg_sharing_work_audit.py` and `python3 -BS tools/acg_sharing_times_audit.py` for the completed tables. The corresponding tests are `tests/test_acg_sharing_work_audit.py` and `tests/test_acg_sharing_times_audit.py`. These numerical checks require no game data or simulation.
