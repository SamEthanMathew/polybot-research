# Recomputing the December 24 review

Start at the root of the numerical bundle or the repository. The review is in `docs/paper/acg2027/dec24/review.md`. The source survey is in `literature.md` beside it. Use the accompanying `results.pdf` for all ten illustrated pages. Pages 8–10 cover the new interventions. The older paper and the conference submission have not been changed by this review.

## Without the game

Use Python 3.12 with the pinned packages in `docs/paper/acg2027/extension/requirements.txt`. Run with assertions enabled. In the extracted bundle check `sha256sum --check --quiet SHA256SUMS` first.

```sh
python tools/acg_penalty_analysis.py
python tools/acg_horizon_analysis.py
python tools/acg_refined_analysis.py
python tools/acg_dec24.py
python tools/acg_dec24_figures.py
```

The first three scripts check the studies that finished after the public snapshot. The last two recompute this review’s summaries and the figures and compare the files byte for byte. Rendering uses Matplotlib with DejaVu fonts. Different library and font versions can change PDF bytes. The optional `--write` flag replaces derived outputs. Numerical checks do not need any private trajectory. The checksum checks integrity of the supplied files. It cannot independently attest to the simulation results.

The intervention files in `results/research/acg-dec24` contain only derived measures, time outcomes, track and run labels, and hashes. The eleven track files give all gates, scores, class multiplicities and playback times. An absent finish is a failure. A null matched branch means no qualifying row. An unavailable tape means no claimed continuation. The four score rules share computations when their selected keys are identical. The `swap-` files cover 400 historical pools and 200 paired decisions, `check-` holds a second test directly from 122 pairs of recordings, and `distance-` compares trajectories under a common tape. The `start_hashes.json` file allows classification of complete incumbent copies at each pass. Use the original `transfer.json` ledger to advance incumbent hashes only on verified strict updates.

## Offline simulation in the private research workspace

Simulation requires the original local PolyTrack 0.6.3 engine, TAS starts, logs and original recordings. They are excluded. No automated lap should be uploaded. The programs check frozen inputs and hashes. The check scripts write into a separate directory in this example.

```sh
out=$(mktemp -d)
node tools/polysim/acg_copy_audit.mjs "$out"
for i in $(seq 0 10); do node tools/polysim/acg_challenge.mjs "$i" "$out"; done
for i in $(seq 0 4); do
    node tools/polysim/acg_swap.mjs "$i" "$out"
    node tools/polysim/acg_divergence.mjs "$i" "$out"
done
for i in $(seq 0 9); do node tools/polysim/acg_exchange_check.mjs "$i" "$out"; done
for f in "$out"/*.json; do cmp "$f" "results/research/acg-dec24/$(basename "$f")"; done
```

The last test checks against the frozen exchange summaries already in the research tree. All simulation used Node 24.11.1. The new diagnostic runs used 134,587,612 steps on the additional tracks, 36,074,171 for the development choice and exchange analysis, 5,664,000 for the separation snapshots and 26,962,176 for the independent exchange check. These counts exclude validation replays, offline game verification and setup retries. They contribute no updates to the 17 December comparisons.

## Timing, failures and scope

The local plans are `plan.md`, `replan.md` and `swap-plan.md`. After several exchange results were known, `divergence-plan.md` and `retime-plan.md` recorded two additional descriptive checks. None is an external registration. A first launch rejected the wrapper around private transfer records before the improved-lap analysis. A second reader rejected missing hashes on failed development jobs where the export stored null. The readers now unwrap the saved row and normalize absent digests to null. The full affected batches were rerun. No failed launch supplied analytical cases. When four old decision pools had gate hits that equal scores alone could not distinguish, candidates were replayed and their gate counts checked against the original logs.

The original 110 final inputs were cross-checked against the ledger, replayed from the beginning and verified. The optional full re-search of the Summer 2 pair described in the earlier `checks.md` was not run. The full-budget forced-edit arm proposed in the review has not been run. There is no online-play validation. The files here are a local author review, separate from the December 17 public package.
