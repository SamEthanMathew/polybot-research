// Phase 2 baseline: TMInterface-style bruteforce on input transcripts.
//
// Each worker thread repeatedly picks a modification window on the current best
// transcript, takes a savestate at the window start, and evaluates candidates:
// 1 + Poisson(1) random edits to key toggles inside the window (shift an edge,
// flip a short segment, remove a press), then the rest of the transcript is
// replayed unchanged to the finish. A candidate is accepted only if it finishes
// strictly faster. Every acceptance is re-verified by the main thread (full
// replay from frame 0 and the game's own Verify) before it becomes the shared best.
//
// Usage: node tools/polysim/bruteforce.mjs --export runs/leaderboard/summer-5-top50.json \
//          --track summer-5 --seed 1 --budget 3e8 --threads 16 --windows uniform \
//          --out runs/research/summer-5/phase2/bf-uniform-seed1.json
// Optional: --base-json <result.json> starts from that run's verified lap; --edit-params small uses SMALL_EDIT_PARAMS.

import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { parseArgs } from "node:util";
import { Worker, isMainThread, parentPort, workerData } from "node:worker_threads";
import { loadBaseLap } from "./base_lap.mjs";
import { editOverrides } from "./edits.mjs";
import { loadMessage, loadSim } from "./polysim.mjs";
import { provenance } from "./provenance.mjs";
import { DOWN, LEFT, RIGHT, UP, fromRecording, runToFinish, tracePositions, verifyTranscript } from "./transcript.mjs";

const MAX_FRAMES = 60000;
const PARAMS = {
  window_ms: [100, 1500], // window length range
  candidates_per_window: 300,
  shift_ms: 20, // max edge shift
  flip_ms: [5, 100], // flipped segment length range
  op_probs: { shift: 0.5, flip: 0.35, remove: 0.15 },
  key_probs: [[LEFT, 0.3], [RIGHT, 0.3], [DOWN, 0.3], [UP, 0.1]],
  extra_edits_poisson_mean: 1,
  checkpoint_slack_ms: 200, // abort if a checkpoint is reached this much later than the best
};

if (!isMainThread) Object.assign(PARAMS, editOverrides(workerData.editParams));

function rng(seed) {
  // mulberry32
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function pick(random, weighted) {
  let r = random() * weighted.reduce((s, [, p]) => s + p, 0);
  for (const [value, p] of weighted) if ((r -= p) <= 0) return value;
  return weighted.at(-1)[0];
}

function poisson(random, mean) {
  let k = 0;
  let p = Math.exp(-mean);
  let s = p;
  const u = random();
  while (u > s) { k += 1; p *= mean / k; s += p; }
  return k;
}

/** Apply one random edit to keys within [w0, w1). Returns a short description. */
function edit(random, keys, w0, w1) {
  const bit = pick(random, PARAMS.key_probs);
  const op = pick(random, Object.entries(PARAMS.op_probs));
  const has = (f) => (keys[f] & bit) !== 0;
  const set = (from, to, on) => {
    for (let f = Math.max(w0, from); f < Math.min(w1, to); f++) keys[f] = on ? keys[f] | bit : keys[f] & ~bit;
  };
  if (op === "shift") {
    const edges = [];
    for (let f = Math.max(1, w0); f < w1; f++) if (has(f) !== has(f - 1)) edges.push(f);
    if (edges.length) {
      const f = edges[Math.floor(random() * edges.length)];
      const delta = (1 + Math.floor(random() * PARAMS.shift_ms)) * (random() < 0.5 ? -1 : 1);
      if (delta > 0) set(f, f + delta, has(f - 1));
      else set(f + delta, f, has(f));
      return `shift:${bit}@${f}${delta > 0 ? "+" : ""}${delta}`;
    }
  }
  if (op === "remove") {
    const presses = [];
    for (let f = w0; f < w1; f++) if (has(f) && (f === w0 || !has(f - 1))) presses.push(f);
    if (presses.length) {
      const f = presses[Math.floor(random() * presses.length)];
      let e = f;
      while (e < w1 && has(e)) e++;
      set(f, e, false);
      return `remove:${bit}@${f}+${e - f}`;
    }
  }
  const [lo, hi] = PARAMS.flip_ms;
  const length = lo + Math.floor(random() * (hi - lo + 1));
  const f = w0 + Math.floor(random() * Math.max(1, w1 - w0 - 1));
  for (let g = f; g < Math.min(w1, f + length); g++) keys[g] ^= bit;
  return `flip:${bit}@${f}+${length}`;
}

if (!isMainThread) {
  const { versionDir, trackName, seed, windows, shared, pruneLagMs, logLag } = workerData;
  const random = rng(seed);
  const sim = await loadSim(versionDir);
  sim.init(loadMessage(join(versionDir, "init.json")));
  const track = loadMessage(join(versionDir, "tracks", `${trackName}.json`));
  const bestKeys = new Uint8Array(shared.keys);
  const meta = new Int32Array(shared.meta); // [version, bestFrames, stop]
  const ticks = new BigInt64Array(shared.ticks);
  let version = -1;
  let base = null;
  let crossings = null;
  let lagRef = null;
  let bestFrames = 0;
  const stats = { candidates: 0, finished: 0, improved: 0, aborted: 0 };
  const car = sim.createCar(track);
  while (Atomics.load(meta, 2) === 0) {
    if (Atomics.load(meta, 0) !== version) {
      version = Atomics.load(meta, 0);
      bestFrames = Atomics.load(meta, 1);
      base = bestKeys.slice();
      sim.deleteCar(car);
      Object.assign(car, sim.createCar(track));
      const run = runToFinish(sim, car, base, bestFrames + 1);
      Atomics.add(ticks, 0, BigInt(run.ticks));
      crossings = run.checkpoints;
      // Positions of the current best for continuous lag monitoring (optional; off by default).
      lagRef = pruneLagMs > 0 || logLag ? tracePositions(sim, track, base, bestFrames) : null;
      if (lagRef) Atomics.add(ticks, 0, BigInt(bestFrames));
    }
    // Choose a window.
    const length = PARAMS.window_ms[0] + Math.floor(random() * (PARAMS.window_ms[1] - PARAMS.window_ms[0]));
    const latest = bestFrames - 50 - length;
    const u = windows === "late" ? 1 - Math.sqrt(random()) : random(); // late: density rising toward the end
    const w0 = Math.max(0, Math.floor((windows === "late" ? 1 - u : u) * latest));
    const w1 = w0 + length;
    // Savestate at the window start.
    sim.deleteCar(car);
    Object.assign(car, sim.createCar(track));
    const pre = runToFinish(sim, car, base, w0);
    Atomics.add(ticks, 0, BigInt(pre.ticks));
    const startCheckpoint = crossings.filter((c) => c !== undefined && c < w0).length;
    const save = sim.snapshot(car);
    const limits = crossings.map((c) => c + PARAMS.checkpoint_slack_ms);
    const keys = new Uint8Array(base.length);
    for (let i = 0; i < PARAMS.candidates_per_window && Atomics.load(meta, 0) === version; i++) {
      keys.set(base);
      const ops = [];
      for (let e = 0; e < 1 + poisson(random, PARAMS.extra_edits_poisson_mean); e++) ops.push(edit(random, keys, w0, w1));
      sim.restore(save, car);
      const monitor = lagRef ? { ref: lagRef, everyMs: 250, pruneMs: pruneLagMs, searchMs: 1000 } : null;
      const result = runToFinish(sim, car, keys, bestFrames - 1, limits, startCheckpoint, monitor);
      Atomics.add(ticks, 0, BigInt(result.ticks));
      stats.candidates += 1;
      if (result.finished) {
        stats.finished += 1;
        stats.improved += 1;
        parentPort.postMessage({ type: "improvement", frames: result.frames, keys: keys.slice(0, result.frames + 10), w0, w1, ops,
          max_lag_ms: Number.isFinite(result.maxLag) ? result.maxLag : null, stats: { ...stats } });
        break;
      } else if (car.frames < bestFrames - 1) stats.aborted += 1;
      if (Atomics.load(meta, 2) !== 0) break;
    }
    if (stats.candidates % 2000 < PARAMS.candidates_per_window) parentPort.postMessage({ type: "stats", stats: { ...stats } });
  }
  parentPort.postMessage({ type: "done", stats });
} else {
  const { values } = parseArgs({ options: {
    export: { type: "string" }, track: { type: "string", default: "summer-5" }, base: { type: "string", default: "1" },
    "base-json": { type: "string" }, "edit-params": { type: "string", default: "phase2" },
    seed: { type: "string", default: "1" }, budget: { type: "string", default: "3e8" },
    threads: { type: "string", default: "16" }, windows: { type: "string", default: "uniform" },
    "prune-lag-ms": { type: "string", default: "0" }, "log-lag": { type: "boolean", default: false },
    version: { type: "string", default: "0.6.3" }, cache: { type: "string", default: ".cache/polytrack" },
    out: { type: "string" },
  } });
  Object.assign(PARAMS, editOverrides(values["edit-params"]));
  const versionDir = join(values.cache, values.version);
  const prov = provenance({ versionDir, trackName: values.track, gameVersion: values.version, seed: Number(values.seed), config: values });
  const entry = loadBaseLap({ exportPath: values.export, position: Number(values.base), baseJson: values["base-json"] });
  const sim = await loadSim(versionDir);
  sim.init(loadMessage(join(versionDir, "init.json")));
  const track = loadMessage(join(versionDir, "tracks", `${values.track}.json`));
  const shared = { keys: new SharedArrayBuffer(MAX_FRAMES), meta: new SharedArrayBuffer(12), ticks: new SharedArrayBuffer(8) };
  const bestKeys = new Uint8Array(shared.keys);
  const meta = new Int32Array(shared.meta);
  const ticks = new BigInt64Array(shared.ticks);
  bestKeys.set(fromRecording(sim, entry.recording, entry.frames, MAX_FRAMES - entry.frames));
  Atomics.store(meta, 1, entry.frames);
  const budget = Number(values.budget);
  const started = performance.now();
  const trajectory = [{ ticks: 0, wall_s: 0, frames: entry.frames }];
  const workerStats = {};
  const threads = Number(values.threads);
  const workers = Array.from({ length: threads }, (_, i) => new Worker(new URL(import.meta.url), {
    workerData: { versionDir, trackName: values.track, seed: Number(values.seed) * 1000 + i, windows: values.windows, shared,
      editParams: values["edit-params"], pruneLagMs: Number(values["prune-lag-ms"]), logLag: values["log-lag"] },
  }));
  const done = workers.map((worker, i) => new Promise((resolve) => {
    worker.on("message", (message) => {
      workerStats[i] = message.stats;
      if (message.type === "improvement" && message.frames < Atomics.load(meta, 1)) {
        const keys = new Uint8Array(MAX_FRAMES);
        keys.set(bestKeys);
        keys.set(message.keys);
        // Keep the tail input constant past the finish.
        const check = verifyTranscript(sim, track, keys, message.frames);
        if (check.ok) {
          bestKeys.set(keys);
          Atomics.store(meta, 1, message.frames);
          Atomics.add(meta, 0, 1);
          const point = { ticks: Number(Atomics.load(ticks, 0)), wall_s: (performance.now() - started) / 1000,
            frames: message.frames, worker: i, window: [message.w0, message.w1], ops: message.ops,
            max_lag_ms: message.max_lag_ms ?? null };
          trajectory.push(point);
          console.log(`${point.wall_s.toFixed(0)}s ${(point.ticks / 1e6).toFixed(0)}M ticks: ${message.frames} ms ` +
            `(window ${message.w0}–${message.w1}, ${message.ops.join(" ")})`);
        } else {
          console.log(`REJECTED unverifiable improvement ${message.frames} (replay ${check.replay_frames}, verify ${check.game_verify})`);
        }
      }
      if (message.type === "done") resolve();
    });
  }));
  const timer = setInterval(() => {
    if (Number(Atomics.load(ticks, 0)) >= budget) Atomics.store(meta, 2, 1);
  }, 200);
  await Promise.all(done);
  clearInterval(timer);
  await Promise.all(workers.map((w) => w.terminate()));
  const finalFrames = Atomics.load(meta, 1);
  const final = verifyTranscript(sim, track, bestKeys, finalFrames);
  const totals = Object.values(workerStats).reduce((acc, s) => {
    for (const [k, v] of Object.entries(s)) acc[k] = (acc[k] ?? 0) + v;
    return acc;
  }, {});
  const report = {
    schema: "polybot.bruteforce-run.v1", arm: `bf-${values.windows}${values["edit-params"] === "phase2" ? "" : `-${values["edit-params"]}`}`, seed: Number(values.seed), threads,
    budget_ticks: budget, ticks: Number(Atomics.load(ticks, 0)), wall_s: (performance.now() - started) / 1000,
    base_position: entry.position, base_json: entry.source ?? null, base_frames: entry.frames, final_frames: finalFrames,
    improvement_ms: entry.frames - finalFrames, params: { ...PARAMS, prune_lag_ms: Number(values["prune-lag-ms"]), log_lag: values["log-lag"] }, candidate_stats: totals, trajectory,
    final_verification: { replay_frames: final.replay_frames, game_verify: final.game_verify, ok: final.ok },
    final_recording: final.recording, provenance: prov,
  };
  mkdirSync(dirname(values.out), { recursive: true });
  writeFileSync(values.out, JSON.stringify(report, null, 2));
  console.log(`done: ${entry.frames} → ${finalFrames} ms (Δ ${entry.frames - finalFrames}), ` +
    `${(report.ticks / 1e6).toFixed(0)}M ticks, ${report.wall_s.toFixed(0)} s, verified ${final.ok}; ` +
    `candidates ${totals.candidates}, finished ${totals.finished}, aborted ${totals.aborted}`);
}
