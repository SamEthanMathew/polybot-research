# Sensitivity to rounding the matched time

**Exploratory decision on 17 December 2026 at 20:42 UTC.** Three seconds after the first different commitment, the Relaxed winner matched a row exactly 1 ms ahead in 311 of the 400 [reconstructed pools](../../../../results/research/acg-extension/split_cases.csv). Time is sampled at 1 ms intervals. This raises the question of how much the disagreement relies on rounding to a whole millisecond. The [original plan](protocol.md), the [split replay](split-plan.md) and the 110 shorter searches remain unchanged. No transfer result has been inspected.

This is a local sensitivity check on every existing first disagreement. Use all 129 candidates in each of the 400 pools. No new lap outcomes are sought. Changing the rank on these fixed pools cannot reveal which lap a planner with a different score would eventually find.

## Locked diagnostic

Reproduce the pools from the same inputs, reference, original planner and streams. Require exact agreement with the existing 51,600 score pairs including invalid entries. Check RNG counts, winner indices, equivalence of committed inputs and all original split digests. Preserve finite masks, finishes, truncations, stable ties, match row, speed, distance, heading and eligibility.

For endpoint position x and its original nearest sampled reference position p at time u, compare the two line segments from p to its immediate neighbours within the original time window. For a neighbour with displacement v, project x − p onto v. Clamp the scalar projection to [0,1] and use zero for zero length. Keep the point closest in Euclidean distance. Prefer the original row on a tie with it and examine the earlier neighbour first. The signed time refinement δ is minus the projection fraction for the earlier segment and plus the fraction for the later segment. If neither segment gives a closer point, use zero.

Since p was at least as close as the neighbour, 2(x − p)·v ≤ v·v. Thus |δ| ≤ 0.5 ms. Check this numerically, with 1e−9 ms roundoff tolerance. Re-evaluate each score by replacing only u with u + δ. Both scores subtract the same δ per candidate. This deliberately isolates the clock. It does not change the geometry, reference speed, eligibility, input proposal or horizon. Subtracting a common per-pool constant is unnecessary.

## Report

- How often do the two original winners keep their respective pairwise preferences after this correction? Count strict rankings, ties and reversals under each rule. Include the number with original gaps greater than 1 ms, which cannot reverse under this perturbation bound.
- After ranking the entire pool, how often do the rules still choose different committed bytes? How often does each rule keep its original inputs, and how often does the new choice equal the unedited continuation?
- Report the full panel and each track separately. Provide the signed corrections and within-pool equivalence classes for recalculation, with no game states or recordings. Use no hypothesis tests. Retain all results and charge the diagnostics separately.
