# Independent audit of the 16M repetition

**Completed audit, 28 December 2026.** The reduced and private records passed the checks for all 16 scheduled jobs. At 16M the eight runs with intermediate cutoffs ended with an empty candidate pool. The eight without them reached the final time limit. No run finished or exhausted its step budget.

## Scope and prior information

The [current protocol](protocol.md) supersedes the [unsealed draft](draft-dec27.md). The current design reruns every arm after the completed [8M experiment](../pruning-factorial/independent-review.md). It retains all four deliberately selected prior failures, both score endpoints and both intermediate-checkpoint settings. The larger budget and original no-cutoff outcomes were informed by earlier runs, so the rerun offers a reproducibility and budget sensitivity check. It adds no new handoffs.

I reconstructed the 16 jobs from the original stop ledger and checked their order against the private schedule. The 16M JavaScript driver is byte-for-byte identical to its predecessor after replacing the single cap literal. This leaves the score, proposal stream, checkpoint rule, action length, cutoff application and conservative next-decision reservation unchanged. The 16M plan includes the complete earlier 8M ledger, including its technical interruption and the two budget censors.

The upper bounds below include the reference lap, 9,000 ticks of playback, 129 full rollouts per decision and one commitment. The final time limit at T + 300 ms can shorten both the commitment and the forecast. The step cap determines whether a decision may start. Each disabled-cutoff run used its exact bound. These bounds apply to the four selected handoffs.

| Track | Original maximum | Short maximum |
|---|---:|---:|
| Desert 1 | 7,759,102 | 2,171,209 |
| Summer 7 | 10,861,922 | 2,955,899 |
| Winter 3 | 12,544,904 | 3,381,518 |
| Winter 5 | 4,219,608 | 1,276,086 |

## Recorded outcomes

All 14 uncensored 8M rows reproduced every recorded simulation field except the cap and timing. The two earlier censors remain budget stops in the 8M results. Both occurred at frame 24,000 after 15 decisions in long-scoring runs without intermediate cutoffs. Each fresh run reproduced all 15 decisions and their cumulative charges before continuing.

| Prior censor | 8M ticks | 16M ticks | Further decisions | Final frame |
|---|---:|---:|---:|---:|
| Summer 7 | 7,795,129 | 10,861,922 | 8 | 31,429 |
| Winter 3 | 7,798,378 | 12,544,904 | 11 | 34,678 |

All four long-scoring runs without cutoffs matched the earlier full searches on the recorded starts, choices, draws, charges and terminal outcomes. With short scoring and cutoffs enabled, the planner committed three times on Desert 1, once on Summer 7, twice on Winter 3 and once on Winter 5. These seven decisions matched their counterparts with cutoffs disabled. At each next decision, switching off the cutoff changed the count of finite slots from zero to 129. An empty pool ended the search before the car reached the projected expiry tick.

Across the 16M grid I counted 167 decisions, 159 commitments and 20,511 finite slots among 21,543 evaluated slots. Slots may duplicate inputs. No recorded expiry occurred at the scoring endpoint. No successful outputs required replay or a strict crossing check. Commitment playback is unguarded and the legacy cutoff can miss a late checkpoint crossed on the expiry step. The logs cannot establish equality of unrecorded physical states or show that a different planner could never finish.

The two grids used 40,162,883 and 47,976,202 charged simulation ticks. Completed 16M jobs reported 1,518,399,051 microseconds of internal CPU time, 1,774,547 milliseconds of internal elapsed time and 1,780,468 milliseconds summed across coordinator job timers. These timings exclude the interrupted attempt. Neither elapsed sum measures end-to-end time. Generation, setup, overhead and verification fall outside the simulation charge.

## Source and restart record

The private manifest digest is `064ed3d9bb21f50bd6135904d0193538b95929122920d604577698d6425c1740`. All 123 named input hashes matched at inspection, including the original and new acquisition code, 8M manifest and ledger, reference data, runtime executables and local game inputs. The recorded runtime is Node 24.11.1 and Python 3.12.3. The local plan's timestamp preceded the earliest private output. This is internal evidence of file identity with no independent time registration or proof of every runtime read.

The archived dispatch snapshot has SHA-256 `462c590fde09f6a359cac47dd562b862ca5bb123829fd044358fedfedea3dcfc`. It shows ten completed jobs, Winter 3 Once with long scoring and cutoffs disabled in progress, and five pending jobs. The restart entry records coordinator exit 143 before an atomic result for that attempt. I checked the snapshot against the completed dispatch. The first ten entries were unchanged, the manifest and all 16 job identities and positions matched, and the repeated eleventh job linked to that snapshot. Its original start was 05:57:26 UTC, the restart was at 06:02:08 UTC and the final dispatch closed at 06:19:26 UTC. The abandoned attempt has no recoverable outcome or step total.

The [reduced ledger](../../../../results/research/acg-followup/pruning-factorial-16m/results.json) has SHA-256 `6c144166a47b76ba4c0186ab468e04194756c17077ff783b568e42eb0f7aca00`. All completed private records agreed with their reduced fields. I separately compared every entry of the [32-row grid](../../../../results/research/acg-followup/pruning-factorial-16m/grid.csv) and every numerical cell of the [report](report.md) and [LaTeX table](../manuscript/tables/two-caps.tex) against the two ledgers.

## Reproduction

From the repository or numerical archive root, run `python3 tools/acg_pruning_extended_audit.py --study pruning-factorial-16m`. The [independent verifier](../../../../tools/acg_pruning_extended_audit.py) uses the earlier reduced audit and imports no acquisition code. It reconstructs the proposal draw counts, conservative step reservations, charges and classifications. On the original checkout add `--local` for named-file hashes, the cap-only source comparison, dispatch and private record checks. I checked the interruption snapshot separately. Run `python3 tools/acg_horizon_reports.py factorial` to compare the saved tables, report and summary against their regenerated contents.
