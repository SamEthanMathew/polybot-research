# Adaptive one-pair recovery result

All eight conditions in the [fixed recovery plan](recovery-plan.md) completed. At the three-second handoff, both own-playback attempts and one of the two exchanged-playback attempts finished. At eight seconds, both own-playback attempts finished and neither exchanged-playback attempt finished. These are outcomes for two directions from **one selected pair**, on a known Winter 1 layout and reference. They are exploratory observations, not independent confirmation or an estimate for a population of tracks or source laps.

The reference time was T=16,977 ms, so the final finish cap was **17,277 ms**. A blank finish below is a failure under this cap or the earlier checkpoint rules, not evidence of physical irrecoverability.

| Playback | Receiver | Controls | Finish (ms) | Terminal outcome | Charged ticks |
|---:|---|---|---:|---|---:|
| 3 s | Standard | Own | 17,215 | Finished | 5,568,691 |
| 3 s | Standard | Exchanged | — | Reached final time limit | 5,580,776 |
| 3 s | Once | Own | 17,158 | Finished | 5,538,759 |
| 3 s | Once | Exchanged | 17,003 | Finished | 5,460,217 |
| 8 s | Standard | Own | 16,975 | Finished | 2,877,096 |
| 8 s | Standard | Exchanged | — | Checkpoint deadline before handoff, frame 9,345 | 26,322 |
| 8 s | Once | Own | 17,161 | Finished | 2,965,054 |
| 8 s | Once | Exchanged | — | Reached handoff at frame 10,000; no finite candidate | 475,897 |

Paired over the two receiving directions, the 3-second cells are **both finish 1, only own finishes 1, only exchanged finishes 0, neither finishes 0**. The 8-second cells are **both 0, only own 2, only exchanged 0, neither 0**. The prescribed same-stream comparisons show what happened in these two protocols; changing the duration also changes road position, elapsed time, remaining allowance and state. It does not isolate a duration effect or identify a general threshold. The own controls are oracle-like: both original continuations were already known to finish. The second source for an exchange is assumed available.

## Selection and validation

The preceding [paired-feasibility study](paired-feasibility-report.md) attempted two pairs on Desert 3 and Winter 1 after the prior source pilots had been inspected. Desert 3 was ineligible because Once did not finish. Winter 1 had two verified continuations, distinct prefixes and future windows, and satisfied the specified position/heading gate. It was the only eligible pair; no replacement or other recovery pair was sampled. Its source and track were previously used by the project, and the pilot is adaptive. Even its two receiving directions share the same reference and random stream.

The five successful recovery outputs were replayed from tick zero in fresh processes, verified by the game's own verifier, and independently checked for strict reference-plus-2,000-ms checkpoint timing; none violated that strict bound. The three failures are retained with their terminal stages and have no separately verified successful finish. The original planner's late-checkpoint semantics were preserved: crossing a checkpoint one tick after its nominal deadline can evade its internal timeout because the checkpoint index advances first. The independent audit here uses the same game engine, not independent physics.

The [complete reduced ledger](../../../../results/research/acg-followup/independent/recovery.json) contains all eight attempts, timing, simulated work, release measurements, terminal stages and validation summaries. All 78 inputs sealed before acquisition still match their recorded SHA-256 values. The read-only [recovery audit](../../../../tools/acg_independent_recovery_audit.py) recomputes the paired cells, verifies scheduling, recorded inputs, common random-draw alignment, control-lock hashes and charged ticks, and replays all five finishes again in fresh processes. It also checks the retained two-pair eligibility flow. No recordings or controls enter that ledger; private files stay in the ignored runs tree. There was no automated leaderboard activity.

The eight attempts charged 28,492,812 simulation ticks and 488.7 planner CPU seconds, excluding fresh replay checks and prior source and continuation generation. Summed per-attempt elapsed time was 574.9 seconds, including the immediate finish checks. The narrower evidence is useful for planning a properly powered, predeclared study with multiple separately obtained references and layouts; it cannot support an inference or acceptance claim by itself.
