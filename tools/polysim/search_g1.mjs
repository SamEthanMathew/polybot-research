// S1 / G1: gated beam search (horizon-gated search programme, log 2026-11-16).
//
// Like M1 (search_m1.mjs) it sweeps the lap in 1 s segments, rolls every candidate forward with position-aligned replay
// of the current best lap for a 3 s lookahead and scores the end state with M1's time score (lag behind the best lap at
// the car's position plus line, speed and heading penalties). Two changes:
//   beam       keep the best `beam` states at every segment boundary instead of committing one. The `candidates`
//              edited rollouts per segment are split equally over the beam members (plus one unedited continuation
//              per member), so a segment costs the same as M1's. beam = 1 with random edits is M1's sweep.
//   proposals  "pulse" (pulse.mjs: duty-cycle and phase changes of steering, brake and throttle) or "random" (M1's Phase 2
//              edit operators); mechanism-round controls "colored", "keymix", "solid" (mechanism.mjs).
//   value      "none" (M1's end score), "safeset" (S2, safeset.mjs) or "tube" (mechanism round: safe-set score against the
//              current reference lap only).
// A pass whose best finishing member beats the shared best lap is re-verified by the main thread (full replay from t=0
// and game Verify) and becomes the new best, exactly as in M1.
//
// Usage: node tools/polysim/search_g1.mjs --export runs/tas/winter-3.json --track winter-3 --base 2 --seed 2 \
//          --beam 8 --proposals pulse --candidates 128 --budget 2.07e9 --threads 16 --out <file>

import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { parseArgs } from "node:util";
import { Worker, isMainThread, parentPort, workerData } from "node:worker_threads";
import { rng } from "./edits.mjs";
import { COLORED_PARAMS, KEYMIX_PARAMS, PROPOSALS, SOLID_PARAMS, proposalFor } from "./mechanism.mjs";
import { loadMessage, loadSim } from "./polysim.mjs";
import { provenance } from "./provenance.mjs";
import { PULSE_PARAMS } from "./pulse.mjs";
import { SAFESET_PARAMS, SafeSet, safeSetScore } from "./safeset.mjs";
import { alignIndex, alignedReplay, drive, referenceTrace, stateHeading, statePosition, stateSpeed } from "./repair.mjs";
import { CONTROLS, fromRecording, verifyTranscript } from "./transcript.mjs";

const MAX_FRAMES = 60000;
// M1's sweep parameters (search_m1.mjs M1_PARAMS; copied because importing search_m1.mjs runs its main program;
// tests/test_search_g1.mjs checks they match).
export const G1_PARAMS = { segment: 1000, horizon: 3000, metrePenaltyMs: 100, speedPenaltyMs: 20, headingPenaltyMs: 5,
  beam: 8, proposals: "pulse" };

/** M1's "time" score of the end state (search_m1 / repair.rollingRepair with objective "time"). */
export function endScore(car, ref, end, opts, p) {
  if (car.hasFinished) return car.frames - ref.frames - 1e6;
  if (!car.state || car.frames < end) return Infinity;
  statePosition(car.state, p);
  const { j, dist } = alignIndex(ref, p, car.frames - 1, 4000);
  let score = car.frames - 1 - j + opts.metrePenaltyMs * dist;
  score += opts.speedPenaltyMs * Math.max(0, ref.speed[j] - stateSpeed(car.state));
  score += opts.headingPenaltyMs * Math.abs(((stateHeading(car.state) - ref.heading[j] + 540) % 360) - 180);
  return score;
}

/** Keep the `beam` best entries of `pool` (ascending score), skipping identical (parent, segment keys) pairs. */
export function selectBeam(pool, beam) {
  const sorted = pool.filter((x) => Number.isFinite(x.score)).sort((a, b) => a.score - b.score);
  const out = [];
  const seen = new Set();
  for (const x of sorted) {
    const key = `${x.parent}:${x.keys.join(",")}`;
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(x);
    if (out.length === beam) break;
  }
  return out;
}

/** Per-member edited-candidate counts: `candidates` split as equally as possible over `members`. */
export function splitCandidates(candidates, members) {
  return Array.from({ length: members }, (_, i) => Math.floor(candidates / members) + (i < candidates % members ? 1 : 0));
}

/** One beam sweep from frame 0. Returns the best finishing lap of the sweep, or null. `score(car, end, p)` scores a
 * rollout's end state; the default is M1's endScore against `ref` (S2 passes the safe-set score). */
export function beamSweep(sim, track, ref, random, { beam, candidates, segment, horizon, opts, propose, limit, cpLimits, onTicks, shouldStop,
  score = (car, end, p) => endScore(car, ref, end, opts, p) }) {
  const p = new Float64Array(3);
  let ticks = 0;
  let reported = 0;
  const car = sim.createCar(track);
  let members = [{ save: sim.snapshot(car), applied: ref.keys.slice(), frame: 0 }];
  let best = null;
  const scratch = new Uint8Array(ref.keys.length);
  while (members.length && !(shouldStop && shouldStop())) {
    if (onTicks) { onTicks(ticks - reported); reported = ticks; }
    const s0 = members[0].frame;
    const s1 = Math.min(s0 + segment, limit);
    const end = Math.min(s1 + horizon, limit);
    const counts = splitCandidates(candidates, members.length);
    const pool = [];
    members.forEach((m, mi) => {
      // Unedited continuation: aligned replay over the segment and lookahead; its segment keys are the edit base.
      sim.restore(m.save, car);
      scratch.set(m.applied);
      let r = drive(sim, car, alignedReplay(ref), scratch, end, cpLimits);
      ticks += r.ticks;
      const base = scratch.slice(s0, s1);
      pool.push({ parent: mi, keys: base, score: score(car, end, p) });
      m.applied.set(base, s0);
      for (let c = 0; c < counts[mi]; c++) {
        sim.restore(m.save, car);
        scratch.set(m.applied);
        propose(random, scratch, s0, s1);
        const segKeys = scratch.slice(s0, s1);
        const r1 = alignedReplay(ref);
        r = drive(sim, car, (frame, state) => (frame < s1 ? segKeys[frame - s0] : r1(frame, state)), scratch, end, cpLimits);
        ticks += r.ticks;
        pool.push({ parent: mi, keys: segKeys, score: score(car, end, p) });
      }
    });
    const chosen = selectBeam(pool, beam);
    const next = [];
    for (const x of chosen) {
      const m = members[x.parent];
      sim.restore(m.save, car);
      const applied = m.applied.slice();
      applied.set(x.keys, s0);
      for (let f = s0; f < s1 && !car.hasFinished; f++) { sim.step(car, CONTROLS[applied[f]]); ticks += 1; }
      if (car.hasFinished) {
        if (!best || car.frames < best.frames) best = { frames: car.frames, keys: applied.slice(0, car.frames + 10) };
      } else if (car.frames < limit) next.push({ save: sim.snapshot(car), applied, frame: car.frames });
    }
    members = next;
  }
  sim.deleteCar(car);
  if (onTicks) onTicks(ticks - reported);
  return best;
}

if (!isMainThread) {
  const { versionDir, trackName, seed, shared, beam, candidates, proposals, value } = workerData;
  const random = rng(seed);
  const sim = await loadSim(versionDir);
  sim.init(loadMessage(join(versionDir, "init.json")));
  const track = loadMessage(join(versionDir, "tracks", `${trackName}.json`));
  const bestKeys = new Uint8Array(shared.keys);
  const meta = new Int32Array(shared.meta); // [version, bestFrames, stop]
  const ticks = new BigInt64Array(shared.ticks);
  const add = (n) => Atomics.add(ticks, 0, BigInt(n));
  const stopping = () => Atomics.load(meta, 2) !== 0;
  const propose = proposalFor(proposals);
  const stats = { passes: 0, finished: 0, faster: 0 };
  if (value !== "none") Object.assign(stats, { safeset_laps: 0, safeset_rows: 0, safeset_lookups: 0, safeset_misses: 0 });
  // S2 "safeset": the worker's safe set holds the base lap, every shared best lap and every lap this worker finished.
  // Mechanism round "tube": the same score, but the set holds only the current reference lap (rebuilt when it changes),
  // so it removes M1's line/heading penalties within the tube without any multi-lap value.
  let safe = value === "none" ? null : new SafeSet(SAFESET_PARAMS);
  const addLap = (trace) => {
    if (safe.addLap(trace, `${trace.frames}:${Buffer.from(trace.keys.subarray(0, trace.frames)).toString("base64")}`)) {
      stats.safeset_laps += 1;
      stats.safeset_rows = safe.size;
    }
  };
  let version = -1;
  let ref = null;
  while (!stopping()) {
    if (Atomics.load(meta, 0) !== version) {
      version = Atomics.load(meta, 0);
      ref = referenceTrace(sim, track, bestKeys.slice(), Atomics.load(meta, 1));
      add(ref.frames);
      if (value === "tube") safe = new SafeSet(SAFESET_PARAMS);
      if (safe) addLap(ref);
    }
    stats.passes += 1;
    const sweepRef = ref;
    const score = safe ? (car, end, p) => (stats.safeset_lookups += 1, safeSetScore(car, sweepRef, end, G1_PARAMS, p, safe, (c) => {
      stats.safeset_misses += 1;
      return endScore(c, sweepRef, end, G1_PARAMS, p);
    })) : undefined;
    const r = beamSweep(sim, track, ref, random, { beam, candidates, segment: G1_PARAMS.segment, horizon: G1_PARAMS.horizon,
      opts: G1_PARAMS, propose, limit: ref.frames + 300, cpLimits: ref.crossings.map((c) => c + 2000), onTicks: add,
      shouldStop: stopping, ...(score ? { score } : {}) });
    if (r) {
      stats.finished += 1;
      if (value === "safeset" && !stopping()) {
        // The finished lap's trace (charged to the budget) joins this worker's safe set.
        try {
          const trace = referenceTrace(sim, track, Uint8Array.from(r.keys), r.frames);
          add(r.frames);
          addLap(trace);
        } catch { /* a lap that does not replay to its frame count is not added */ }
      }
      if (r.frames < Atomics.load(meta, 1)) {
        stats.faster += 1;
        parentPort.postMessage({ type: "improvement", frames: r.frames, keys: r.keys, ref_frames: ref.frames, stats });
      }
    }
    parentPort.postMessage({ type: "pass", finished: !!r, frames: r ? r.frames : null, ref_frames: ref.frames, stats });
  }
  parentPort.postMessage({ type: "done", stats });
} else if (process.argv[1] && new URL(import.meta.url).pathname === process.argv[1]) {
  const { values } = parseArgs({ options: {
    export: { type: "string", default: "runs/leaderboard/summer-5-top50.json" }, track: { type: "string", default: "summer-5" },
    base: { type: "string", default: "1" }, seed: { type: "string", default: "1" }, budget: { type: "string", default: "3e9" },
    candidates: { type: "string", default: "128" }, beam: { type: "string", default: String(G1_PARAMS.beam) },
    proposals: { type: "string", default: G1_PARAMS.proposals }, value: { type: "string", default: "none" },
    threads: { type: "string", default: "16" }, version: { type: "string", default: "0.6.3" },
    cache: { type: "string", default: ".cache/polytrack" }, out: { type: "string" },
  } });
  if (!PROPOSALS.includes(values.proposals)) throw new Error(`--proposals must be one of ${PROPOSALS.join(", ")}`);
  if (!["none", "safeset", "tube"].includes(values.value)) throw new Error("--value must be none, safeset or tube");
  const versionDir = join(values.cache, values.version);
  const prov = provenance({ versionDir, trackName: values.track, gameVersion: values.version, seed: Number(values.seed), config: values });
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
  const threads = Number(values.threads);
  const started = performance.now();
  const trajectory = [{ ticks: 0, wall_s: 0, frames: entry.frames }];
  const passes = [];
  const workerStats = {};
  const workers = Array.from({ length: threads }, (_, i) => new Worker(new URL(import.meta.url), {
    workerData: { versionDir, trackName: values.track, seed: Number(values.seed) * 1000 + i, shared,
      beam: Number(values.beam), candidates: Number(values.candidates), proposals: values.proposals, value: values.value } }));
  const done = workers.map((worker, i) => new Promise((resolve) => {
    worker.on("message", (m) => {
      workerStats[i] = m.stats;
      if (m.type === "pass") passes.push({ worker: i, finished: m.finished, frames: m.frames, ref_frames: m.ref_frames,
        ticks: Number(Atomics.load(ticks, 0)) });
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
          const point = { ticks: Number(Atomics.load(ticks, 0)), wall_s: (performance.now() - started) / 1000, frames: m.frames,
            worker: i, ref_frames: m.ref_frames };
          trajectory.push(point);
          console.log(`${point.wall_s.toFixed(0)}s ${(point.ticks / 1e6).toFixed(0)}M: ${m.frames} (on ${m.ref_frames})`);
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
  const totals = Object.values(workerStats).reduce((acc, s) => {
    for (const [k, v] of Object.entries(s)) acc[k] = (acc[k] ?? 0) + v;
    return acc;
  }, {});
  const report = { schema: "polybot.search-g1.v1", arm: `g1-b${values.beam}-${values.proposals}${{ none: "", safeset: "-ss", tube: "-tube" }[values.value]}`, seed: Number(values.seed), threads,
    budget_ticks: budget, ticks: Number(Atomics.load(ticks, 0)), wall_s: (performance.now() - started) / 1000,
    base_frames: entry.frames, final_frames: finalFrames, improvement_ms: entry.frames - finalFrames,
    params: { ...G1_PARAMS, beam: Number(values.beam), proposals: values.proposals, candidates: Number(values.candidates),
      pulse: values.proposals === "pulse" ? PULSE_PARAMS : null,
      ...({ colored: { colored: COLORED_PARAMS }, keymix: { keymix: KEYMIX_PARAMS }, solid: { solid: SOLID_PARAMS } }[values.proposals] ?? {}),
      ...(values.value !== "none" ? { value: values.value, safeset: SAFESET_PARAMS } : {}) },
    stats: totals, trajectory, passes,
    final_verification: { replay_frames: final.replay_frames, game_verify: final.game_verify, ok: final.ok },
    final_recording: final.recording, provenance: prov };
  mkdirSync(dirname(values.out), { recursive: true });
  writeFileSync(values.out, JSON.stringify(report, null, 2));
  console.log(`done: ${entry.frames} → ${finalFrames} (Δ ${entry.frames - finalFrames}), ${(report.ticks / 1e9).toFixed(2)}e9 ticks, ` +
    `${report.wall_s.toFixed(0)} s, verified ${final.ok}; ${JSON.stringify(totals)}`);
}
