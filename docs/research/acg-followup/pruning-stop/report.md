# Candidate-level final-pool stop diagnostic

All four preselected short-horizon paths were reconstructed after the original pruning results were already known. Each rerun reproduced every recorded non-timing field of its earlier short-policy job, including its sequence of decisions, random draws, simulator work and `no_candidate` outcome. We recorded all 129 candidate **slots** in each final empty pool; the slots are not asserted to be unique control sequences.

For comparison, the archived historical original-lookahead diagnostic `results/research/acg-exchange/stops.json` records all 129 candidates in each corresponding original first pool in one stop bin. Every candidate slot in the newly reconstructed short-policy final pools timed out on the **same pending checkpoint, at the same absolute tick and deadline** as that historical original pool:

| Track / receiver | Pending checkpoint index | Historical and short-policy stop frame | Deadline | Slots in each pool |
|---|---:|---:|---:|---:|
| Desert 1 / Once | 0 | 12,729 | 12,728 | 129 |
| Summer 7 / Standard | 0 | 10,416 | 10,415 | 129 |
| Winter 3 / Once | 1 | 11,976 | 11,975 | 129 |
| Winter 5 / Standard | 0 | 10,604 | 10,603 | 129 |

These are 516 recorded short-policy candidate slots, alongside four historical 129-slot original pools. In each row the pending-checkpoint polling condition became late one tick after the stated deadline. The result shows what happened under these particular replayed searches; it does not show that all alternative controls are impossible, identify a general causal mechanism, or guarantee that a different planner, budget, checkpoint rule or finish allowance cannot recover. The short policy had already committed one to three actions before its final pool, whereas the original policy committed none after release.

The [complete reduced candidate ledger](../../../../results/research/acg-followup/pruning-stop/results.json) records the fixed schedule, checkpoint index, deadline, stop frame, observed exit reason and finite-score flag for every final-pool slot. The [local protocol](protocol.md) and four-job input manifest were fixed after the earlier outcomes but before this diagnostic rerun. The original pilot's 105-input seal and the new diagnostic source seal were checked before each job and after the schedule. The historical `stops.json` was consulted for the comparison after the new reruns; it was not part of this diagnostic's pre-run seal, but its SHA-256 `f85a9ac4e4931d467efbd415ae0910558f15ffa3853386aed6af2491c8ad3a51` matches the copy in the original numerical archive.

The classification is obtained from the same instrumented worker, checkpoint decoder and legacy `next-unpassed` polling used by the original planner. Reproducing the existing paths is an integrity check, not independent physics, a new population test or verification of other failed searches. Private controls and game assets remain excluded; the work was offline and no automated leaderboard run was uploaded.
