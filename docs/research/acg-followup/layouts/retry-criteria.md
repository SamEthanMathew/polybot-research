# Testing a rule for retrying an eight-second handoff

Decision dated 28 December 2026 at 16:01 UTC. This note and the [stream protocol](retries-plan.md) govern an additional analysis of the [nine layouts](protocol.md). The analyses of generation, the original 1,296 crossed recoveries and the choice of guide are unchanged. Plans and receipts are local records.

## Knowledge when choosing this comparison

The [five-track schedule](../restarts/report.md) had already finished. Of 244 assignments, 23 finished on the first stream. With a separate budget on each layout, 572 additional attempts produced six more finishes, all on the first retry. Every addition came from a case that had made a search commitment on its first attempt. None of the 140 cases with initially empty pools finished in any of the other three streams. [Removing their retries and reallocating available steps](../restarts/commitment-check.md) preserved the same 29 finishes and saved 8.5% of the default charge. This exploratory result prompted the new comparison.

On the further layouts we know all generation and qualification outcomes, the paired whole continuations, handoff geometry, predictions and pre-recorded playback exits (11 of 108 at eight seconds when borrowing), including the screen choices. We know the immediate outcomes (101 of 108 finished). The separate recovery experiment is running. Its dispatch counts, track progress, partial costs and timing information have been available for scheduling. We have not used its resulting finish data to choose this question. No new retry jobs have been dispatched. This panel uses different layouts with prior exposure to the game and recorded laps. It is neither a random sample nor an externally registered test.

## Frozen comparison

Include the same 54 qualifying pairs on all nine layouts. Each gives two receiving prefixes. All 108 receivers get their initial attempt under the starting-lap guide, with eight seconds of borrowed playback, the original clock and checkpoint cutoffs. The existing recovery ledger supplies this pass. Three additional attempts per receiver, each using a different search stream, will be collected without regard to their eventual admission. Both directions share a stream in each pair and round. Count early exits. The separate experiment with two four-second blocks supplies no information to either rule.

* **Default** follows the five-track allocation. Within a layout visit receivers in order of replicate, Standard before Once. Round zero visits all. In each of rounds 1, 2 and 3 consider each receiver still without a verified finish, except exits in fixed playback. Skip a visit when its reserve exceeds the remaining balance. Continue after a skip. Stop trying a receiver after the first verified finish, even if it is slower than the starting lap.
* **Filtered** uses the same receiver order, rounds, costs, full reserves and early exits. After the initial pass also remove all cases that made zero new commitments in search. Do not apply this filter to the result of a later attempt. Reallocate otherwise unused budget within the same layout by recomputing admissions. Earlier outcomes determine eligibility. Never look up a future attempt's cost or result before admitting it.

For each receiver let a = b + 8,000 and L = T + 300 ms. Let R be the sum of the lengths of the starting, Standard and Once laps. All three traces are constructed for each new-panel attempt regardless of the chosen guide. The full reserve for a receiver, in explicit steps, is

    B = R + a + sum over d = a, a+1,000, ... < L of
        [129 min(4,000, L−d) + min(1,000, L−d)] + T + 3L.

A layout receives the sum of B for its assignments. This covers all initial jobs. Each verified attempt finishing at F pays measured search ticks including traces and playback plus T + 3F for direct checks. Each failure pays its measured search ticks only. Release unused reserve after each visit. Keep the cost of collecting all attempts separate. The earlier generation, internal game-verifier work, cross-runtime checks, unrelated acquisition steps and wall time are outside this ledger. We have no additional experiments disabling cutoffs.

## Readout

Report the paired finished assignments and total steps of Filtered versus Default in nominal order. Primary summaries are the signed change in finishes out of 108 and the fraction of default steps saved. Even a tie in counts may conceal lost finishes. Report both exclusive counts, changes to the first accepted stream or time and the per-track totals. Compare with the common first attempt and the unaffordable-in-general union of all four streams. Show counts of finishes beating T and improving the receiver's saved lap and total positive gains. Show round-level charges, available steps, visits and additional finishes. Check actual versus charged replay work. Record which attempts are different between schedules.

Separately, among all receivers whose first decision was empty, count those making a commitment and those finishing under any fresh stream even if that stream was never admitted. Repeat for later empty pools, final limits, playback exits and first-pass finishes. These diagnostic outcomes are observations under the recorded streams, with no implication of impossibility for other choices. Repeat the two allocation rules with the six common orders of the three fresh streams. Keep the receiver order fixed. Show every order. No threshold search, pooling across panels or inferential claims.
