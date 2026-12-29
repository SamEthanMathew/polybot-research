# Independent audit of one-commitment scoring

**Completed ledger audit, 28 December 2026.** All 976 scheduled rows passed the numerical and private checks. Across 488 matched cutoff comparisons, the short planner chose an action at 4,193 shared decision times. Every one of those decision records matched across settings. At 413 other shared times, the cutoff rejected all 129 slots. No guarded pool had both a finite and a rejected slot.

## Schedule and scope

I reconstructed the [planned panel](protocol.md) from the earlier 488 eight-second rows under the legacy polling rule and 488 without intermediate cutoffs. The schedules agree on 122 selected pairs across five tracks, each with two receivers, own and exchanged playback and both cutoff settings. The respective receiver counts are 60, 76, 48, 46 and 14 for Desert 1, Summer 5, Summer 7, Winter 3 and Winter 5. Tracks, prefixes and random streams recur. The 976 new runs are repeated conditions on 244 receivers. Four selected borrowed cases have already appeared in the shorter pilot. The analysis is exploratory.

The plan's reference to ascending receiver order is imprecise. The manifest specifies ascending track, seed and worker, followed by Standard then Once. Within each receiver the sequence is borrowed then own, each with legacy then disabled cutoffs. This discrepancy has no effect on the comparison set. Six guarded borrowed runs stopped before the handoff, five at 7,796 ms on Winter 3 and one at 9,624 ms on Summer 5. The corresponding planned handoffs were at 9,000 and 10,000 ms. All 482 comparable pairs of handoffs had equal recorded digests and release measurements. These checks concern exposed observations. They cannot establish equality of hidden engine state. A [separate replay diagnostic](../slot-replay/restart.md) showed that bytes after the final decoded field can vary across newly created cars.

## Paired outcomes

The following counts compare the original forecast and short scoring with each intermediate-cutoff setting. Turning the cutoff off preserved all finish indicators, times and completed-input digests within each scoring policy. The two settings therefore give the same table.

| Planned window | Both finish | Long only | Short only | Neither | Long total | Short total |
|---|---:|---:|---:|---:|---:|---:|
| Own | 12 | 208 | 5 | 19 | 220 | 17 |
| Borrowed | 1 | 22 | 0 | 221 | 23 | 1 |

Of the twelve shared own finishes, seven matched in time and completed-input digest. The shared borrowed finish differed on both. The overall loss for short scoring masks one reversal. All five short-only own finishes occurred on Winter 5, where the short policy finished 12 of 14 and the longer policy finished 7 of 14. The short policy achieved no improvement over the starting reference in any condition.

## Shared decisions and stopping

I joined the two cutoff settings for each receiver and planned window and checked every shared decision directly. An accepted decision has a selected slot. An empty decision has none. The table counts all shared decisions, including the final comparison in an empty pool. Six guarded playback exits had no shared decision. Forty other borrowed attempts had an empty first pool. The remaining 442 assignments had at least one accepted decision in both runs.

| Planned window | Shared decisions | Both accepted | Empty with cutoff | Additional calls without cutoff | Shared crossings |
|---|---:|---:|---:|---:|---:|
| Own | 3,299 | 3,116 | 183 | 3,347 | 388 |
| Borrowed | 1,307 | 1,077 | 230 | 5,339 | 60 |
| Total | 4,606 | 4,193 | 413 | 8,686 | 448 |

All 4,193 accepted decisions had 129 finite slots with and without cutoffs. Every logged field matched, including start, slot index, draw count, candidate counts and charged steps. There were 467 baseline winners among them. The 448 committed-car crossings through the shared interval also matched. Sixty-nine assignments had identical complete decision records, covering 18 finishes and 51 unfinished runs at the time limit. The other 419 disabled runs reached the final limit after their guarded counterpart had already stopped.

On these cases the cutoff stopped short searches without changing a recorded choice where both settings selected an action. The archived logs omit individual score vectors and committed input bytes for unfinished attempts. Equal slot indices alone cannot certify identical controls or trajectories. The [40-job independent replication](../slot-replay/independent-review.md) compared the new score vectors, segment and exposed-record digests and crossing observations in its 150 jointly accepted pools. They agreed across settings for all 19,350 slots. This more detailed comparison pertains to the selected subset. The result need not transfer to longer forecasts, where a candidate may expire after its proposed action.

### Post hoc check of all 413 short-scoring empty pools

The following comparison was added after acquisition. In every empty pool, all 129 slots stopped at the same next pending checkpoint, deadline and first forbidden tick. These projected stops lay 77 to 976 ms after the last frame reached by the selected car. I tracked that same checkpoint in each corresponding cutoff-free run.

| Window | Empty pools | Crossed on time | Crossed late | Unpassed by final limit |
|---|---:|---:|---:|---:|
| Own | 183 | 0 | 5 | 178 |
| Borrowed | 230 | 0 | 15 | 215 |
| Total | 413 | 0 | 20 | 393 |

The 20 eventual crossings were 101 to 31,138 ms late. Two borrowed attempts also crossed one subsequent checkpoint late. This accounts for all 22 additional post-handoff crossings in the disabled runs. No disabled counterpart of an empty-pool stop finished. Removing the cutoff can change the unedited proposal template at the rejected decision and hence the mutated proposals. This is a comparison of paired runs, without assuming that the alternative car simply continued a rejected trajectory.

## Planned diagnostic on the 140 earlier long-scoring misses

These strata were selected using the original long-scoring first pool. They overlap the 413 short-scoring empty pools above. In the 100 forecast misses the short policy committed once in 21 cases, twice in 45 and three times in 34 before its own pool became empty. In the 40 misses within the proposed first second it never committed. Each of the 18,060 final slots across these 140 cases reported the original expiry tick, checkpoint and deadline. The selected car stopped before the deadline in all 140 guarded runs. The original pending checkpoint was crossed late in seven of the 100 and one of the 40 cutoff-free runs. None of the 140 cutoff-free runs finished.

The [secondary accounting identity](accounting-note.md) held in all 140. Each earlier short commitment used 129 full candidate seconds plus 1,000 ticks to execute the selected segment. With m full commitments before the final empty pool, the total candidate steps equaled those charged to the original first pool. The difference of 1,000m therefore comes entirely from replaying commitments. The 100 forecast misses used 41,376,345 original and 41,589,345 short ticks, an increase of 213,000. Both policies used 5,570,360 ticks for the 40 earlier misses. The common expiry follows from the pending checkpoint and the timing rule. It cannot establish that another controller would fail.

## Boundaries and work

The legacy test advances the car, updates the next unpassed checkpoint, then compares its time with the reference crossing plus 2,000 ms. A checkpoint crossed one tick late can escape this test. A still-pending checkpoint expiring at a scoring endpoint can leave a finite score. Across the 22 recorded reference crossings on these five tracks, none of the nominal first expiry ticks (reference plus 2,001) coincides with either a whole-second action boundary or that track's T + 300 ms cap. There were no reported endpoint expiries in 2,308,842 candidate slots. All 36 successful runs passed strict checks from tick zero. No post-handoff crossing on a guarded committed car occurred late. The archive cannot certify every crossing on unsuccessful candidate rollouts or the full prefix of each unsuccessful car.

Short scoring changes both prediction length and the state where candidate scores are evaluated. The 8M cap includes T reference ticks, actual prefix and playback ticks, up to 129 candidate simulations and one selected commitment per decision. With playback ending at S, a conservative bound is T + S + 130 × (T + 300 − S). The largest possible bound is 5,396,953 on Summer 5. The sum over all 976 planned cells is 3,419,860,608. An earlier playback exit can only reduce the work. The archived original scoring passes had no equivalent cap and often required substantially more simulated work. Full verification, game-verifier costs, earlier generation and overhead lie outside the meter.

The 976 short jobs charged 2,299,092,903 steps across 17,898 decision calls and 17,485 commitments. No budget censor occurred. Disabling cutoffs added 1,119,888,105 steps. The 8,686 calls made only without cutoffs accounted for 1,093,924,000 of them (97.68%). Immediate checks used 796,204 replay steps and fresh-process checks used 2,386,152. Each set made 36 game-verifier calls with opaque internal cost. These steps and verification costs are separate from the planner's meter.

## Source and audit

The local manifest digest is `2b3def251d54e3642cf81cde6d9c1126c4dce19d806816741f53854a13dc16fe`. At inspection all 227 named hashes matched. These include the local Python and JavaScript dependencies, the Node 24.11.1 and Python 3.12.3 executables, five sets of track and reference inputs, 122 private source records, archived comparisons and the study plan. Its timestamp preceded the first private output. The commitment cannot attest to every runtime read or furnish independent time registration.

The [independent verifier](../../../../tools/acg_pruning_extended_audit.py) reconstructs Pulse draw counts and per-decision work bounds, checks actual handoff measurements and digest alignment, and reproduces all paired completion, terminal-stage and retained-gain comparisons overall and within track. It checks the earlier four legacy pilot trajectories and also compares the four matching short no-cutoff rows from the completed 8M grid. Those latter comparisons are supplementary integrity checks. Retained gain assigns zero to a failure, tie or slower lap.

The archived dispatch snapshot has SHA-256 `8e8a7110469b764bce1041310c1ab7bf5d29f4312db250a1ff07b178b27eeb7b`. At coordinator exit 143 it listed 122 completed jobs, six running without atomic results and 848 pending. All completed entries were retained unchanged. Each of the six restarted jobs referred to the same snapshot and original start, without a change of assignment or schedule. Their abandoned attempts have no recoverable step totals. The [completed ledger](../../../../results/research/acg-followup/short-panel/results.json) has SHA-256 `f177a01dfe0333004328179a68500f1904728cfb55e23f33afbf6a314c51c091`.

I checked all 976 private records against the reduction, then independently recomputed the 48 [condition rows and track rows](report.md), 72 overall and track-specific paired comparisons, all 280 [diagnostic rows](../../../../results/research/acg-followup/short-panel/diagnostic.csv) and all 488 [work partitions](work-partition.md). All matched. Tests on copies rejected altered slot indices, deadlines, stop frames, release checkpoints, draw counts and expiry indicators.

Run `python3 tools/acg_pruning_extended_audit.py --study short-panel --details` from the repository or numerical archive root. On the original checkout add `--local` for private-record and seal checks. The [separate replay checker](../../../../tools/acg_slot_replay_verify.py) also checks the complete jointly accepted decision records, the 413 terminal pools and the two original miss strata against the [replay summary](../../../../results/research/acg-followup/slot-replay/short/summary.json). Neither numerical check uses the simulator or contacts a game service.
