// Phase 3 arm A1: screened, repair-enabled search on input transcripts.
//
// Workers repeatedly pick an anchor on the current best lap, take a savestate there, and
// evaluate edits (Phase 2 operators, true 1 + Poisson(1) count) in windows after the anchor:
//   1. screen: lag behind the current best at the car's position, 300 ms after the edit window
//      (position-aligned replay continuation), must be <= SCREEN_LAG_MS (fixed from pilot data);
//   2. open-loop: replay the rest of the best transcript; accept if it finishes faster;
//   3. escalating rolling repair (R3b scoring, tracking the current best): 32 -> 128 -> 512
//      candidates per segment, escalating only while the repaired finish stays within the
//      declared margins of the current best.
// Every faster finish is re-verified by the main thread (full replay + game Verify) before it
// becomes the shared best. Budget counts every simulated tick, including repair.
//
// Usage: node tools/polysim/search_a1.mjs --seed 1 --budget 3e9 --threads 16 \
//          --out runs/research/summer-5/phase3/a1-seed1.json

import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { parseArgs } from "node:util";
import { Worker, isMainThread, parentPort, workerData } from "node:worker_threads";
import { editWindow, rng } from "./edits.mjs";
import { loadMessage, loadSim } from "./polysim.mjs";
import { alignIndex, alignedReplay, drive, referenceTrace, rollingRepair, statePosition } from "./repair.mjs";
import { CONTROLS, fromRecording, verifyTranscript } from "./transcript.mjs";

const MAX_FRAMES = 60000;
export const A1_PARAMS = {
  candidates_per_anchor: 100,
  window_ms: [100, 1500],
  screen_settle_ms: 300,
  screen_lag_ms: 2, // fixed from pilot data before the study (log 2026-11-04)
  repair_levels: [32, 128, 512],
  escalate_if_delta_below_ms: [150, 60], // 32->128 if finish delta < 150 ms; 128->512 if < 60 ms
  repair: { segment: 1000, horizon: 3000, metrePenaltyMs: 100, speedPenaltyMs: 20, headingPenaltyMs: 5 },
};

if (!isMainThread) {
  const { versionDir, trackName, seed, shared } = workerData;
  const random = rng(seed);
  const sim = await loadSim(versionDir);
  sim.init(loadMessage(join(versionDir, "init.json")));
  const track = loadMessage(join(versionDir, "tracks", `${trackName}.json`));
  const bestKeys = new Uint8Array(shared.keys);
  const meta = new Int32Array(shared.meta); // [version, bestFrames, stop]
  const ticks = new BigInt64Array(shared.ticks);
  const add = (n) => Atomics.add(ticks, 0, BigInt(n));
  const stats = { anchors: 0, candidates: 0, screened_in: 0, open_loop_accepts: 0, repairs: [0, 0, 0], repair_accepts: [0, 0, 0] };
  let version = -1;
  let ref = null;
  const p = new Float64Array(3);
  const car = sim.createCar(track);
  const stopping = () => Atomics.load(meta, 2) !== 0;
  outer: while (!stopping()) {
    if (Atomics.load(meta, 0) !== version) {
      version = Atomics.load(meta, 0);
      const frames = Atomics.load(meta, 1);
      ref = referenceTrace(sim, track, bestKeys.slice(), frames);
      add(frames);
    }
    const bestFrames = ref.frames;
    const cpLimits = ref.crossings.map((c) => c + 2000);
    const anchor = Math.floor(random() * (bestFrames - 2000));
    sim.deleteCar(car);
    Object.assign(car, sim.createCar(track));
    for (let f = 0; f < anchor; f++) sim.step(car, CONTROLS[ref.keys[f]]);
    add(anchor);
    const atAnchor = sim.snapshot(car);
    stats.anchors += 1;
    for (let i = 0; i < A1_PARAMS.candidates_per_anchor; i++) {
      if (stopping() || Atomics.load(meta, 0) !== version) continue outer;
      stats.candidates += 1;
      const [lo, hi] = A1_PARAMS.window_ms;
      const w0 = anchor + Math.floor(random() * 500);
      const w1 = Math.min(w0 + lo + Math.floor(random() * (hi - lo)), bestFrames - 50);
      const keys = ref.keys.slice();
      const ops = editWindow(random, keys, w0, w1);
      sim.restore(atAnchor, car);
      for (let f = anchor; f < w1; f++) sim.step(car, CONTROLS[keys[f]]);
      add(w1 - anchor);
      const atW1 = sim.snapshot(car);
      // 1. screen
      const screenKeys = keys.slice();
      const settle = drive(sim, car, alignedReplay(ref), screenKeys, w1 + A1_PARAMS.screen_settle_ms, cpLimits);
      add(settle.ticks);
      if (car.hasFinished) {
        if (car.frames < bestFrames) {
          parentPort.postMessage({ type: "improvement", frames: car.frames, keys: screenKeys.slice(0, car.frames + 10), w0, w1, ops, source: "screen", stats });
          continue outer;
        }
        continue;
      }
      if (car.frames < w1 + A1_PARAMS.screen_settle_ms || !car.state) continue;
      statePosition(car.state, p);
      const lag = car.frames - 1 - alignIndex(ref, p, car.frames - 1, 4000).j;
      if (lag > A1_PARAMS.screen_lag_ms) continue;
      stats.screened_in += 1;
      // 2. open-loop remainder
      sim.restore(atW1, car);
      const olKeys = keys.slice();
      const ol = drive(sim, car, (f) => keys[Math.min(f, keys.length - 1)], olKeys, bestFrames, cpLimits);
      add(ol.ticks);
      if (ol.finished && ol.frames < bestFrames) {
        stats.open_loop_accepts += 1;
        parentPort.postMessage({ type: "improvement", frames: ol.frames, keys: olKeys.slice(0, ol.frames + 10), w0, w1, ops, source: "open_loop", stats });
        continue outer;
      }
      // 3. escalating repair, tracking the current best
      for (let level = 0; level < A1_PARAMS.repair_levels.length; level++) {
        if (stopping() || Atomics.load(meta, 0) !== version) continue outer;
        sim.restore(atW1, car);
        const rKeys = keys.slice();
        stats.repairs[level] += 1;
        const r = rollingRepair(sim, car, ref, random, { ...A1_PARAMS.repair, candidates: A1_PARAMS.repair_levels[level],
          limit: bestFrames + 300, cpLimits, applied: rKeys, shouldStop: stopping, onTicks: add });
        if (r.finished && r.frames < bestFrames) {
          stats.repair_accepts[level] += 1;
          parentPort.postMessage({ type: "improvement", frames: r.frames, keys: rKeys.slice(0, r.frames + 10), w0, w1, ops,
            source: `repair_${A1_PARAMS.repair_levels[level]}`, stats });
          continue outer;
        }
        const delta = r.finished ? r.frames - bestFrames : Infinity;
        if (level >= A1_PARAMS.escalate_if_delta_below_ms.length || delta >= A1_PARAMS.escalate_if_delta_below_ms[level]) break;
      }
    }
    parentPort.postMessage({ type: "stats", stats });
  }
  parentPort.postMessage({ type: "done", stats });
} else {
  const { values } = parseArgs({ options: {
    export: { type: "string", default: "runs/leaderboard/summer-5-top50.json" }, track: { type: "string", default: "summer-5" },
    base: { type: "string", default: "1" }, seed: { type: "string", default: "1" }, budget: { type: "string", default: "3e9" },
    threads: { type: "string", default: "16" }, version: { type: "string", default: "0.6.3" },
    cache: { type: "string", default: ".cache/polytrack" }, out: { type: "string" },
  } });
  const versionDir = join(values.cache, values.version);
  const entry = JSON.parse(readFileSync(values.export, "utf8")).entries.find((e) => e.position === Number(values.base));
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
    workerData: { versionDir, trackName: values.track, seed: Number(values.seed) * 1000 + i, shared } }));
  const done = workers.map((worker, i) => new Promise((resolve) => {
    worker.on("message", (m) => {
      workerStats[i] = m.stats;
      if (m.type === "improvement" && m.frames < Atomics.load(meta, 1)) {
        const keys = new Uint8Array(MAX_FRAMES);
        keys.set(bestKeys);
        keys.set(m.keys);
        keys.fill(m.keys[m.keys.length - 1] ?? 0, m.keys.length);
        const check = verifyTranscript(sim, track, keys, m.frames);
        if (check.ok) {
          bestKeys.set(keys);
          Atomics.store(meta, 1, m.frames);
          Atomics.add(meta, 0, 1);
          const point = { ticks: Number(Atomics.load(ticks, 0)), wall_s: (performance.now() - started) / 1000,
            frames: m.frames, worker: i, window: [m.w0, m.w1], ops: m.ops, source: m.source };
          trajectory.push(point);
          console.log(`${point.wall_s.toFixed(0)}s ${(point.ticks / 1e6).toFixed(0)}M: ${m.frames} via ${m.source} (edit at ${(m.w0 / 1000).toFixed(2)} s)`);
        } else console.log(`REJECTED ${m.frames} (replay ${check.replay_frames}, verify ${check.game_verify})`);
      }
      if (m.type === "done") resolve();
    });
  }));
  const timer = setInterval(() => { if (Number(Atomics.load(ticks, 0)) >= budget) Atomics.store(meta, 2, 1); }, 500);
  await Promise.all(done);
  clearInterval(timer);
  await Promise.all(workers.map((w) => w.terminate()));
  const finalFrames = Atomics.load(meta, 1);
  const final = verifyTranscript(sim, track, bestKeys, finalFrames);
  const totals = {};
  for (const s of Object.values(workerStats)) {
    for (const [k, v] of Object.entries(s)) {
      totals[k] = Array.isArray(v) ? (totals[k] ?? v.map(() => 0)).map((x, j) => x + v[j]) : (totals[k] ?? 0) + v;
    }
  }
  const report = { schema: "polybot.search-a1.v1", arm: "a1-screened-repair", seed: Number(values.seed), threads, budget_ticks: budget,
    ticks: Number(Atomics.load(ticks, 0)), wall_s: (performance.now() - started) / 1000, base_frames: entry.frames,
    final_frames: finalFrames, improvement_ms: entry.frames - finalFrames, params: A1_PARAMS, stats: totals, trajectory,
    final_verification: { replay_frames: final.replay_frames, game_verify: final.game_verify, ok: final.ok },
    final_recording: final.recording };
  mkdirSync(dirname(values.out), { recursive: true });
  writeFileSync(values.out, JSON.stringify(report, null, 2));
  console.log(`done: ${entry.frames} → ${finalFrames} (Δ ${entry.frames - finalFrames}), ${(report.ticks / 1e9).toFixed(2)}e9 ticks, ` +
    `${report.wall_s.toFixed(0)} s, verified ${final.ok}; stats ${JSON.stringify(totals)}`);
}
