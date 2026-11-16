// A1: direct sensitivity profile of a lap (chaos-horizon measurement, log 2026-11-09).
//
// Along a base lap, at every grid time t (default every 100 ms), restore a savestate at t and apply
//   - `edits` random edits from the Phase 2 operators (the ones bruteforce and M1 use) inside [t, t + window), and
//   - `flips` one-tick flips (4 keys x flips/4 offsets of 0..flips/4-1 ms after t), the smallest possible input change.
// Each perturbed transcript is rolled forward to the finish twice:
//   open    the unchanged remainder at the same frame numbers (what bruteforce does), and
//   aligned position-aligned replay of the base lap after the perturbation (the continuation M1 uses).
// Per rollout it records: finished, finish delta (ms vs the base lap) and the distance to the base lap's position at the
// same frame, at fixed offsets after the perturbation ends. Analysis lives in tools/score_sensitivity.py.
//
// Randomness is drawn per grid point (seed * 1e6 + grid index), so the output does not depend on --threads.
// Read-only: no search, nothing is accepted, and the base lap is never changed.
//
// Usage: node tools/polysim/sensitivity.mjs --seed 1 --threads 16 --out runs/research/summer-5/a1/wr.json
//        [--base-json <result.json>] [--base 1] [--grid-ms 100] [--edits 64] [--flips 16] [--window-ms 1000]

import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { parseArgs } from "node:util";
import { Worker, isMainThread, parentPort, workerData } from "node:worker_threads";
import { loadBaseLap } from "./base_lap.mjs";
import { EDIT_PARAMS, editWindow, rng } from "./edits.mjs";
import { loadMessage, loadSim } from "./polysim.mjs";
import { provenance } from "./provenance.mjs";
import { alignedReplay, referenceTrace, stateCheckpoint, statePosition } from "./repair.mjs";
import { trackerPolicy } from "./tracker.mjs";
import { CONTROLS, DOWN, LEFT, RIGHT, UP, fromRecording } from "./transcript.mjs";

export const SENSITIVITY_PARAMS = { gridMs: 100, edits: 64, flips: 16, windowMs: 1000, offsetsMs: [250, 500, 1000, 2000, 3000],
  finishSlackMs: 2000, checkpointSlackMs: 2000, endMarginMs: 50, modes: ["open", "aligned"] };
export const FLIP_KEYS = [LEFT, RIGHT, DOWN, UP];

/** Grid times t with room for a full window before the end margin. */
export function gridTimes(frames, gridMs, windowMs, endMarginMs) {
  const out = [];
  for (let t = 0; t + windowMs + endMarginMs <= frames; t += gridMs) out.push(t);
  return out;
}

/** The k-th one-tick flip at grid time t: key FLIP_KEYS[k % 4] at frame t + floor(k / 4). Mutates keys; returns [frame, bit]. */
export function applyFlip(keys, t, k) {
  const bit = FLIP_KEYS[k % FLIP_KEYS.length];
  const frame = t + Math.floor(k / FLIP_KEYS.length);
  keys[frame] ^= bit;
  return [frame, bit];
}

/** First and one-past-last frame where two transcripts differ, or null when identical. */
export function changedRange(a, b, from, to) {
  let lo = -1, hi = -1;
  for (let f = from; f < to; f++) if (a[f] !== b[f]) { if (lo < 0) lo = f; hi = f + 1; }
  return lo < 0 ? null : [lo, hi];
}

/** Euclidean distance between position p and row `frame - 1` of a trace (null past the trace). */
export function distanceToTrace(pos, frames, frame, p) {
  const j = frame - 1;
  if (j < 0 || j >= frames) return null;
  const dx = pos[3 * j] - p[0], dy = pos[3 * j + 1] - p[1], dz = pos[3 * j + 2] - p[2];
  return Math.sqrt(dx * dx + dy * dy + dz * dz);
}

/** Roll `car` forward with `policy` to the finish (or a limit); record distances to the base trace at `marks` frames. */
function rollout(sim, car, policy, ref, limit, cpLimits, marks) {
  const p = new Float64Array(3);
  const dist = marks.map(() => null);
  let next = car.state ? stateCheckpoint(car.state) : 0;
  let m = 0;
  let ticks = 0;
  while (!car.hasFinished && car.frames < limit) {
    const state = sim.step(car, CONTROLS[policy(car.frames, car.state)]);
    ticks += 1;
    while (m < marks.length && car.frames >= marks[m]) {
      if (car.frames === marks[m]) dist[m] = distanceToTrace(ref.pos, ref.frames, car.frames, statePosition(state, p));
      m += 1;
    }
    const cp = stateCheckpoint(state);
    if (cp > next) next = cp;
    if (next < cpLimits.length && car.frames > cpLimits[next]) break;
  }
  return { finished: car.hasFinished, frames: car.frames, ticks, dist };
}

if (!isMainThread) {
  const { versionDir, trackName, keys: baseKeys, frames, seed, grid, params } = workerData;
  const sim = await loadSim(versionDir);
  sim.init(loadMessage(join(versionDir, "init.json")));
  const track = loadMessage(join(versionDir, "tracks", `${trackName}.json`));
  const base = Uint8Array.from(baseKeys);
  const ref = referenceTrace(sim, track, base, frames);
  const limit = frames + params.finishSlackMs;
  const cpLimits = ref.crossings.map((c) => c + params.checkpointSlackMs);
  const car = sim.createCar(track);
  const keys = new Uint8Array(base.length);
  let ticks = ref.frames;
  for (const { index, t } of grid) {
    while (car.frames < t) sim.step(car, CONTROLS[base[car.frames]]);
    const save = sim.snapshot(car);
    const random = rng(seed * 1e6 + index);
    const rows = [];
    const total = params.edits + params.flips;
    for (let k = 0; k < total; k++) {
      keys.set(base);
      let kind, ops;
      if (k < params.edits) {
        kind = "edit";
        ops = editWindow(random, keys, t, Math.min(t + params.windowMs, frames - params.endMarginMs), EDIT_PARAMS);
      } else {
        kind = "flip";
        ops = [applyFlip(keys, t, k - params.edits).join(":")];
      }
      const changed = changedRange(base, keys, t, Math.min(t + params.windowMs, keys.length));
      const end = changed ? changed[1] : t + 1; // the perturbation ends here; offsets are measured from it
      const marks = params.offsetsMs.map((d) => end + d);
      for (const mode of params.modes) {
        sim.restore(save, car);
        const follow = mode === "aligned" ? alignedReplay(ref) : mode === "tracker" ? trackerPolicy(ref, params.tracker) : null;
        const policy = mode === "open" ? (f) => keys[f] ?? 0 : (f, s) => (f < end ? keys[f] : follow(f, s));
        const r = rollout(sim, car, policy, ref, limit, cpLimits, marks);
        ticks += r.ticks;
        rows.push([kind, mode, changed ? 1 : 0, end, r.finished ? 1 : 0, r.finished ? r.frames - frames : null,
          ...r.dist.map((d) => (d === null ? null : Math.round(d * 1e4) / 1e4)), ops.join(" ")]);
      }
    }
    sim.restore(save, car);
    parentPort.postMessage({ type: "point", index, t, rows, ticks });
    ticks = 0;
  }
  parentPort.postMessage({ type: "done", ticks });
} else if (process.argv[1] && new URL(import.meta.url).pathname === process.argv[1]) {
  const { values } = parseArgs({ options: {
    export: { type: "string", default: "runs/leaderboard/summer-5-top50.json" }, track: { type: "string", default: "summer-5" },
    base: { type: "string", default: "1" }, "base-json": { type: "string", default: "" }, seed: { type: "string", default: "1" },
    "grid-ms": { type: "string", default: String(SENSITIVITY_PARAMS.gridMs) },
    edits: { type: "string", default: String(SENSITIVITY_PARAMS.edits) }, flips: { type: "string", default: String(SENSITIVITY_PARAMS.flips) },
    "window-ms": { type: "string", default: String(SENSITIVITY_PARAMS.windowMs) },
    modes: { type: "string", default: "open,aligned" },
    tracker: { type: "string", default: "" },
    from: { type: "string", default: "0" }, to: { type: "string", default: "" },
    threads: { type: "string", default: "16" }, version: { type: "string", default: "0.6.3" },
    cache: { type: "string", default: ".cache/polytrack" }, out: { type: "string" },
  } });
  const params = { ...SENSITIVITY_PARAMS, gridMs: Number(values["grid-ms"]), edits: Number(values.edits), flips: Number(values.flips),
    windowMs: Number(values["window-ms"]), modes: values.modes.split(",") };
  if (values.tracker) params.tracker = JSON.parse(values.tracker);
  if (!params.modes.length || params.modes.some((m) => !["open", "aligned", "tracker"].includes(m))) throw new Error("--modes: open, aligned and/or tracker");
  if (params.flips % FLIP_KEYS.length !== 0) throw new Error("--flips must be a multiple of 4");
  const versionDir = join(values.cache, values.version);
  const prov = provenance({ versionDir, trackName: values.track, gameVersion: values.version, seed: Number(values.seed), config: values });
  const entry = loadBaseLap({ exportPath: values.export, position: Number(values.base), baseJson: values["base-json"] || null });
  const sim = await loadSim(versionDir);
  sim.init(loadMessage(join(versionDir, "init.json")));
  const track = loadMessage(join(versionDir, "tracks", `${values.track}.json`));
  const keys = fromRecording(sim, entry.recording, entry.frames);
  const ref = referenceTrace(sim, track, keys, entry.frames);
  const to = values.to ? Number(values.to) : entry.frames;
  const all = gridTimes(entry.frames, params.gridMs, params.windowMs, params.endMarginMs)
    .map((t, index) => ({ index, t })).filter(({ t }) => t >= Number(values.from) && t < to);
  const threads = Math.min(Number(values.threads), all.length);
  // Contiguous chunks: each worker steps its base car forward once through its chunk.
  const chunks = Array.from({ length: threads }, (_, i) => all.slice(Math.floor(i * all.length / threads), Math.floor((i + 1) * all.length / threads)));
  const started = performance.now();
  const points = [];
  let ticks = 0;
  await Promise.all(chunks.map((grid) => new Promise((resolve, reject) => {
    const worker = new Worker(new URL(import.meta.url), { workerData: { versionDir, trackName: values.track, keys: Array.from(keys),
      frames: entry.frames, seed: Number(values.seed), grid, params } });
    worker.on("message", (m) => {
      ticks += m.ticks;
      if (m.type === "point") {
        points.push({ index: m.index, t: m.t, rows: m.rows });
        if (points.length % 50 === 0) console.log(`${points.length}/${all.length} points, ${(ticks / 1e9).toFixed(2)}e9 ticks, ` +
          `${((performance.now() - started) / 1000).toFixed(0)} s`);
      }
      if (m.type === "done") worker.terminate().then(resolve);
    });
    worker.on("error", reject);
  })));
  points.sort((a, b) => a.index - b.index);
  const report = { schema: "polybot.sensitivity.v1", track: values.track, base_frames: entry.frames,
    base_source: entry.source ?? `export position ${entry.position}`, seed: Number(values.seed), params,
    columns: ["kind", "mode", "changed", "end", "finished", "delta_ms", ...params.offsetsMs.map((d) => `dist_${d}ms`), "ops"],
    crossings: ref.crossings, ticks, wall_s: (performance.now() - started) / 1000, points, provenance: prov };
  mkdirSync(dirname(values.out), { recursive: true });
  writeFileSync(values.out, JSON.stringify(report));
  console.log(`done: ${points.length} points, ${(ticks / 1e9).toFixed(2)}e9 ticks, ${report.wall_s.toFixed(0)} s -> ${values.out}`);
}
