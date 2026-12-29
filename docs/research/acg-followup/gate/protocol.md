# Two-proposal matched-cap decision feasibility pilot

Prospectively specified 26 December 2026 UTC, before these pilot outcomes. No external registration. The existing exchange and recovery outcomes have been inspected, so this is exploratory and cannot confirm a novel gate.

## Scope and cohort

Select the lexicographically first eligible (seed, worker) pair on each of desert-1 and winter-5 from the original 122 pairs, independently of the new outcomes. Use both receiving directions (four receiving cases). Both original continuations were selected because they already succeeded on their respective original prefixes. They are available for free at the decision; generation and retrieval costs are excluded. This is an unusually favorable, selected-information setting, not an online acquisition study. Runs use the existing private local simulator and do not contact or upload to any game service.

Starting from the receiver's verified prefix ending at the first disputed-second boundary `b`, compare four policies with the same track-specific work cap `20*T + 30000` tick-equivalents, where `T` is the starting-lap duration in ms:

* **Own:** execute the entire already-known own successful continuation. This is an information-advantaged reference, not an ordinary practical baseline.
* **Immediate:** immediately perform a single rolling replan.
* **Always donor:** execute the donor's next 3 seconds, then replan.
* **Gate:** from the same boundary independently simulate 3 seconds of donor controls and 3 seconds of aligned starting-lap controls. Accept the donor only if it reaches the full 3-second boundary without violating a checkpoint limit and its Standard end score is no worse than the starting-lap rollout's; otherwise reject it and replan immediately. A nonfinite reference score is treated as infinity; the donor score must be finite. Restore the same pre-gate state after both comparisons. This is a fixed one-step heuristic; it has no oracle access to completion.

The replanner uses the original Standard scoring and checkpoint/final constraints, one-second decisions and three-second lookahead, but uses only two random Pulse edits and the unedited candidate per decision, rather than 128 edits. Common streams are aligned by absolute segment; the seed matches the release experiment. No success is presumed for searched runs. Checkpoints must meet the reference crossings +2 s and final time must be at most `T+300` ms for all arms. 3-second commitment is cut short and fails if a checkpoint deadline is violated.

## Accounting and verification

Each arm receives the same cap, not necessarily the same consumed work. Charge every instrumented simulator step for reference construction, prefix reconstruction, gate rollouts, committed playback and candidate search, including final full replay. The simulator's separate built-in game verifier is opaque to the step meter; reserve and charge `finish_ms` tick-equivalents for its one verification call, clearly designated as a nominal proxy, not an observed engine-instruction count. The total includes the instrumented full replay plus that charge, and the script enforces the cap with conservative worst-case reservation for each candidate pool and verification. Report actual metered ticks, proxy and cap separately, plus process wall and CPU times; don't interpret them as equal wall-clock or real-time control budgets. A failed transcript needs no successful-output verifier call. Record all failures. Budget exhaustion is an explicit failure, not silently discarded. An independent external verification is outside the decision budget and can be done only after these outputs have been saved.

## Analysis and limits

Report each of four cases and each arm, per-track completion and retained gain `max(0,T-finish)` with zero on failure, gate decisions, cost components and timings. Inspect discordance and do not claim statistical significance or infer general performance from four dependent, selected examples. A successful own arm verifies the oracle-like own-playback control, not a new algorithm. A negative gate result is publishable only as a transparently limited diagnostic. The small candidate pool, free donor availability, two tracks, small sample, opaque verification cost and unmeasured CPU costs of input preparation limit generalization. Changes to existing sealed experiment files are out of scope.
