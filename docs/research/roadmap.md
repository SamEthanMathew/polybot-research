# Research roadmap

Each phase has a gate. Do not start a phase until the previous gate passes; record
results (including failures) in this directory.

## Phase 0: headless simulator spike (blocking) (PASSED 2026-11-03)

Result: 50/50 exact, byte-exact savestates (restore 1.4 ms), 90k ticks/s per thread, 752k on 16 threads. See `log.md`. Tools: `tools/polysim/`.

Goal: prove the game's physics runs outside the browser, deterministically,
with savestates.

1. Install Node.js. Download the 0.6.3 `simulation_worker.bundle.js`,
   `lib/polytrack_physics.js` and `polytrack_physics.wasm` into a gitignored
   cache with recorded SHA-256 hashes.
2. Instantiate the physics module in Node with the Math-replacement WASM;
   reproduce the worker's track load and `createCarModel` path for Summer 5.
3. Replay the world-record recording; compare finish tick with 49,815.
4. Snapshot or restore test: run to tick t, snapshot, run to t+5,000, restore,
   rerun; states must be byte-identical. Measure snapshot size, dirty-page
   delta size, and time.
5. Measure ticks/s per core and with N parallel processes.

**Gate:** ≥ 48 of 50 human recordings finish at their exact recorded tick;
snapshot or restore is byte-exact. Throughput is recorded.
**If it fails:** fall back to a bridge-based farm (several browser tabs via
`polybotPort`, savestates by replaying prefixes). That would cut search capacity by
orders of magnitude; reduce scope to section-level bruteforce.

## Phase 1: data and mechanics baseline (PASSED 2026-11-03)

Result: see `phase1-mechanics.md`. Down is the only air control; section 7 and 4 hold the largest WR deficits; 37 line-choice regions; run #4 alternative route.

1. Replay all 50 runs headless; store per-tick decoded state (position,
   quaternion, velocities, contacts, checkpoint) as `runs/research/summer-5/`.
2. Build the reference centreline, arc length, lateral offset; compute split
   times, sum-of-best and the time-loss map.
3. Test H1 (up+down in the air) directly: from human savestates, compare
   pitch and angular velocity under up, down, both and none. Do the same
   for roll (left/right in the air) and landing attitude versus retained speed.
4. Optionally extend the export to the top 200–500 runs for proposer training
   (same paced exporter).

**Gate:** documented mechanics notes with measured effects; time-loss map
showing where human runs differ most.

## Phase 2: bruteforce baseline (PASSED 2026-11-04)

Result: best verified 49.772 s (−43 ms vs WR); median 34–36 ms per seed at 3×10⁸ ticks; improvements only in the last ~10 s (chaos horizon). See `phase2-bruteforce.md`.

TMInterface-style local search around the world record using the event
operators (shift, insert or delete, overlap) with short modification windows and
delayed evaluation, plus sum-of-best splicing between human runs.

**Gate:** a verified headless transcript faster than 49.815 s, or a measured
"no improvement after X CPU-hours" result. Either outcome sets the baseline that
TRACE must beat (improvement per CPU-hour).

## Phase 3: archive and critic

**Phase 3 pilots (before the full study; see log 2026-11-04):** V1 repairability (R0 open-loop, R1
position-aligned replay, R2 local repair; PASS = some method finishes ≥ 30% of non-null section 1–7 edits at
median ≤ WR + 10 ms), V2 headroom (repaired splices of known early gains), V3 Summer 1 generality. The full
study below runs only if V1 and V2 pass. Its arms form an ablation ladder: +repair → archive+repair →
+imitation proposer → +critic.

**Pilot status (2026-11-04):** V1/V1b/V1c failed their cost bar, V1d showed repair cost is compute-limited (353.5 → 3.5 ms;
six pre-horizon WR improvements), V2 passed (49.789 s from a human section-7 import). The V1d replication is running.
The full study design is in `phase3-study.md`: budget 3×10⁹ ticks per seed, arms A0–A3.


Time-indexed archive seeded from human runs; heuristic `T̂`, then a learned
quantile-ensemble time-to-go critic; uncertainty-guided cell selection.

**Experiments:** archive vs single-incumbent bruteforce at equal compute;
selection-term ablations (uncertainty, count, time-loss spread, frontier);
descriptor choices.

**Gate:** TRACE without proposer beats phase-2 improvement per CPU-hour.

## Phase 4: chunk proposer and expert iteration

Behaviour-cloned event-token proposer, then advantage-weighted retraining on
archive elites with human data always mixed in.

**Experiments:** proposer vs random operators at equal compute; window length
and chunk size (Q-chunking analogue); factorised vs autoregressive event heads.

**Gate:** the proposer increases the archive improvement rate by a measured
factor.

## Phase 5: mechanic discovery

Novelty archive and anomaly detectors; macro operators from verified mechanics.

**Gate:** at least one documented mechanic not present in human runs that
changes `T̂`, or a documented negative result covering the probe list.

## Phase 5b: ARGO (SFT + RL) for publication

Requires phases 0–3. Pretrain the event-token proposer (PostBC) on human laps,
then train with gate-synchronised group advantages and archive-as-teacher
anchoring ([argo-sft-rl.md](argo-sft-rl.md)). Run the baseline and ablation
matrix on Summer 5, then extend to all 17 official tracks.

**Gate:** ARGO beats a correctly implemented SFT-then-RL baseline and
TRACE-search-only at equal compute on Summer 5.

## Phase 5c: mechanics-space search (ARGO-M)

Requires phases 1 and 3. Compute derived mechanic dimensions for all rollouts;
build SPSA sensitivity and chaos maps; run CMA-ME emitters with hand-picked,
learned and value-aware descriptors; build the mechanics graph; then train
the descriptor-conditioned policy ([mechanics-space-search.md](mechanics-space-search.md)).

**Gate:** target-space search beats input-space search at equal compute, or
the mechanics atlas yields at least one stepping stone used in the best lap.

## Phase 6: verification and closed-loop driver

1. Bridge op to play a transcript in the real game; confirm the best transcript
   finishes at the same millisecond in the browser.
2. Optional: train the closed-loop PolyBot policy (chunk actions, overlap
   allowed, symmetric demonstration replay, backward curriculum from archive
   savestates) and evaluate with five deterministic in-game laps.
3. Generalisation test: run TRACE on a second track (Summer 1, where PolyBot
   has history: 24.263 s champion) to check the method is not Summer 5-specific.

## Metrics tracked throughout

- Best verified lap time and gap to the world record.
- Archive improvements per CPU-hour; cells filled; critic calibration error
  (predicted vs actual time-to-go on held-out laps).
- Fidelity: count of human recordings reproduced exactly (must stay 50/50).
- Mechanics catalogue entries with reproducers.

## Risks

| Risk | Effect | Mitigation |
| --- | --- | --- |
| Headless physics diverges from browser (Math replacement, float modes, memory layout) | Search results invalid | Fidelity oracle on 50 human runs; final in-browser verification |
| Savestate incomplete (state outside linear memory) | Silent divergence after restore | Byte-exact restore test; periodic full replays from t=0 |
| Throughput lower than assumed | Search too slow | Dirty-page deltas, short windows, more processes; drop to section-level work |
| Game update changes physics or track ids | Data and results stale | Pin 0.6.3 files by hash; re-export after updates |
| Critic exploited (search finds states the critic overrates) | Archive filled with false elites | Exact finish times override estimates; ensemble disagreement penalises; periodic complete-lap rollouts |
| Local optima around human lines | Gains stall | Splicing, novelty archive, frontier bias, mechanic macros |
| Terms of use | Project risk | Local research only; no submission; no redistribution of game files; paced, read-only API access from the game page |

## Open questions

1. Is linear memory plus the JS car record really the entire physics state?
2. What exactly does up+down do in the air (H1)? Does left+right do anything?
3. Does the reset key ever help (respawn semantics)? It may be useless, but needs measuring.
4. How sensitive are lap times to a 1 ms toggle shift on average? This sets
   operator step sizes and the butterfly-effect window.
5. Best descriptor for cells: is (d, v, airborne, pitch) enough, or do
   angular velocity and suspension state matter for landings?
6. How much does top-500 data add over top-50 for the proposer?
7. Can the critic transfer between tracks (track-relative features), enabling
   a general driver later?
