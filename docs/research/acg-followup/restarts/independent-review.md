# Independent review of the restart comparison

28 December 2026. I checked the [local plan](protocol.md), both public ledgers and the [reported allocation](report.md). The comparison concerns 244 eight-second borrowed assignments from 122 pairs on five tracks. This condition was chosen after seeing its large cutoff saving. The extra streams were fixed before the restart runs.

## What the retries changed

**The original passes finished the same 23 assignments. The guarded policy with retries finished 29.** This is an increase of 6/244, about 2.46 percentage points. The two policies shared 23 finishes, six occurred only with retries, and 215 occurred under neither. Retaining a success is part of the rule. The increase comes from six different pairs and six different receiving prefixes, five on Summer 7 and one on Summer 5.

| Guarded round | Passes charged | New finishes | Steps including direct checks |
|---|---:|---:|---:|
| Original | 244 | 23 | 683,173,484 |
| First retry | 215 | 6 | 482,371,816 |
| Second retry | 179 | 0 | 249,211,960 |
| Third retry | 178 | 0 | 230,181,761 |
| Total | 816 | 29 | 1,644,939,021 |

All six additional finishes came from cases that had already made a new commitment on the original stream. Three had stopped at a later empty pool and three at the final time limit. The 357 retries in the last two rounds used 479,393,721 steps and added no finishes in this order. The first retry stream in isolation finished just 20 cases, adding six while losing nine relative to the original. Keeping earlier successes matters.

No selected result beat the starting lap or the best of the three prior solutions. The Summer 5 retry improved the receiving solution by 2 ms. The other five new finishes were slower than their receiving solutions. In total, four cases improved the receiving time by 51 ms, compared with three by 49 ms in the original pass. The evidence supports increased completion coverage in this batch. It gives little support for improving the best available lap.

## Audit of acquisition and charging

I reconstructed the 244 trial identities, ordered streams, skipped and attempted proposal draws, handoff comparisons and full-pass reserves from the reduced records. The [baseline](../../../../results/research/acg-followup/restarts/baseline/results.json) reproduced the original scientific fields including decision choices, work, outcomes and successful inputs. The [fresh ledger](../../../../results/research/acg-followup/restarts/fresh/results.json) covers all 732 remaining trials. The phase receipts report no interruptions. The four complete guarded streams finished 23, 20, 19 and 22 times. Repeated streams do not supply independent observations of new cars.

All 84 successful recordings had direct checks with no recorded strict checkpoint violation. The stock verifier under [GJS](../../../../results/research/acg-followup/stock-replay/restarts/results.json) and [offline Chrome](../../../../results/research/acg-followup/browser/restarts/results.json) accepted all 84 at their reported times and rejected all 168 one-tick offsets in each environment. The complete collection cost 2,710,596,388 steps including explicit replays and made 168 game-verifier calls before stock testing. The policy used only the branches admitted by its rule.

I replayed the allocation independently and checked the balance, reserve, admission and debit for all 1,784 visits in the [allocation file](../../../../results/research/acg-followup/restarts/allocations.csv). Each track starts with the sum of one full-pass reserve per assignment. Each attempted pass pays for rebuilding the guide, replay from zero, rollouts and commitments. A success at time F adds T + 3F for direct replays. This last charge is standardised for the historical unguarded comparison. The measured step total excludes internal verifier work, external worker tests, acquisition of the original laps and scheduling overhead.

| Track | Budget | Unguarded steps left | Smallest reserve for an unguarded failure | Guarded steps left |
|---|---:|---:|---:|---:|
| Desert 1 | 469,569,480 | 5,708,179 | 7,344,558 | 23,379,656 |
| Summer 5 | 1,573,253,736 | 14,879,825 | 20,198,286 | 1,014,576,382 |
| Summer 7 | 527,392,224 | 5,186,937 | 10,987,338 | 10,837,872 |
| Winter 3 | 583,432,536 | 6,366,952 | 12,683,316 | 513,147,418 |
| Winter 5 | 60,112,248 | 991,114 | 4,293,732 | 6,879,875 |

The five budgets sum to 3,213,760,224 steps. The original unguarded passes cost 3,180,627,217. No track could reserve a second unguarded pass for any remaining failure, so no fresh unguarded outcome was needed or observed. The guarded allocation used 48.28% fewer charged steps than this comparator and 961,765,537 more than a single guarded round. Its 3,701,496 direct replay steps are included. A common ceiling permits unequal expenditure. Shared funds across tracks, partial passes or continuation from a saved state would define different comparisons. A separate personal budget of one reserve cannot admit another full reserve after spending any steps.

## Sensitivity

* The six common permutations of the fresh streams gave 27–29 finishes. Rotating each layout's visit order and its reverse gave 29–30 when summing the separate layout extrema. Only Summer 7 varied. Removing direct checks from charges and reserves gave 29 again.
* Of 244 assignments, 211 never finished and 12 finished in all four runs. The union of 33 finishes includes four Summer 7 assignments whose successful branches the nominal policy could not afford. All 61 guarded skips for insufficient reserve occurred on that layout. Substantial unspent balances elsewhere could not help.
* Three of the 100 cases blocked by the first forecast gained an action under at least one fresh stream. None finished. Neither did any of the 40 cases blocked during the proposed action. None of the 158 cases the earlier lag screen would decline finished in any stream. The allocator did not apply that screen. These observations cannot certify that another search must fail.

## Post-hoc check of skipping retries after an empty first pool

After seeing the results, I used only [assignments.csv](../../../../results/research/acg-followup/restarts/assignments.csv) to reconstruct the nominal visit order and charges. Each receiver's pass count, retained time and cost matched. I then excluded the 140 first-pool failures from **retries only**, keeping all 244 initial passes and each original layout budget. None of the following choices informed the original schedule.

| Treatment of the saved budget | Retries by round | Total passes | Charged steps | Saved versus nominal | Finishes |
|---|---|---:|---:|---:|---:|
| A. Keep the other nominal admissions | 75, 49, 49 | 417 | 1,501,909,676 | 143,029,345 | 29 |
| B. Recheck affordability at every visit | 75, 50, 49 | 418 | 1,505,047,322 | 139,891,699 | 29 |

A deletes 399 nominal retries, 120 from within-action failures and 279 from forecast failures. These consumed 16,711,080 and 126,318,265 steps respectively. This removes 69.76% of retries but only 8.70% of total charges. A uses the previously computed admission list as an accounting comparison.

B reserves a complete pass before reading the next result and releases its unused steps after each attempt. The extra funds admit one more pass than A, on Summer 7, seed 7, worker 6, Standard receiver, round 2. It costs 3,137,646 steps and ends at an empty pool. B saves 8.50% of the nominal total. Both variants preserve every winning assignment, stream and finish time. The exclusion was chosen with knowledge of these outcomes and needs separate evaluation before use as a general rule.

I compared the independent CSV reconstruction against the [post-hoc ledger](../../../../results/research/acg-followup/restarts/commitment.json). The round totals, balances, gains and identities of all removed and added calls agreed on each layout. For B, the 488 rotations and reversals across the five layouts gave the same range of 29–30 finishes when summing layout extrema. Varying the common stream order gave 27–29 again.

## Reproducing the checks

Run `python3 -B tools/acg_restart_audit.py --require-stock` and `python3 -B tools/acg_restart_report.py`. The [independent checker](../../../../tools/acg_restart_audit.py) uses the standard library and the public records. It checks the specified allocation and its planned sensitivities. The two post-hoc calculations above use the assignment file separately. Run `python3 -B tools/acg_restart_filter.py` to verify the corresponding results directly from the ledgers. Reduced evidence cannot independently reproduce the game physics.

| Public ledger | SHA-256 |
|---|---|
| Baseline | `3cc298fff4e2835d9e54b146468f2eea96fb53f52cf361d2269308f78597f2c2` |
| Fresh | `0c5092e20910748a55019b58a09c9898b98e1ef1160ebe48831a34d4429cd1d6` |
| Stock | `1d5ad2885802648543b5e028c10f9f33d2e61ff5f1dcf1a33b71e1c43f20131e` |
| Chrome | `1734d89113745cc2bedb5ec128904d28ee6c8e0da88efa065061d492546fde9e` |
| Assignment CSV | `2ab1120570346601edd8780b170e03c632c420231ae4b38ca52019ecea6cf79b` |
