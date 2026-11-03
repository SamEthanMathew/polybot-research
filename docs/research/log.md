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
