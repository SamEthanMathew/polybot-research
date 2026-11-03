# polysim: headless PolyTrack physics

Runs the game's own simulation worker (Bullet physics compiled to WASM) in
Node.js, with per-tick stepping and byte-exact savestates. Built in research
Phase 0; results are in `docs/research/log.md`.

The game files belong to the developer and are downloaded into the gitignored
`.cache/`. Never commit or redistribute them.

## Setup

```text
node tools/polysim/fetch_game.mjs                      # worker, physics loader, WASM + hashes
python tools/polysim/capture_tracks.py --tracks 5     # Init + Summer 1–5 terrain (needs Playwright)
python tools/fetch_leaderboard.py                      # Summer 5 top-50 export (docs/leaderboard-data.md)
```

Requires Node.js 20+ (tested with v24.11.1).

## Use

```js
import { loadSim, loadMessage } from "./tools/polysim/polysim.mjs";
const dir = ".cache/polytrack/0.6.3";
const sim = await loadSim(dir);
sim.init(loadMessage(`${dir}/init.json`));
const track = loadMessage(`${dir}/tracks/summer-5.json`);
const car = sim.createCar(track);
sim.step(car, { up: true, right: false, down: false, left: false, reset: false }); // one 1 ms tick
const save = sim.snapshot(car);   // ~15 ms full copy
sim.restore(save, car);           // ~1.4 ms
sim.verify(track, recordingString, frames); // the game's own verification
```

One `Sim` instance is single-threaded; use one instance per worker thread for
parallel search.

## Phase 0 gate

```text
node tools/polysim/phase0.mjs --export runs/leaderboard/summer-5-top50.json --track summer-5
node --test tests/test_polysim.mjs     # skips when the cache is absent
```

## How it works

`polysim.mjs` loads `simulation_worker.bundle.js` into a `vm` context with
minimal worker globals, serves the WASM from the cache, and inserts one
statement before the worker drains its message queue, exposing the module,
car creation, the per-tick update and the recording classes. The anchor is
checked to occur exactly once; a new game version needs it re-checked.
