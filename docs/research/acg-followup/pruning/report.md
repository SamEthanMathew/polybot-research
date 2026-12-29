# Continuation-pruning pilot

**Exploratory result.** All eight pre-scheduled jobs completed. In four deliberately selected historical first-pool failures, the original policy's 3-second additional lookahead gave zero finite first candidates and selected no action. A one-commitment scoring horizon gave **129 finite first candidates in each case** and committed one to three actions, but every alternative run subsequently reached another empty pool; **none of the eight runs finished** under the original T+300 ms limit and legacy checkpoint rules. This is evidence about four selected situations and two specific policies, not an estimate for a population or proof that a different controller cannot recover.

![Actions committed before the next empty pool, for all four selected cases](../../../../results/research/acg-followup/pruning/pilot.png)

The [vector figure](../../../../results/research/acg-followup/pruning/pilot.pdf), [complete reduced ledger](../../../../results/research/acg-followup/pruning/pilot.json), and [eligibility flow](../../../../results/research/acg-followup/pruning/eligibility.json) include all selected cells. The chart was designed after these exploratory outcomes and shows every case; no outcome-based filtering was used.

| Track / receiver | Seed / worker | Original: finite first / actions | Short: finite first / actions | Final frame, original / short | Ticks, original / short |
|---|---:|---:|---:|---:|---:|
| Desert 1 / Once | 7 / 0 | 0 / 0 | 129 / 3 | 9,000 / 12,000 | 515,180 / 518,180 |
| Summer 7 / Standard | 8 / 1 | 0 / 0 | 129 / 1 | 9,000 / 10,000 | 222,793 / 223,793 |
| Winter 3 / Once | 7 / 0 | 0 / 0 | 129 / 2 | 9,000 / 11,000 | 427,282 / 429,282 |
| Winter 5 / Standard | 7 / 2 | 0 / 0 | 129 / 1 | 9,000 / 10,000 | 234,222 / 235,222 |

Each cell executed the receiver's own verified prefix, eight seconds of borrowed inputs, and then the assigned search. Finite options and committed actions count only the replanning stage. The shorter policy changes the scoring endpoint as well as the horizon, and its different choices change subsequent states; the results do not isolate a pure pruning effect or establish that any alternative would eventually finish. Matching caps do not mean matching actual work. All eight runs terminated with `no_candidate`; none was budget censored or reached the finish-time limit. No first or later decision had a candidate recorded as already expired exactly at its scoring horizon.

## Selection and integrity

The [local protocol](protocol.md) was fixed after prior outcome inspection and before the eight new attempts. It selected four track/receiver cells, balanced two Once and two Standard receivers, and then the first eligible seed/worker in each. The eligibility population was the 100 already-known pools whose 129 fixed-follow-on candidates stopped after the one-second action; 96 eligible rows were not selected. Six earlier cases had stopped before release, and 40 failed within the proposed action. Selection therefore deliberately targets an already observed failure mode; these are not fresh, independent episodes.

The original-policy jobs reproduced their corresponding old release records exactly in first decision, chosen index, draw count, terminal reason, prefix and lock digests, and simulator ticks. All eight used the same per-run 8,000,000-tick cap and consumed 2,805,954 ticks in total, including references, fixed playback, rollouts and commitments. Their combined planner CPU time was about 78.5 seconds. Verifier work and source generation are outside that cap. Since no run finished, there were no new successful outputs to pass to the game verifier or strict crossing audit; the failure outcomes are not independently verified as successes or impossibility results.

The original own continuations were verified historically from their own original prefixes: Desert 1 finished in 25,216 ms, Summer 7 in 31,129 ms, Winter 3 in 34,356 ms and Winter 5 in 18,306 ms. They are information-advantaged known-feasible references, not evidence that an original plan remains feasible after irrevocably executing borrowed controls. Both new policies operate after borrowed playback and preserve the original driver's next-unpassed-checkpoint semantics, including its one-tick crossing ambiguity and its scoring-boundary behavior; they are not strict-boundary counterfactuals.

The pre-run manifest hashes 105 named inputs, including the protocol, schedule, driver dependencies, local game assets, private source files and runtime executables. It is a local commitment, not external registration or a complete operating-system file-access proof. All eight cases were rerun in separate fresh processes and matched every non-timing field; the [audit](../../../../results/research/acg-followup/pruning/audit.json) records this check. The reruns use the same code and game engine, so they are not independent physics. All activity is offline and no automated runs are uploaded to a leaderboard.
