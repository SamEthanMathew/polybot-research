# A check on the cost of postponing a rejection

Added during acquisition on 28 December 2026, after the four selected cases and the original stop records were known. This is a secondary accounting check. The [acquisition plan](protocol.md) remains unchanged.

Suppose an original four-second forecast rejects all 129 candidates after exactly Δ physics steps each, before completing the first decision. Suppose the one-second scoring variant commits m full seconds, then rejects all 129 candidates at the same absolute step as the original forecasts. If every preceding slot runs the full second and there is no intervening finish, both searches have spent 129Δ steps on rollouts. Each short decision replaces part of a long forecast with a new comparison of candidates. The short version has also replayed m selected segments, costing 1,000m additional steps. Reference construction, prefix and pre-handoff playback cancel.

For every one of the 140 first-pool failures, check the complete logged step identity. For the initial 100 forecast misses, count how many short runs have the required conditions, report any exceptions, and give aggregate work in both variants. A match follows from timing, slot counts and the checkpoint rule. It cannot establish that the paths of the simulated cars agree or that another planner would fail. The timing identity can also hold for m = 0.

The original and new ledgers record rollout counts indirectly through charged decision steps. Check that each earlier decision reaches its nominal maximum charge and that each final slot has the same offset and expiry reason. Logs do not expose the full futures of every earlier candidate.
