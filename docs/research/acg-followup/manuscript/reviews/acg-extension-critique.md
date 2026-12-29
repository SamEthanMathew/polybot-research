# Where should a game search spend its next rollout?

Independent algorithms review, 28 December 2026. I checked the reduced records and code without running the simulator. The additional historical rescores and prospective layout recoveries were outstanding.

**Foreground one contribution.** Reciprocal exchange identifies which failed searches benefit from allowing further play. A planner can discard every move because of a predicted miss after the commitment, yet opening that pool can spend considerable work without yielding a finish. The terminal experiment differentiates near finishes from those earlier stops. This makes the 50.4-point increase in the own-minus-borrowed gap interesting to game search beyond one racing game. Give priority to the test that reopens empty pools and the independent layout comparison. Replace the two-case allowance pilot with this result.

## Suggested main-text paragraph

> Did the final limit hide recoveries? With intermediate cutoffs disabled, we retained 591 finishes and reconstructed all 385 timeouts from logged choices. Holding controls fixed through \(T+300\) ms, we allowed 1,700 ms more. After eight borrowed seconds, continuous alignment raised finishes from 23 to 45 of 244 and further search to 47. All 24 search additions came from the 26 assignments that had reached the final limit with cutoffs active. None came from the 195 stopped earlier. Across durations the gap still widened by 51.2 and 53.7 percentage points, respectively.

This asks about continuing completed histories. A planner told the later limit in advance can make different choices. The 24 additions were 313–902 ms slower than the starting lap. They measure successful completion.

## What follows from the algorithm

The [tail routine](../../../../../tools/acg_tail_core.mjs) simulates all remaining time at both decisions. Its first unedited rollout matches the aligned endpoint and applied digest in all 385 records. [Finish priority](../../../../../tools/polysim/search_g1.mjs) and deterministic execution force an equal or earlier finish for the 74 aligned successes within the first 1,000 ms. Of the remaining four, two chose an edited first segment. An edit starts a fresh alignment at 1,000 ms in its forecast, so the next unedited candidate reproduces its predicted suffix if needed. The other two chose the unedited first segment. Its continuous lookup carries an offset that the next decision resets, so inclusion alone gives no guarantee for those two. Observed agreement was 60 identical successful tapes and 18 earlier finishes under search.

Of 303 second decisions, all eight successes took slot zero. None of the 295 failures could have had a finishing slot zero because the entire remaining 700 ms is committed. Thus one search decision followed by direct fresh alignment would retain all 90 successes and times here. Skipping second rollouts removes 26,815,818 steps while still charging every actual commitment. Failed paths can change.

## Post-hoc completion policy

At the old limit, admit histories that crossed every checkpoint by its recorded time plus 2,000 ms, inclusive. Try continuous alignment first. Keep any finish. Otherwise restore the limit state, run one ordinary tail decision with the original draws, commit for up to one second and realign directly if needed. This offline rule uses information available when needed. It was inferred from recorded branches after seeing outcomes. The result requires deterministic restoration and replay.

| Eligible cutoff-free histories | Count | Aligned finishes | Further finishes | Cascade steps | Standard steps on same cases |
|---|---:|---:|---:|---:|---:|
| All timeouts | 385 | 78 | 12 | 68,192,482 | 97,528,018 |
| All checkpoints crossed | 123 | 78 | 12 | 9,845,082 | 15,967,418 |
| All crossed on time | 97 | 78 | 12 | 4,054,882 | 7,873,618 |

The final row charges 54,724 aligned steps, 3,978,022 first-decision rollout steps on 19 failures, 16,267 committed steps and 5,869 realigned steps. Seven extra finishes occur within the commitment and five after it. Eight are on Desert 1. Reusing the 19 unedited rollouts would save another 32,300 steps. The ungated version with reuse costs 67,670,582. Accepting alignment first loses speed on 18 successes, a median 2.5 ms and maximum 836 ms.

**Use the matched 48.5% saving on 97 admissions** alongside the screening result. Versus searching all 385, the saving is 95.8% for tail work, 75.6% including the same 26,075,080 setup steps on all rows, and under 0.7% counting the 13,924,635,505 historical steps. Setup on just the 97 costs 5,553,560 for either policy. Separate reference-plus-output replay on the 90 successes would cost 5,185,940 versus 5,185,032 steps plus 90 verifier calls each. These are policy estimates, separate from acquisition work.

## Scope and next check

I joined both original ledgers to the [reconstructions](../../../../../results/research/acg-followup/extension-tail/reconstruct/results.json) and [extensions](../../../../../results/research/acg-followup/extension-tail/extend/results.json). All 976 paired assignments, 28,812 indexed decisions, 591 saved input hashes, 385 reconstructed cutoff hashes and both extensions agree where expected. Historical timeout tapes were unavailable. The 97 admissions match 97 of 98 guarded final-limit histories in decision starts, indices and draws. The remaining Winter 3 case diverged. The [planned sensitivity](../../extension-tail/sensitivity-plan.md) counts agree. As a post-hoc check over every common reporting threshold from 300 through 2,000 ms, even choosing either observed branch separately per timeout gives a minimum increase of 114/244 or 46.7 points, first reached at 858 ms. This calculation relabels fixed paths.

Freeze the cascade before new recoveries and compare with full Standard and alignment on **all source-guided guarded final-limit attempts**, including rejected cases. Preserve the actual unfinished inputs. Report missed successes, changed times and work by layout. This tests transfer to guarded histories. These may rarely fail the checkpoint screen, so a large screening benefit need not recur. Additional solution guides would require preserving source-based limits and checking for empty matching windows through the extended cap.
