# Research log

Append-only. Newest entries at the bottom. Format is defined in `CLAUDE.md` §5.

## 2026-11-03: Leaderboard data acquired for Summer 5
Phase: pre-0 | Gate: none
Question: Can exact human demonstrations be obtained for a target track?
Method: `tools/fetch_leaderboard.py` (headless Chromium on the game page), then
`python -m polybot.leaderboard convert runs/leaderboard/summer-5-top50.json`.
Result: top 50 verified Summer 5 entries with recordings, all decoded. WR
49.815 s, 50th 50.508 s. Median 302 key toggles per lap; steering taps 12–100 ms;
top-six runs hold up+down for about 1.3–1.4 s from about 4 s (hypothesis H1: air pitch
control). Details in `summer-5-data-findings.md`.
Decision: continue.
Paper impact: enables exact demonstrations; supports the mechanics study (H1).

## 2026-11-03: Game physics identified
Phase: pre-0 | Gate: none
Question: Can the simulator run headless with savestates?
Method: inspected the public 0.6.3 `simulation_worker.bundle.js`,
`lib/polytrack_physics.js` and `polytrack_physics.wasm` (not committed).
Result: Bullet (`btRaycastVehicle`) compiled with Emscripten; API `createCarModel`,
`updateCarModel` (1 ms tick, 227-byte state), `testDeterminism`; about 16 MB linear
memory; `Math` replaced by a Rust WASM module for determinism. Headless
execution and memory-copy savestates look plausible but are untested.
Decision: Phase 0 is the next step.
Paper impact: none yet.

## 2026-11-03: Research direction set
Phase: planning | Gate: none
Question: Which research question to pursue?
Method: literature review, ARGO / ARGO-M proposals, adversarial critique.
Result: ARGO and ARGO-M deferred; the paper question is search efficiency of
QD archives and demonstration-trained proposers versus bruteforce, plus
stepping-stone attribution (`critique.md` §6). Working rules in `CLAUDE.md`.
Decision: continue with Phase 0.
Paper impact: defines the paper.

## 2026-11-03: Phase 0 gate: headless simulator, determinism, savestates, throughput
Phase: 0 | Gate: ≥ 48/50 human recordings exact; byte-exact snapshot/restore; throughput recorded
Question: Can the game's physics run outside the browser, deterministically, with savestates, fast enough for search?
Method: branch `phase0-headless-sim` (base e263e4a). Game 0.6.3 files fetched with
`node tools/polysim/fetch_game.mjs` (SHA-256: worker `f9b0d88d…`, physics loader `42815d83…`, WASM `d4ef0267…`;
full hashes in the report). Track init and per-track terrain captured from the real game in headless
Chromium with `tools/polysim/capture_tracks.py`. `tools/polysim/polysim.mjs` runs the game's own worker
bundle in a Node `vm` context with a one-line patch that exposes its internals; savestate = copy of the
WASM linear memory plus the JS car record. Tests: `node tools/polysim/phase0.mjs --export
runs/leaderboard/summer-5-top50.json --track summer-5`. Host: Ryzen 7 7700X (8 cores / 16 threads),
Node v24.11.1. Report: `runs/research/phase0/phase0-summer-5-2026-11-03T22-20-29-177Z.json`.
Result:
- T1 fidelity: **50/50** Summer 5 recordings finish at exactly their leaderboard frame (WR 49,815),
  by direct stepping and by the game's own `Verify` path (which also rejects a wrong frame count).
  The game's built-in `testDeterminism` returns true.
- T2 determinism: per-tick state streams of the WR lap are byte-identical (same hash) across 4
  independent instances (main thread plus 3 worker threads).
- T3 savestates at 4.5 s (during the early airborne window), 20 s, 35 s and 45 s: replay after restore is
  byte-identical for 5,000 ticks; after 3,000 ticks of divergent input (hard left plus brake) and a restore,
  the lap still finishes at exactly 49,815. Linear memory is 29.3 MB (7,152 pages of 4 KB); only 66–84
  pages change over 5,000 ticks (about 1%). Full snapshot copy 14–20 ms; restore 1.4 ms on average (100 repeats).
- T4 throughput: 89–90k ticks/s on one thread (about 1.8 laps/s); 178k (2 threads), 346k (4), 650k (8),
  752k (16 threads, 15.1 laps/s). Scaling is near-linear to 8 physical cores; SMT adds about 16%.
- Engine load 77 ms per instance.
Decision: **continue to Phase 1.** Gate passed on every criterion. Critique decision point 1 (stop if
headless replay or savestates fail) does not trigger. Noted limitations: fidelity is tested on one
track (Summer 5) and 50 runs, on one machine and Node version. In-browser parity of *new* transcripts is
still checked at Phase 6. Snapshots copy all 29 MB; dirty-page deltas (~1% of pages) should make them
about 100x smaller and faster, which matters once the archive holds many states.
Paper impact: supports "the headless simulator reproduces human runs exactly". Measured throughput
replaces the design assumption (50k ticks/s per core assumed; 90k measured).
