# Independent check of retry allocation on nine further layouts

Both rules solved the same 18 of 108 receivers in the nominal order. They
selected the same successful stream and recorded time in every joint success.
The initial pass alone solved 16. Filtering saved **42,206,625 steps (9.63%)**
against Default. The two additional finishes came from one layout, Winter 2.

## Reconstruction

I ran `python3 -B tools/acg_panel_retry_audit.py --panel new`. This standard-library
checker reads the closed [intact recovery](../../../../results/research/acg-followup/layouts/recovery/results.json)
and [fresh attempts](../../../../results/research/acg-followup/layouts/retries/results.json)
and imports neither allocation nor acquisition code. I also reconciled all 108
[case rows](../../../../results/research/acg-followup/layouts/retry-cases.csv),
all 538 nominal [admission records](../../../../results/research/acg-followup/layouts/retry-admissions.csv)
and the [order summary](../../../../results/research/acg-followup/layouts/retry-summary.json) with the calculations.
The [criteria](retry-criteria.md) followed inspection of the original five-track
study. This is a second application of that rule with new tracks and streams
on previously studied material.

Select the Source guide on borrowed eight-second assignments. Join the 108
initial rows to three fresh attempts each by track, replicate and receiver.
Including playback exits gives 432 measured attempts. I used each scheduled
handoff s, final limit L = T + 300 and total reference construction R to
rebuild the full reserve by four overlapping layers of lookahead.

    B = R + L + 129 × sum(max(0, L − s − j) for j in {0, 1000, 2000, 3000}) + T + 3L

The maximum playback and commitment lengths together sum to L. The last two
terms T + 3L allow for direct verification. After admission actual steps
replace the reserve. Failures pay recorded search work and finishes add T + 3F.
The 108 reserves sum to 703,939,644 but each layout keeps its own balance.
The lookup occurs only after a full reserve fits. A skipped visit cannot
prevent a later affordable one. Replicates are visited in order, Standard
before Once. Both rules stop upon success and exclude the 11 fixed exits
after round zero. Only Filtered removes assignments with no first-pass
commitment. A later empty pool does not trigger that filter.

## Where the difference comes from

| Rule | Initial steps | Tried by round after the initial pass | Total attempts | Direct replay steps | Total charge |
|---|---:|---|---:|---:|---:|
| Default | 219,292,519 | 81, 73, 66 | 328 | 1,831,898 | 438,138,787 |
| Filtered | 219,292,519 | 29, 23, 21 | 181 | 1,831,898 | 395,932,162 |

Direct replay steps are included in each total. Filtering omitted 148 previously
admitted calls, then funded one additional call on Winter 4 replicate 0,
Standard receiving. It spent 3,660,871 steps on stream 3 and stopped at a
later empty pool. Across all three fresh streams, only 3 of the 52 initially
empty assignments made a commitment. All three were on Desert 2 and none
finished. These are observed failures under a particular planner and streams.

Both new successes were Once receivers on stream 1. Winter 2 replicate 6
had previously reached the final limit and now finished at 26,793 ms.
Replicate 7 had emptied a later pool and now finished at 26,830 ms.
Both also finished with a generated guide on the initial stream. Counting
the retry and [guide](choice-independent-review.md) successes as separate
recovered receivers would double count them. Of 45 ms of positive gains
over four receivers' stored solutions, 42 ms came from the initial pass
and 3 ms from a retry. No admitted finish beat the starting lap.

Both rules solved 18 cases in orders 123 and 132 and 17 in the other four.
The rules agreed on every retained receiver, successful stream and time
within each order. Savings ranged from 9.43% to 9.66%. The schedule's
first-success rule can decline a faster later finish. Spending the entire
pooled balance elsewhere would change the experiment.

## Limits and record identity

The full branch collection cost 855,366,181 search steps plus 5,986,415 direct
replay steps. Its 58 successful attempts represent 18 distinct receiving
assignments. Charging every branch would exceed even the sum of the nine
budgets. The accounting excludes prior generation, opaque verifier work,
additional runtimes and wall time. The public calculation checks evidence
of verification and recorded work. It cannot establish physics from hashes,
infer an optimal allocation or justify a claim about other proposal streams.

| Ledger | SHA-256 |
|---|---|
| Recovery | `03d95a3cb0bdbbae178616dc76bbbdd57146d973f4a026c29c28195b6ad6d3cd` |
| Fresh attempts | `13a48259bff0a941feb04605c7f0a49055a3b396f8d01681dd2d013cae202f1c` |
