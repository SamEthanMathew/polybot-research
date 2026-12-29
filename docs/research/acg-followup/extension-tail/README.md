# Fixed-trajectory extension

This follow-up asks how many old no-intermediate-cutoff timeouts can finish if every applied input through the old final limit stays fixed. The original measurement is unchanged. See the [report](acg_tail_report.md), [study protocol](protocol.md), [validation protocol](validation-protocol.md), [arithmetic sensitivity plan](sensitivity-plan.md), [figure plan](figure-plan.md) and [separate full-search audit](acg_tail_limits_protocol.md).

## Recompute the numerical evidence

Run from the repository or numerical archive root using Python 3.10 or newer with assertions enabled. The combined check uses only the standard library.

```sh
python3 tools/acg_tail_receipt.py
python3 tools/acg_tail_limits.py verify
```

The first checker aligns the historical schedules, labels and digests, checks the two study phases and five full reruns, matches stock-worker verdicts to distinct late finishes, recomputes all counts and sensitivity ranges, regenerates the CSV files in memory, and checks figure digests. It checks the internally recorded timing and hashes of the redacted acquisition receipt against the numerical archive. The second checker independently selects all 98 prior final-limit cases and checks their separate full-search ledger against the original decisions, reconstruction endpoints and reported control-byte comparisons. Local timestamps are descriptive. They provide no external attestation.

The checker also tests consistency across repeated trajectory digests, separation between distinct old pair streams and the first-commitment implication. Aligned replay is a candidate in the first Standard decision. If it finishes within that decision's 1,000 ms commitment, Standard must finish by the same time because it prioritizes the earliest simulated finish and applies the chosen controls through that point. Later lookahead finishes can be displaced by the next decision. This asymmetry limits the interpretation of branch comparisons.

For separate summaries, run

```sh
python3 tools/acg_tail_verify.py
python3 tools/acg_tail_validation.py verify
python3 tools/acg_tail_sensitivity.py verify
```

The optional command `python3 tools/acg_tail_display.py` checks figure bytes by rerendering with Matplotlib. The producing version is in `display.json`. Different fonts or rendering libraries can change PDF or PNG bytes even if the tables match.

## Files and units

The two fixed inputs are `results/research/acg-exchange/deadline.json` and `release.json` in that directory. The latter supplies the original stage under intermediate checkpoint cutoffs. The other files below are under [results/research/acg-followup/extension-tail](../../../../results/research/acg-followup/extension-tail/).

| File | Contents |
|---|---|
| `reconstruct/results.json` | One reconstructed commitment path per old attempt, in historical order. The chosen path is represented by a digest tied to decisions in `deadline.json`. |
| `extend/results.json` | The two post-limit trajectories per old timeout. Includes cutoff, first unedited search continuation, decisions, costs and independent replay summaries. |
| `summary.json` | Full study counts, grouped results and costs. |
| `validation-intent.json`, `validation/results.json` | Prior selection and reduced evidence from the five fresh full sweeps plus stock game checks by track. |
| `sensitivity-intent.json`, `sensitivity.json` | Fixed arithmetic and descriptive ranges for assigning a separate observed policy to each timeout. |
| `cells.csv` | Overall, track, receiver and prior-stage counts. Within each row, both / aligned only / Standard only / neither refer to the two extension policies on old timeouts. |
| `paired-recovery.csv` | Joint finish counts for own and borrowed on all 244 matched receiving cases, for each duration, extension policy and reporting threshold. |
| `acg_tail_checkpoints.csv` | Post-hoc partition of old timeouts by observed checkpoint progress at T + 300 ms. Tracks cases gaining a checkpoint and reaching all crossings by each branch's endpoint. |
| `finish-events.csv` | Every distinct observed finish offset and each reporting threshold, including ties and zero additions. |
| `late-finishes.pdf`, `late-finishes.png`, `display.json` | Vector and raster figure, producing software, hashes and validation totals. |
| `receipt.json` | Per-phase local start and completion times, runtime versions, named input counts, driver digests, manifest and output hashes. |
| `acg_tail_limits_intent.json`, `acg_tail_limits/results.json`, `acg_tail_limits_receipt.json` | Separate post-hoc selection, full-search rows and summary of the 98-case verification. |

The ordinary job key is `[track, seed, worker, receiver, playback_ms, assignment]`. Assignment `exchange` means borrowed controls. Receiver `once` or `standard` identifies which trajectory receives playback. Each unfinished trajectory receives **both** extension policies `aligned` and `standard`, regardless of the receiver label. A frame corresponds to one simulated millisecond. One charged step is one instrumented simulator call. Worker CPU and elapsed times are in microseconds and milliseconds, respectively. Summed job times can overlap. Game verification requests have opaque internal costs.

Each fresh replay records observed checkpoints, their reference times and any crossing strictly later than the reference plus 2,000 ms. Missing crossings on unfinished trajectories have no observed time. A null game-verification outcome denotes an unfinished trajectory with no verifier request. Inputs, exposed states, decision paths and snapshots appear as SHA-256 digests. The public evidence cannot reconstruct the private tapes, check the complete private manifest or run the game.

In the post-hoc checkpoint table, `prior_stage` partitions only the 221 old 8 s borrowed timeouts by their outcome with intermediate cutoffs. `all_prior_stage` partitions all 385 old timeouts. The `all_timely` count requires every checkpoint by T + 300 ms and each crossing by its own reference time plus 2,000 ms. `same_winners_under_prior_cutoffs` means the entire ordered sequence of decision starts, chosen indices and cumulative draw counts matches the corresponding old run with cutoffs. Simulator work can differ. The remaining columns count cases, including those gaining any additional checkpoint in a branch.

## Original offline workspace

Full acquisition requires the original restricted offline worker and tracks, TAS inputs, private donor and no-cutoff ledgers, historical manifests, supporting project files, Node v24.11.1, GJS 1.80.2 and the original Python environment. The shared runner binds absolute paths, runtime and file hashes plus the checked-out revision. The revision labels the base tree. Individual hashes identify the study scripts and other uncommitted acquisition inputs.

The original workspace can check the private records without requesting new scientific runs.

```sh
python3 tools/acg_tail_runs.py inspect
python3 tools/acg_tail_runs.py audit
python3 tools/acg_tail_limits.py audit
```

The synthetic controller tests use `~/.local/node/bin/node --test tools/acg_tail_test.mjs` in the full source tree. They exercise the reconstruction shortcut, rejected draw-count changes, and long and short post-limit decisions. They require no private recording.

The following is a record of the acquisition order. Use an isolated study directory with the complete original dependencies for a fresh acquisition. Preserve the original seals and output files. First inspect the schedule and create the local seal with `python3 tools/acg_tail_runs.py seal`. The command `python3 tools/acg_tail_runs.py run --workers 2` executes reconstruction and begins extensions only after full verification. During reconstruction the supplementary checks were fixed with `python3 tools/acg_tail_validation.py freeze` and `python3 tools/acg_tail_sensitivity.py freeze`. Their local timestamps and counts of already reconstructed cases are in the two intent records. Both predate the extensions.

After both acquisition phases the remaining original commands are

```sh
python3 tools/acg_tail_validation.py collect
python3 tools/acg_tail_sensitivity.py publish
python3 tools/acg_tail_limits.py freeze
python3 tools/acg_tail_display.py --write
python3 tools/acg_tail_receipt.py publish
python3 tools/acg_tail_limits.py collect
```

The 98-case schedule was specified after seeing the extension outcomes while the earlier five-case validation was running. Its new search jobs began only after the earlier validation and receipt were complete. Full private reruns depend on the same underlying game physics. The game bundle, tracks, raw control sequences, recordings and absolute-path manifests stay private. No automated result goes to a leaderboard.
