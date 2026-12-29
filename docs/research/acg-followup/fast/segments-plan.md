# Which two seconds should a smaller search keep?

29 December 2026 UTC. A local, time-ordered prediction about previously unmeasured windows. No external registration.

## Prior exposure

We know all [four coarse windows and their repeats](streams-report.md) on Fresh, including every probe and saved time. We have measured [all 16 windows on Nine](../layouts/segments-report.md). In a retrospective comparison there, under a shared ending, testing half the menu with each car's own position 1 retained 41 of 42 pairs capable of two finishes. Retaining position 2 instead gave 38. The intersection alone gave 37. The first half-menu cost 4,294,870,948 of 6,080,861,523 measured steps. The reciprocal choices described below gave 44 versus 13 individual finishes there. This information motivated the predictions. We have seen no results for the other twelve windows per opening on Fresh.

Use all 69 eligible pairs of the [fastest-lap study](protocol.md), without any new selection. This is the same set of tracks, guides, cuts, original random streams and openings. It is not a sample of new tracks or laps. The [play ledger](../../../../results/research/acg-followup/fast/play/results.json) has SHA-256 `32d911671a49a8376ae71cd186b454044aca5b6d082f2eb1944f5e5e0554ca22`. The [frozen decisions](../../../../results/research/acg-followup/fast/decisions.json) have SHA-256 `a90717359c382799a9401b092690e65165460755729e3fd408ed5bebaa6efacd`.

## Main test

Number consecutive two-second blocks from 1 to 4 immediately after the cut. A means the Standard lap and B the Once lap, independent of which opening receives the window. Keep a shared supplier at position 3 and a shared supplier at position 4. The supplier at 3 can differ from that at 4. Test every retained window on each opening. Count the pair once if there is a shared ending for which both openings can finish. It is enough to intersect the sets of successful endings. The method gets the results of all its retained trials before choosing a pair of outputs.

- Keep 1 fixes each opening's position 1 to its own inputs and tests every choice at positions 2, 3 and 4.
- Keep 2 fixes each opening's position 2 to its own inputs and tests every choice at positions 1, 3 and 4.

Each tests eight windows per opening and permits 16 joint choices per pair. Among the four already measured windows AAAA, AABB, BBAA, BBBB, both keep exactly the same two on a given opening. Thus the old measurements alone cannot distinguish the two. The two menus also share some new windows. Their intersection keeps both positions 1 and 2 own, with four endings. Check for coincident scheduled inputs and identical shorter histories on exits.

**Primary prediction.** Keep 1 permits both to finish on strictly more of the 69 pairs than Keep 2. A tie fails. Report all wins, ties and losses by pair, the counts for the full menu, both half menus, their intersection and the original coarse menu. Give additions over the intersection, losses relative to the full menu and a joint witness for each success. Report exact simulator charges for the recorded cells in each menu, including all failures and all direct checks. Do not stop early on a success. These are subset costs of the full recorded grid. No prediction about speed or efficiency. Do not count the choices using the same observations as separate trials.

## Reciprocal test with a fixed ending

Let F stand for the faster of the two saved laps on the pair, A on a tie, as already frozen. Compare the following two assignments, in opening order A then B.

- Leave the first two seconds own, giving ABFF to A and BAFF to B.
- Swap the same two windows, giving BAFF to A and ABFF to B.

Each opening borrows exactly one of the first two blocks in either case. Both assignments reuse the same ending and the same two absolute planned windows, once per opening across conditions. All four labels per pair were unmeasured. **Secondary prediction.** Leaving position 1 own gives strictly more verified individual finishes across 138 receiving openings than leaving position 2 own. A tie fails. Report the paired outcome counts, pair differences, joint successes, actual exposure and work. This contrast does not separate position from interactions or from the time available for divergence. Include the previously measured Fast rule with both first blocks own. Describe the result of trying one of the two alternatives only for each original Fast failure, preserving all Fast successes. Charge the original attempts plus these extra cells. There is no prediction that either alternative helps.

## Further description

Weight the 69 pairs equally for both predictions. For each compare equal weighting over the 12 represented tracks and the 18 track-specific Standard prefixes (track, cut and input digest). Report the range of summed differences when taking any one eligible pair per Standard prefix, and the differences after omitting each track. Also show the 12 pairs where neither prefix occurred on Five or Nine. Report the six choices of two shared blocks, the counts requiring a difference at each position, the direction of each compulsory difference, the number of common windows that work on both openings and how many pairs lack a common window despite two individual successes. Compare the 16 windows to the four earlier ones. Report the finish changes after changing one supplier at each position with the other three and the receiving opening held fixed. No other directional prediction. Repeated openings, repeated uses of a run and the two directions of a pair are dependent.

## Acquisition, verification and work

Use [the same protocol for four blocks](../layouts/segments-plan.md), now with the fastest starting lap on each track, the paired solutions on Fresh and the original round-0 replanning streams. Use the same three traces in the same order, original playback guard, deadline, scoring, draw schedule, common handoff and candidate procedure as [round 0](protocol.md). Reuse the 552 previously measured outcomes for AAAA, AABB, BBAA and BBBB exactly. Reconstruct these four planned sequences from the saved laps before testing the other twelve on both openings. Check source, blocks and prefix digests, reference crossings, exposure, skipped draws, draw counts at each decision and agreement on any coincident histories. Keep all labelled assignments even if some controls coincide. Record every deadline exit, empty pool, limit and finish. As before, verify every new finish from zero and with the game verifier at acquisition and in a separate process. Check all successes, including repeats, at the stated tick and both neighbouring ticks in offline GJS and Chrome. Report late checkpoint crossings and any verification differences.

Seal all input files, programs, tests, parameters and jobs before dispatch. There are exactly 69 × 2 × 12 = 1,656 additional jobs. Order by decreasing starting time T, then track, replicate, Standard before Once, lexicographic order of the twelve remaining absolute words. The compact JSON list of [track, replicate, receiver, word] jobs followed by one newline has SHA-256 `3ce683adfb88c09ea95b71342984d3ae2440e5e345e87fd62785a26bc7c8b9b3`. No replacements, interim scientific analyses, modification of the predictions or stopping on results. Pause at job boundaries for resources if needed. Document all interruptions and retain incomplete records. A technical stop requires investigation before continuing. Do not present a partial schedule as completed.

For L = T + 300 and s = b + 8,000 in milliseconds, reserve 7L + s + 517,000 times the ceiling of (L − s)/1,000 per job, including direct checks. Total 14,034,380,784 steps, maximum 21,555,139 below the unchanged 27,000,000 cap. Meter the reference traces, playback, forecasts and commitments, adding T + 3F for direct checks on a finish at time F. The verifier internals and extra runtime tests are outside this charge. Allow at most eight low-priority workers, 90 minutes per search and five minutes per fresh verification. Work strictly offline, without any live service or leaderboard access. Do not release recordings, controls, private state, correspondence or game software.
