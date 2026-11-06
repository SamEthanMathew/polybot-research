// M1: forward receding-horizon search (MPC-style TAS) on input transcripts.
//
// Each worker runs full-lap passes. A pass starts at frame 0 (or a random checkpoint) on the
// current best lap and moves forward in 1 s segments: it tries ``candidates`` random edits
// (Phase 2 operators) of the current continuation over the segment, follows the best lap
// (position-aligned replay) for a 3 s lookahead, scores the end state by time relative to the
// best lap at the car's position (being ahead counts) plus line-deviation, speed-deficit and
// heading penalties, commits the best candidate and continues. Everything downstream is
// re-optimised as the pass goes, so there is no repair toll and no fixed remainder. A pass
// that finishes faster than the current best is re-verified by the main thread (full replay
// and game Verify) and becomes the shared best.
//
// Usage: node tools/polysim/search_m1.mjs --seed 1 --candidates 512 --budget 3e9 --threads 16 \
//          --out runs/research/summer-5/phase3/study/m1-c512-seed1.json

import { closeSync, mkdirSync, openSync, readFileSync, writeFileSync, writeSync } from "node:fs";
import { dirname, join } from "node:path";
import { parseArgs } from "node:util";
import { Worker, isMainThread, parentPort, workerData } from "node:worker_threads";
import { FEATURE_SIZE, FEATURE_VERSION, controllerFeatures } from "./controller.mjs";
import { SMALL_EDIT_PARAMS, rng } from "./edits.mjs";
import { loadRanker, makeProposer } from "./proposer.mjs";
import { loadMessage, loadSim } from "./polysim.mjs";
import { provenance } from "./provenance.mjs";
import { alignIndex, referenceTrace, rollingRepair, statePosition } from "./repair.mjs";
import { CONTROLS, fromRecording, verifyTranscript } from "./transcript.mjs";

const MAX_FRAMES = 60000;
export const M1_PARAMS = { segment: 1000, horizon: 3000, metrePenaltyMs: 100, speedPenaltyMs: 20, headingPenaltyMs: 5,
  start: "frame0" };

if (!isMainThread) {
  const { versionDir, trackName, seed, shared, candidates, start, logDir, workerIndex, rankerPath, pool, top,
    editParamsName } = workerData;
  // Optional behaviour-neutral candidate logging (distillation data for the proposal policy).
  const logFd = logDir ? openSync(join(logDir, `worker-${workerIndex}.jsonl`), "a") : null;
  const feats = new Float32Array(FEATURE_SIZE);
  const random = rng(seed);
  const sim = await loadSim(versionDir);
  sim.init(loadMessage(join(versionDir, "init.json")));
  const track = loadMessage(join(versionDir, "tracks", `${trackName}.json`));
  const bestKeys = new Uint8Array(shared.keys);
  const meta = new Int32Array(shared.meta); // [version, bestFrames, stop]
  const ticks = new BigInt64Array(shared.ticks);
  const add = (n) => Atomics.add(ticks, 0, BigInt(n));
  const stopping = () => Atomics.load(meta, 2) !== 0;
  const stats = { passes: 0, finished: 0, faster: 0, aborted: 0 };
  // Phase 4 P4b arms (all optional; unset = original M1).
  if (rankerPath) Object.assign(stats, { proposer_ms: 0, proposer_segments: 0 });
  const proposer = rankerPath
    ? makeProposer(loadRanker(JSON.parse(readFileSync(rankerPath, "utf8"))), { pool, top, stats }) : null;
  const editParams = editParamsName === "small" ? SMALL_EDIT_PARAMS : undefined;
  let version = -1;
  let ref = null;
  while (!stopping()) {
    if (Atomics.load(meta, 0) !== version) {
      version = Atomics.load(meta, 0);
      ref = referenceTrace(sim, track, bestKeys.slice(), Atomics.load(meta, 1));
      add(ref.frames);
    }
    // Pass start: frame 0, or a random checkpoint of the current best (diversifies passes).
    const bounds = [0, ...ref.crossings];
    const from = start === "frame0" ? 0 : bounds[Math.floor(random() * bounds.length)];
    const car = sim.createCar(track);
    for (let f = 0; f < from; f++) sim.step(car, CONTROLS[ref.keys[f]]);
    add(from);
    const applied = ref.keys.slice();
    stats.passes += 1;
    const passIndex = stats.passes;
    const passRef = ref;
    const onSegment = logFd === null ? null : (seg) => {
      let features = null;
      if (seg.state) {
        const guess = alignIndex(passRef, statePosition(seg.state), seg.s0 - 1, 4000).j;
        const recent = Array.from(seg.base.subarray(Math.max(0, seg.s0 - 100), seg.s0));
        controllerFeatures(seg.state, passRef, seg.s0, guess, recent, feats);
        features = Array.from(feats, (v) => Math.round(v * 1e4) / 1e4);
      }
      writeSync(logFd, JSON.stringify({ worker: workerIndex, pass: passIndex, ref_frames: passRef.frames, s0: seg.s0, s1: seg.s1,
        feature_version: FEATURE_VERSION, features, winner: seg.winner, committed: seg.committed,
        candidates: seg.candidates.map((x) => [x.ops, Number.isFinite(x.score) ? Math.round(x.score * 100) / 100 : null]) }) + "\n");
    };
    const r = rollingRepair(sim, car, ref, random, { ...M1_PARAMS, candidates, objective: "time",
      limit: ref.frames + 300, cpLimits: ref.crossings.map((c) => c + 2000), applied, shouldStop: stopping, onTicks: add, onSegment,
      proposer, editParams });
    sim.deleteCar(car);
    if (r.finished) {
      stats.finished += 1;
      if (r.frames < Atomics.load(meta, 1)) {
        stats.faster += 1;
        parentPort.postMessage({ type: "improvement", frames: r.frames, keys: applied.slice(0, r.frames + 10), from,
          ref_frames: ref.frames, stats });
      }
    } else stats.aborted += 1;
    parentPort.postMessage({ type: "pass", from, finished: r.finished, frames: r.finished ? r.frames : null,
      ref_frames: ref.frames, stats });
  }
  if (logFd !== null) closeSync(logFd);
  parentPort.postMessage({ type: "done", stats });
} else {
  const { values } = parseArgs({ options: {
    export: { type: "string", default: "runs/leaderboard/summer-5-top50.json" }, track: { type: "string", default: "summer-5" },
    base: { type: "string", default: "1" }, seed: { type: "string", default: "1" }, budget: { type: "string", default: "3e9" },
    candidates: { type: "string", default: "512" }, start: { type: "string", default: "frame0" },
    "log-candidates": { type: "string", default: "" },
    ranker: { type: "string", default: "" }, pool: { type: "string", default: "512" }, top: { type: "string", default: "64" },
    "edit-params": { type: "string", default: "phase2" },
    threads: { type: "string", default: "16" }, version: { type: "string", default: "0.6.3" },
    cache: { type: "string", default: ".cache/polytrack" }, out: { type: "string" },
  } });
  if (!["phase2", "small"].includes(values["edit-params"])) throw new Error("--edit-params must be phase2 or small");
  if (values.ranker && values["edit-params"] !== "phase2") throw new Error("--ranker uses the Phase 2 operators");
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
  if (values["log-candidates"]) mkdirSync(values["log-candidates"], { recursive: true });
  const budget = Number(values.budget);
  const started = performance.now();
  const trajectory = [{ ticks: 0, wall_s: 0, frames: entry.frames }];
  const passes = [];
  const workerStats = {};
  const threads = Number(values.threads);
  const workers = Array.from({ length: threads }, (_, i) => new Worker(new URL(import.meta.url), {
    workerData: { versionDir, trackName: values.track, seed: Number(values.seed) * 1000 + i, shared,
      candidates: Number(values.candidates), start: values.start, logDir: values["log-candidates"] || null, workerIndex: i,
      rankerPath: values.ranker || null, pool: Number(values.pool), top: Number(values.top),
      editParamsName: values["edit-params"] } }));
  const done = workers.map((worker, i) => new Promise((resolve) => {
    worker.on("message", (m) => {
      workerStats[i] = m.stats;
      if (m.type === "pass") passes.push({ worker: i, from: m.from, finished: m.finished, frames: m.frames, ref_frames: m.ref_frames,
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
          const point = { ticks: Number(Atomics.load(ticks, 0)), wall_s: (performance.now() - started) / 1000,
            frames: m.frames, worker: i, from: m.from, ref_frames: m.ref_frames };
          trajectory.push(point);
          console.log(`${point.wall_s.toFixed(0)}s ${(point.ticks / 1e6).toFixed(0)}M: ${m.frames} (pass from ${m.from} on ${m.ref_frames})`);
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
  const armSuffix = values.ranker ? `-pi-${values.ranker.split("/").at(-2)}` : values["edit-params"] === "small" ? "-small" : "";
  const report = { schema: "polybot.search-m1.v1", arm: `m1-c${values.candidates}${armSuffix}`, seed: Number(values.seed), threads,
    budget_ticks: budget, ticks: Number(Atomics.load(ticks, 0)), wall_s: (performance.now() - started) / 1000,
    base_frames: entry.frames, final_frames: finalFrames, improvement_ms: entry.frames - finalFrames,
    params: { ...M1_PARAMS, candidates: Number(values.candidates), start: values.start,
      log_candidates: values["log-candidates"] || null, ranker: values.ranker || null,
      pool: values.ranker ? Number(values.pool) : null, top: values.ranker ? Number(values.top) : null,
      edit_params: values["edit-params"] }, stats: totals, trajectory, passes,
    final_verification: { replay_frames: final.replay_frames, game_verify: final.game_verify, ok: final.ok },
    final_recording: final.recording, provenance: prov };
  mkdirSync(dirname(values.out), { recursive: true });
  writeFileSync(values.out, JSON.stringify(report, null, 2));
  console.log(`done: ${entry.frames} → ${finalFrames} (Δ ${entry.frames - finalFrames}), ${(report.ticks / 1e9).toFixed(2)}e9 ticks, ` +
    `${report.wall_s.toFixed(0)} s, verified ${final.ok}; ${JSON.stringify(totals)}`);
}
