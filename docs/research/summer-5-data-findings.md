# Summer 5: data and simulator findings (2026-11-03)

## Leaderboard data

Export: top 50 verified entries, game 0.6.3, track id
`7603aaeffa1989a649dfaa8e1804bed4481b49df233e377687d0669899566e52`. Fetched with
`tools/fetch_leaderboard.py`, decoded with `python -m polybot.leaderboard convert`.
All 50 recordings decoded; every run's last toggle precedes its lap time.

| Measure | Value |
| --- | --- |
| World record | 49.815 s |
| 50th place | 50.508 s (spread 0.693 s) |
| Key toggles per lap | median 302 (min 204, max 380) |
| Throttle (up) duty | median 0.857 |
| Brake (down) duty | median 0.172 |
| Steering (left or right) duty | median 0.452 |
| Steering tap length | typical medians 40–100 ms; shortest 12–20 ms |
| Reset key use | none |
| Left+right held together | none |

### Up and down held together

- 28 of 50 runs hold up+down together for more than 1 s in total (median 1.89 s).
- 24 of 50 hold both for more than 0.5 s inside the 3.9–5.4 s window. The top six
  runs all start this at about 3.96–4.07 s and hold it for about 1.3–1.4 s.
- Top 10 average 3.65 s of up+down; places 11–50 average 1.86 s. The correlation
  between total up+down time and lap time is −0.33. That is suggestive, not causal.

Community guides say up/down pitch the car while airborne. The consistent
early window looks like a jump. **Hypothesis H1:** holding both keys in the air
changes pitch behaviour (cancels or damps pitch torque, or combines grounded
throttle with air control) in a way that improves landing. It is untested until
the headless simulator can replay runs with per-tick state. Note that PolyBot's
current `ControlDemand` rejects throttle and brake together
(`src/polybot/control/actions.py:25`), so the existing RL action space cannot
express this.

### Implications for control resolution

Humans steer with taps as short as 12–20 ms; PolyBot decides every 30 ms
(`frame_skip` 30, with PWM within the step). An optimiser should work on the
1 ms tick grid, or on an event representation (toggle times), not on fixed
30 ms decisions.

## The game's simulator

Read from the public 0.6.3 client (`simulation_worker.bundle.js`,
`lib/polytrack_physics.js`, `polytrack_physics.wasm`; downloaded locally, not
committed):

- Physics is **Bullet** (`btRaycastVehicle`, `btRigidBody`, BVH triangle-mesh
  track collision) compiled with Emscripten to a 396 KB WASM module.
- Its exported API is small: `createCarModel`, `updateCarModel`,
  `deleteCarModel`, `addTrackPartConfiguration`, `initializeCarCollisionShape`,
  `testDeterminism`, `malloc`, `free`.
- `updateCarModel(id, up, right, down, left, reset, outPtr)` advances one 1 ms
  tick and writes a 227-byte state record (the bridge's `decodeState` already
  parses this format).
- The worker replaces JavaScript `Math` transcendental functions with a second,
  Rust-built WASM module, to make physics bit-identical across browsers. A
  headless runner must do the same.
- Initial linear memory is 258 pages (about 16 MB). A single-threaded WASM instance
  keeps all physics state in that memory plus a little JS-side bookkeeping.
  **Hypothesis H2:** copying linear memory (plus the small JS car record) is a
  complete savestate.
- The server verifies submitted recordings by replaying them, so the physics is
  deterministic by design. Every human recording is an exact fidelity test: a
  correct headless runner must finish each at its recorded millisecond.

### Phase 0 confirmation (2026-11-03)

H2 is confirmed. Running the game's own worker code in Node reproduces all 50
recordings to the millisecond, and copying linear memory plus the JS car record
is a complete savestate (byte-identical replay after restore, even after
divergent input). Memory is 29.3 MB, of which about 1% of pages change per 5 s of
driving. A thread runs about 90k ticks/s. Details in `log.md`.

### Phase 1 update (2026-11-03)

H1 is resolved causally: in the air only the down key acts (nose-up rotation),
and up+down is down with throttle pre-held. Full Phase 1 results are in
`phase1-mechanics.md`.

## Consequences for the plan

1. A headless, parallel, savestate-capable simulator looks achievable and is the
   first thing to build (roadmap phase 0). It turns search from "replay a prefix
   in a browser tab" into "copy 16 MB and continue".
2. The best human laps give fifty complete, exact, diverse demonstrations, enough
   to seed an archive and train a proposal model.
3. Air control (up/down pitch) and key overlap are first-class actions in the
   search, not things a reward overlay should approximate.
