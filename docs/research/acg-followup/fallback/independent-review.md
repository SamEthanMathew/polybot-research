# Independent review of selective one-second scoring

28 December 2026. I reviewed the [plan](protocol.md), JavaScript worker and policy, Python driver, unit tests, original planner and reduced historical records before complete fallback results were available. I then audited the two completed phases. I launched no physics runs for this review.

## Findings after acquisition

**No new finishes.** All 281 previous empty-pool stops ended at an empty pool again. The fallback extended 241 paths. The other 40 had no candidate that survived the first commitment. The main outcome is unchanged even though the point of failure moved in 241 cases.

I ran the public and private checks and compared all seven returned sections with the [summary](../../../../results/research/acg-followup/fallback/summary.json). They matched. I also joined the original and new rows directly by track, seed, worker, receiver, duration and assignment, then checked the action and crossing counts against the two CSV files. The 306 reruns matched the 1,759 historical decision times, ordinary choices or empty results, draw counts and corresponding charges. At the original empty call this comparison uses the rollout charge before the new action. The 25 controls matched their original endpoints and step counts, including the finish times and input digests on all 13 successes. Both phases completed without recorded interruptions.

| Original empty decision | Cases | Gained a move | Extra commitments | Cases with a later ordinary move | New finishes |
|---|---:|---:|---:|---:|---:|
| First, during the action | 40 | 0 | 0 | 0 | 0 |
| First, during the forecast | 100 | 100 | 213 | 0 | 0 |
| Later | 141 | 141 | 429 | 1 | 0 |
| All | 281 | 241 | 642 | 1 | 0 |

Of the 642 additional one-second commitments, 637 came from fallback and five from ordinary scoring, all five in one pass. All 140 original first-pool failures also failed under short scoring throughout. Across the 281 original empty pools, 31,058 of 36,249 slots had a short score. Counting different planned segments within each pool gives 22,339 eligible segments out of 26,585.

### Which checkpoint did the car reach?

Of 241 first fallback choices, 11 led to timely crossings of the checkpoint pending at selection. In ten of these cases (nine on Desert 1 and one on Winter 3), the crossing was **within the chosen one-second action**. The selected rollout already predicted passing that checkpoint and stopping at the next one. The car never reached that next checkpoint before the search stopped.

Only one case reached the checkpoint that the selected forecast had predicted missing. This was the Once receiver on Summer 5, seed 11, worker 2, after three borrowed seconds. At 6.000 s all 129 rollouts stopped at 9.624 s, one tick beyond the first deadline. The fallback committed slot 38. At 7.000 s six ordinary scores were finite and slot 31 won. The committed car crossed at 7.828 s, before the 9.623 s deadline. Five consecutive ordinary decisions at 7–11 s gave way to three more fallback actions. At 15.000 s every slot stopped at 15.236 s, before the next commitment could be completed. The car stopped at 15.000 s with no second crossing.

This single case shows that changing the continuation can avert a predicted checkpoint miss. It did not yield a completed lap. In the remaining 240 first choices the threatened checkpoint went unvisited, with no observed late crossings. Counting all fallback choices gives one timely crossing and 636 unvisited targets. Repeated choices about the same target are dependent, and an unvisited target provides no eventual crossing time.

### Work and recovery after eight borrowed seconds

The 642 extra calls added 126,934,452 rollout steps. Replaying the new commitments cost 642,000 steps. The total increment was **127,576,452** steps. Repeating all 306 assigned passes from zero used 986,045,247 steps, against 858,468,795 originally. Separate checks of the 13 successes used 1,645,327 replay steps and 26 opaque verifier calls. The worker timers summed to 25,212 CPU seconds and 47,889 wall seconds before verification. Parallel execution and competition for CPU time prevent interpreting these sums as end-to-end elapsed time.

In the 244 eight-second borrowed assignments, 149 of 189 empty-pool stops gained at least one more action. The 100 previously blocked at the first forecast raised the number that acted from 98 to 198. The other 49 had already acted. These 149 cases added 360 commitments and 67,767,660 steps. With unchanged cases included, all 23 original finishes remained. Across all four assignments the reconstructed policy used 10,694,151,984 steps versus 10,566,575,532 originally, up 1.21%. Both finished the same 591 of 976 cases. The 670 carried records rely on the preservation argument below.

## What the experiment can distinguish

The ordinary planner can reject a segment because of what its forecast does *after* the segment. The proposed policy changes the choice only when the entire ordinary pool fails. This gives a sharper comparison than changing the scoring endpoint on every decision. A verified additional finish would demonstrate that this specific search could recover after revising a forecast. A new action, a subsequent finite ordinary choice and a timely checkpoint crossing are three different intermediate outcomes. None alone establishes successful recovery.

The strongest comparison uses the original 281 empty-pool cases. Their archived counterparts without intermediate cutoffs all reached the final limit without finishing. If the new policy also fails to finish, state that directly even if an intermediate measure improves. A negative result concerns one fixed fallback and proposal distribution on selected receiving prefixes. It cannot establish physical impossibility or justify dropping every action that times out during a forecast.

## Observations before opening results

* I reproduced the 976 historical cases and their exact finish, time and successful-input agreement with the cutoff-free ledger. The original cohort has 591 finishes, 98 time limits, 281 empty pools and six playback exits. There are 19 eligible control strata. Winter 3 has 41 empty pools and five playback exits after eight borrowed seconds, leaving no finish or time-limit control there.
* The opportunity to act is largely determined in advance. In 40 first-pool failures all 129 slots expire before the commitment boundary. In the other 100 first failures all expire later. Every one of the 141 later empty pools cost more than 129,000 rollout steps, so at least one slot in each ran beyond 1,000 steps. Given the verified endpoint assumptions, **241 of 281 should obtain an action**. Treat this as an implementation check. The empirical questions concern what happens thereafter.
* Six historical final-pool charges are indivisible by 129. At least two stop times must occur in each of these pools. Divisibility elsewhere does not prove uniformity. Use each selected slot's own predicted checkpoint and deadline. That checkpoint can be farther along than the checkpoint pending when the decision began. Report both. A checkpoint never reached before termination must remain distinct from a late crossing.
* There are 306 new executions including the 25 implementation checks. The other 670 finish or limit paths are carried forward under deterministic simulation, unchanged random draws and a nonbinding budget. Claims about preserving them derive from the rule and sampled controls. The reconstructed 976 outcomes supply no independent replication. This was an adaptive design after seeing related failures.

## Implementation review

The observer reads the Standard score inside the existing step call. The unedited slot preserves one alignment closure across its commitment and forecast. Edited slots start alignment after the commitment. The original slot-order minimum takes precedence. An empty long pool incurs no second candidate rollout. The worker restores the snapshot before committing the selected controls.

I recommended recording the first equivalent planned segment for each slot. The reviewed worker includes those representatives. Count both slots and distinct eligible planned segments **within each pool**. Two input-identical choices have the same commitment score, yet an edited copy of slot zero can have a different later forecast because of the alignment offset. A planned segment may also contain unused controls after early expiry.

The five schedules have no checkpoint expiry tick coinciding with a scoring endpoint. This removes one ambiguity in these records. A crossing exactly one tick late can still evade the next-unpassed-checkpoint test. The worker now logs crossings during playback and commitments. The audit checks both against each successful fresh replay. It compares concrete handoff measures and input digests across jobs. It does not require bytewise equality of entire car states across fresh cars.

The tests cover slot-order ties, ordinary priority, duplicates, uninterrupted stepping and early finishes. The reduced data cannot independently recompute the car physics, segment equivalence classes, every finite long score or the rejected futures. Fresh verification validates completed controls. It cannot certify a counterfactual rollout.

## Accounting and reproducibility

The maximum start-to-finish reserve is 23,094,334 steps against the 24-million cap. The 306 historical comparators used 858,468,795 steps. Their full scheduled reserve sums to 4,200,982,552. The tighter bound on additional work beyond historical stops is 3,215,061,593 steps. The original empty pool is already charged. Charge just the new commitment there and every subsequent decision. Keep the cost of rerunning from zero separate from the policy's incremental work. Reference construction, fixed playback, candidate rollouts and commitments enter simulation totals. Fresh replay checks, opaque verifier work, extra score reads and other overhead need separate treatment.

Run `python3 -B tools/acg_fallback_audit.py` on the public ledgers. Add `--local` in the sealed checkout for manifest, dispatch, private row and phase-order checks. The [checker](../../../../tools/acg_fallback_audit.py) uses the original release, deadline and stops ledgers plus the existing standard-library Pulse draw counter. With the complete short-panel ledger it checked 353 shared decisions where the long pool was empty, including all 140 first failures. It reconstructed the short rollout cost by truncating each stop at the commitment boundary. Comparisons end at the first action divergence.

Before complete results arrived I exercised the checks on an in-memory set of 306 synthetic records constructed around historical charges. A separate synthetic successful intervention passed. Fifteen corrupted variants and an altered short-policy cost were rejected. These tests provide no new scientific outcomes.

| Local commitment | SHA-256 |
|---|---|
| Plan | `48b952dff2ef96e15fe63e88a7c6b4330f60a423522c19ff129bd56afd1eb435` |
| Controls manifest | `4f1d26c0b31b001ca35e3b0dab4b7401019eef18dc424ee96e8dfc9eaa719b9c` |
| Empty-pool manifest | `ab4034167c667b7587cafb587de597d0b55842e92e09a6093d4a123a51cc0370` |
| Controls public ledger | `6b4ecc22f0c3cdd6853a23ab3eb384221bfee4bcc43b7785e4216dd51eff9058` |
| Empty-pool public ledger | `06b1f0f6e55fa2f06dcb1bd4a6232688c9a23725e51d40c031b2e02ed4cc2796` |
| Python driver | `a35fc9cc1fc0aa998b0d29477c894123affeff76c45a35a763abda935960c01b` |
| JavaScript worker | `7554bed2311c13ab25e4e5c8c6264a8374fbb90c5a689664d476651f6a63a2ad` |
| Selection policy | `4d40779dcf689070a9cb6a472f4ff76c96e65070a04eb94e0e0477a9fb244956` |
| Unit tests | `58e647f1a0140e1ad307c47938a5a34aac048279c1b07a2eda0a9626c0baa0ba` |
