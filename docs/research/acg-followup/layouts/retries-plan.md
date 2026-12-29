# Three further search streams after eight seconds of borrowed playback

Local acquisition protocol dated 28 December 2026. The [companion analysis plan](retry-criteria.md) fixes the Default and Filtered allocation rules and the readout. This test was prompted by a prior experiment on the five original layouts. We know the generation, qualification and prediction records on the nine further layouts, the 101 immediate finishes and eleven early playback exits in this assignment. The original crossed recovery collection has started. Its finish outcomes have not been consulted in preparing this schedule. These are local commitments on previously studied tracks. There is no external registration or assumption of independent directions.

## Fixed assignments

Select every eligible pair from the [nine-layout study](protocol.md) using only its frozen generation, qualification and prediction inputs. Retain both receiving directions. Use the receiver's prefix through cut b, the partner's controls for the subsequent 8,000 ticks and the original starting lap as the planner's guide. This gives 108 assignments from 54 pairs. Across Desert 2, Desert 4, Desert 5, Summer 1, Summer 2, Summer 3, Summer 6, Winter 2 and Winter 4 there are 8, 7, 6, 3, 8, 7, 1, 8 and 6 pairs respectively.

Acquire rounds 1, 2 and 3 on **every** assignment from zero. Include the eleven known early playback exits each time. Do not skip based on any prior finish, empty pool, budget admission, guide recommendation or screening rule. This gives 324 new jobs with keys `[track, replicate, receiver, round_no]`. The initial attempt (round 0) is the source-guide, borrowed 8 s entry from the existing crossed study. That ledger enters the comparison only after completion. It is outside the retry acquisition inputs.

Dispatch by decreasing starting time T, then ascending track and replicate, Standard receiver before Once, then rounds 1 through 3. This order manages CPU load. Within-layout budget visits follow the separate [analysis plan](retry-criteria.md).

## Proposal streams

Keep the original Mulberry32 and Pulse implementation. Both directions of a pair share one stream per round. Use separate stream starts across the three rounds and across pairs. The 1,660 previously listed starts, all 144 nine-layout generation and initial recovery starts, and 366 earlier five-layout retry starts give 2,170 distinct prior labels. The earlier retry ledger's SHA-256 is `0c5092e20910748a55019b58a09c9898b98e1ef1160ebe48831a34d4429cd1d6`.

In order of rounds 1 through 3, visit pairs in ascending (track, replicate) order with zero-based ordinal i among the 54 eligible pairs. Start at 874,000,000 + 1,000,000 × (round − 1) + 1,000 i. Try that label and the next 999 in order. Use the first whose starting counter is at least 100,000 draws in either direction from every prior and previously assigned fresh start on the circular 32-bit counter sequence. To index positions, multiply the label by the modular inverse of the Mulberry32 increment 0x6D2B79F5 modulo 2³².

Stop on insufficient space. The independent scheduling check must reproduce all 162 labels. Consume skipped draws to the scheduled handoff even on a playback exit. Verify cumulative draw counts by absolute decision time and require all draws, including the final possible decision, to stay below 100,000. This prevents overlap between the fresh draws and the stated guarded spans. It makes no statistical independence claim.

## Unchanged planner and validation

Use `tools/acg_layout_recover.mjs` unchanged. It builds the three reference traces in the same order, plays the fixed inputs and, if still eligible, uses only the starting lap for search. The Standard controller commits one second at a time with up to three seconds of additional lookahead, one unedited candidate and 128 Pulse edits. Retain the original checkpoint cutoffs at source crossing plus 2,000 ms and the final limit L = T + 300 ms. Checkpoint crossings remain mandatory. Preserve the original guard's treatment of a crossing on the first late tick. Record strict timing violations in verified finishes separately.

The metered cap per attempt is 20,000,000 simulator steps. Charge the three traces, applied playback, candidate rollouts and committed actions. Every finish receives an acquisition replay and a fresh-process check with the existing game verifier. For a verified finish at F this adds T + 3F direct steps and two opaque verifier requests. The [analysis plan](retry-criteria.md) specifies a full reserve including all direct checks. It sums to 703,939,644 per round and 2,111,818,932 across these 324 jobs. Release unused reserve only in the separate schedule analysis. All attempted work is recorded here, including cases the rules would decline.

The stored handoff must match the corresponding pre-search prediction in frame, checkpoint, input digest, exposed state, position, heading and guide scores. Keep the exact finish recording privately on success. Retain each final-limit tape privately and include its recording digest and exposed terminal metadata in the reduced output. No game-verifier verdict is assigned to failure. The numerical audit can check the records and counts but cannot rerun game physics from hashes.

## Provenance and execution

Seal the two local plans, driver, worker and dependencies, tests, independent numerical checker, previous labels, fixed sources, original generation, qualification and prediction records, simulator files, runtimes, stream table and exact 324-job order before retry dispatch. SHA-256 digests bind the named files. They provide no external attestation or exhaustive trace of runtime reads. Run at most three concurrent nice +8 jobs in the offline environment, with a 90-minute search subprocess timeout and five-minute fresh verification timeout. Preserve all attempts, stop new dispatch on technical error, and document any correction before resuming. Keep recordings, original game assets and full private manifests under restricted, ignored paths. No external game access or leaderboard submission.
