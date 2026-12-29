# Retrying only cases with a committed move

This is a **post-hoc analysis** of the [completed retry experiment](report.md). We knew all measured outcomes, including the fact that zero of the 140 receivers with empty first pools had finished in the three new streams. We knew the original budget rule admitted 399 calls for those cases. No new measurements or tuning runs enter this comparison.

Keep the five separate layout reserves, original seed and receiver order, measured charges, stream order and maximum of three retries. Everyone gets round zero. A finish ends retrying, as does an exit before the first search. For the new rule, also stop retrying if round zero made no commitment. The rule uses the initial attempt only. It never screens a decided case on a future trial or a forecast of its outcome. This defines a procedural alternative that could be tried on new batches.

Compute two different quantities.

1. **Delete** only calls that the original allocation admitted for cases with no round-zero move. Leave all other calls alone. This is a direct cost subtraction using the completed schedule. It measures gross savings and does not admit new calls.
2. **Reallocate** the resulting balance within each layout. Before each retry consult only the current balance, the reserve, whether the first attempt made a new commitment and whether the case has already finished. Rebuild the schedule from the beginning. Measure each round's visits, admitted retries and verified finishes, cost, changes relative to the default allocation, gains over the starting and receiving times and unused steps. The first attempt still pays the full original charge. Check all six orders of the fresh streams and the original rotations and reversals separately for this alternative. Keep all results.

A late finish on an assigned case is valuable only within the experiment's time limit. Saving a call does not imply that its eventual outcome was predictable. Reusing the outcomes that motivated the rule gives no independent test of its value on other tracks or streams. No benefit for wall-clock time follows from the simulated-step meter.
