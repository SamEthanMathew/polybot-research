# Where the checkpoint cutoffs saved simulator steps

Independent exploratory check, 28 December 2026. I read the two original reduced ledgers directly with a separate Python calculation. I joined noncontrol assignments by track, seed, worker, receiver, playback source and duration. The 976 assignments reuse 244 receivers from 122 selected pairs across four conditions. Each condition has 244 assignments.

**Most of the savings came from stopping search before further decisions.** After eight borrowed seconds, 5,173 calls to evaluate an entire candidate pool occurred only with intermediate cutoffs disabled. They used 2,459,855,892 steps, or 98.49% of the 2,497,453,733 steps saved. All six playback exits, 140 first empty pools and 49 later empty pools contributed to that total. No additional finish resulted.

## Checking the accounting

The two workers differ by clearing the intermediate checkpoint limits. The final time allowance and game checkpoints remain. For every row I checked that total steps equal the starting lap duration in ticks plus actual prefix and playback ticks plus the sum of logged decision costs. The reference and the controls through the cut are common. A call starts at tick `a` and evaluates 129 slots, then replays any chosen commitment. All guarded calls have a counterpart at the same tick with identical cumulative random draw counts. A guarded empty pool is a **shared call**. Only subsequent calls occur exclusively without cutoffs. A playback exit gives no guarded calls.

All step differences below subtract the guarded cost from the cost without intermediate cutoffs. The percentage divides the steps at additional calls by **steps saved**, whereas the original efficiency comparison divides steps saved by total steps without cutoffs.

| Playback | Steps saved | Playback steps | Shared calls | Difference at shared calls | Additional calls | Steps at additional calls | Share |
|---|---:|---:|---:|---:|---:|---:|---:|
| Own 3 s | 97,138,251 | 0 | 7,590 | 6,255,018 | 203 | 90,883,233 | 93.56% |
| Borrowed 3 s | 670,214,465 | 0 | 6,399 | 11,543,236 | 1,406 | 658,671,229 | 98.28% |
| Own 8 s | 93,253,524 | 0 | 6,376 | 5,437,084 | 195 | 87,816,440 | 94.17% |
| Borrowed 8 s | 2,497,453,733 | 6,396 | 1,470 | 37,591,445 | 5,173 | 2,459,855,892 | 98.49% |
| All assignments | 3,358,059,973 | 6,396 | 21,835 | 60,826,783 | 6,977 | 3,297,226,794 | 98.19% |

The total fell from 13,924,635,505 to 10,566,575,532 steps. Of the difference at shared calls, 281,000 steps were extra commitments after an empty guarded pool and 60,545,783 were rollout steps. The additional calls include another 6,807,282 commitment steps. I calculated committed steps at each reached decision as the smaller of 1,000 and the number of ticks from its start to the recorded terminal frame.

## Did selected slots change before the guarded search stopped?

I compared indices only when both calls had winners. A missing winner (index −1) is counted separately. In particular, ending early in playback leaves no comparable index.

| Playback | Shared calls with two winners | Calls with different winners | Assignments with any differing winner | Shared calls empty with cutoffs |
|---|---:|---:|---:|---:|
| Own 3 s | 7,576 | 8 | 1 | 14 |
| Borrowed 3 s | 6,334 | 30 | 4 | 65 |
| Own 8 s | 6,363 | 0 | 0 | 13 |
| Borrowed 8 s | 1,281 | 3 | 2 | 189 |
| All assignments | 21,554 | 41 | 7 | 281 |

All seven affected assignments failed under both rules. Six guarded searches later emptied and one reached the final limit. Both affected eight-second borrowed assignments were on Desert 1. Removing all seven assignments in a sensitivity check leaves 3,266,016,327 of 3,324,855,299 saved steps (98.23%) at additional calls. Across all 591 finishes, the time, applied-input digest and winner indices agree.

**Interpretation.** Shared calls are matched in scheduled time. Different previous choices may have changed the car and candidate pool. Even equal indices and draw counts cannot establish identical candidate inputs. An early cutoff on the unedited rollout can leave part of the edit template at its default keys. The sums describe work under two specified policies. They cannot establish the safety of pruning, the impossibility of recovery, or the savings from shortening individual rollouts while holding later search fixed. The step meter excludes obtaining the solutions and verifying outputs. Elapsed-time savings require separate evidence.

## Checked inputs

* [release.json](../../../../results/research/acg-exchange/release.json) SHA-256 `55e96c7432a82038f25a91cdc8bd1e2b5c036d66b8ce6802cb6979e758f3946e`
* [deadline.json](../../../../results/research/acg-exchange/deadline.json) SHA-256 `63de26651169842078356ff4277f86c0a26130caef3b4a79ac1d7aa2f56db905`
