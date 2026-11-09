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
// With --archive (Component B, docs/research/component-b.md) a share of passes are switch passes: replay the best lap to
// the start of a section, track an archive elite of another line family through it, then the best lap. Ordinary passes
// stay plain M1. The main thread owns the archive; workers read their copy between passes.
//
// Usage: node tools/polysim/search_m1.mjs --seed 1 --candidates 512 --budget 3e9 --threads 16 \
//          --out runs/research/summer-5/phase3/study/m1-c512-seed1.json

import { closeSync, mkdirSync, openSync, readFileSync, writeFileSync, writeSync } from "node:fs";
import { dirname, join } from "node:path";
import { parseArgs } from "node:util";
import { MessageChannel, Worker, isMainThread, parentPort, receiveMessageOnPort, workerData } from "node:worker_threads";
import { chooseSwitch, createArchive, labelLap, offerLap, sectionTimes } from "./archive.mjs";
import { FEATURE_SIZE, FEATURE_VERSION, controllerFeatures } from "./controller.mjs";
import { SMALL_EDIT_PARAMS, rng } from "./edits.mjs";
import { loadRanker, makeProposer } from "./proposer.mjs";
import { loadMessage, loadSim } from "./polysim.mjs";
import { provenance, sha256File } from "./provenance.mjs";
import { alignIndex, referenceTrace, rollingRepair, stateCheckpoint, statePosition } from "./repair.mjs";
import { CONTROLS, fromRecording, verifyTranscript } from "./transcript.mjs";

const MAX_FRAMES = 60000;
export const M1_PARAMS = { segment: 1000, horizon: 3000, metrePenaltyMs: 100, speedPenaltyMs: 20, headingPenaltyMs: 5,
  start: "frame0" };
// Component B. A switch pass may run slower than an ordinary one and still give an elite, so its finish limit is V2's.
export const ARCHIVE_PARAMS = { switchProb: 1 / 3, switchLimitMs: 3000 };

if (!isMainThread) {
  const { versionDir, trackName, seed, shared, candidates, start, logDir, workerIndex, rankerPath, pool, top,
    editParamsName, familiesPath, archivePort, switchProb, insert, allocCounts } = workerData;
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
  // Component B (optional; unset = original M1).
  const families = familiesPath ? JSON.parse(readFileSync(familiesPath, "utf8")) : null;
  const archive = families ? createArchive(families) : null;
  if (archive) Object.assign(stats, { switch_passes: 0, switch_finished: 0, switch_faster: 0, switch_ticks: 0, ordinary_ticks: 0, trace_ticks: 0 });
  const eliteTraces = new Map(); // cell key -> trace of its elite, built when first used
  const traceCost = (frames) => { add(frames); stats.trace_ticks += frames; };
  const eliteTrace = (elite) => {
    const held = eliteTraces.get(elite.key);
    if (held?.id === elite.id) return held.trace;
    const trace = referenceTrace(sim, track, elite.keys, elite.frames);
    traceCost(elite.frames);
    eliteTraces.set(elite.key, { id: elite.id, trace });
    return trace;
  };
  let version = -1;
  let ref = null;
  while (!stopping()) {
    if (Atomics.load(meta, 0) !== version) {
      version = Atomics.load(meta, 0);
      ref = referenceTrace(sim, track, bestKeys.slice(), Atomics.load(meta, 1));
      add(ref.frames);
      if (archive) ref.labels = labelLap(families, ref);
    }
    if (archive) for (let m = receiveMessageOnPort(archivePort); m; m = receiveMessageOnPort(archivePort)) archive.cells.set(m.message.key, m.message);
    const target = archive && random() < switchProb ? chooseSwitch(archive, ref.labels, random) : null;
    // Pass start: frame 0, or a random checkpoint of the current best (diversifies passes).
    const bounds = [0, ...ref.crossings];
    const from = target ? bounds[target.section - 1] : start === "frame0" ? 0 : bounds[Math.floor(random() * bounds.length)];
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
    // Inside the switch section (section - 1 checkpoints passed) track the elite, the best lap elsewhere (as pilot V2).
    const elite = target ? eliteTrace(target) : null;
    const refSelector = target ? (state) => (stateCheckpoint(state) < target.section ? elite : passRef) : null;
    const r = rollingRepair(sim, car, ref, random, { ...M1_PARAMS, candidates, objective: "time",
      limit: ref.frames + (target ? ARCHIVE_PARAMS.switchLimitMs : 300), cpLimits: ref.crossings.map((c) => c + 2000), applied,
      shouldStop: stopping, onTicks: add, onSegment, proposer, editParams, refSelector,
      candidatesAt: allocCounts ? (s0) => allocCounts[Math.floor(s0 / M1_PARAMS.segment)] ?? candidates : null });
    sim.deleteCar(car);
    const faster = r.finished && r.frames < Atomics.load(meta, 1);
    const lapId = `w${workerIndex}-p${passIndex}`;
    const pass = !archive ? undefined : { lap_id: lapId, kind: target ? "switch" : "ordinary", ticks: from + r.ticks,
      ...(target ? { section: target.section, family: target.family, elite_id: target.id, elite_frames: target.frames,
        elite_source: target.source } : {}) };
    if (archive) {
      stats[target ? "switch_ticks" : "ordinary_ticks"] += from + r.ticks;
      if (target) {
        stats.switch_passes += 1;
        if (r.finished) stats.switch_finished += 1;
        if (faster) stats.switch_faster += 1;
      }
      if (r.finished && insert) {
        const keys = applied.slice(0, r.frames + 10);
        const trace = referenceTrace(sim, track, keys, r.frames);
        traceCost(r.frames);
        parentPort.postMessage({ type: "lap", lap: { id: lapId, parent_frames: ref.frames, source: "search", frames: r.frames, keys,
          labels: labelLap(families, trace), splits: sectionTimes(trace, families.sections.length) }, stats });
      }
    }
    if (r.finished) {
      stats.finished += 1;
      if (faster) {
        stats.faster += 1;
        parentPort.postMessage({ type: "improvement", frames: r.frames, keys: applied.slice(0, r.frames + 10), from,
          ref_frames: ref.frames, stats, pass });
      }
    } else stats.aborted += 1;
    parentPort.postMessage({ type: "pass", from, finished: r.finished, frames: r.finished ? r.frames : null,
      ref_frames: ref.frames, stats, pass });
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
    archive: { type: "string", default: "" }, "archive-human-only": { type: "boolean", default: false },
    alloc: { type: "string", default: "" },
    "switch-prob": { type: "string", default: String(ARCHIVE_PARAMS.switchProb) },
    threads: { type: "string", default: "16" }, version: { type: "string", default: "0.6.3" },
    cache: { type: "string", default: ".cache/polytrack" }, out: { type: "string" },
  } });
  if (!["phase2", "small"].includes(values["edit-params"])) throw new Error("--edit-params must be phase2 or small");
  if (values.ranker && values["edit-params"] !== "phase2") throw new Error("--ranker uses the Phase 2 operators");
  if (values.archive && (values.ranker || values["edit-params"] !== "phase2")) throw new Error("--archive is plain M1 plus switch passes");
  if (values["archive-human-only"] && !values.archive) throw new Error("--archive-human-only needs --archive");
  if (values.alloc && (values.ranker || values.archive || values["edit-params"] !== "phase2")) throw new Error("--alloc is plain M1 plus allocation");
  // Item 13 (`m1-σ`): per-second candidate counts from a sensitivity profile; the profile's ticks are charged up front.
  const alloc = values.alloc ? JSON.parse(readFileSync(values.alloc, "utf8")) : null;
  if (alloc && alloc.segment_ms !== M1_PARAMS.segment) throw new Error("--alloc segment length differs from M1's");
  const versionDir = join(values.cache, values.version);
  const prov = provenance({ versionDir, trackName: values.track, gameVersion: values.version, seed: Number(values.seed), config: values });
  const entries = JSON.parse(readFileSync(values.export, "utf8")).entries;
  const entry = entries.find((e) => e.position === Number(values.base));
  const sim = await loadSim(versionDir);
  sim.init(loadMessage(join(versionDir, "init.json")));
  const track = loadMessage(join(versionDir, "tracks", `${values.track}.json`));
  const shared = { keys: new SharedArrayBuffer(MAX_FRAMES), meta: new SharedArrayBuffer(12), ticks: new SharedArrayBuffer(8) };
  const bestKeys = new Uint8Array(shared.keys);
  const meta = new Int32Array(shared.meta);
  const ticks = new BigInt64Array(shared.ticks);
  if (alloc) Atomics.store(ticks, 0, BigInt(alloc.profile_ticks));
  bestKeys.set(fromRecording(sim, entry.recording, entry.frames, MAX_FRAMES - entry.frames));
  Atomics.store(meta, 1, entry.frames);
  if (values["log-candidates"]) mkdirSync(values["log-candidates"], { recursive: true });
  const budget = Number(values.budget);
  const started = performance.now();
  const trajectory = [{ ticks: 0, wall_s: 0, frames: entry.frames }];
  const passes = [];
  const workerStats = {};
  const threads = Number(values.threads);
  // Component B: the fastest human lap per cell, by the elite score. Tracing them is counted in the budget.
  const families = values.archive ? JSON.parse(readFileSync(values.archive, "utf8")) : null;
  const archive = families ? createArchive(families) : null;
  const channels = families ? Array.from({ length: threads }, () => new MessageChannel()) : [];
  const insertions = [];
  const incumbents = new Map([[entry.frames, `human-${entry.position}`]]); // lap frames -> lap id; every best lap is strictly faster
  const insert = (lap) => {
    const tick = Number(Atomics.load(ticks, 0));
    const parent = lap.parent_frames === undefined ? null : incumbents.get(lap.parent_frames) ?? null;
    for (const elite of offerLap(archive, lap, { parent, tick })) {
      const { keys: _keys, ...record } = elite;
      insertions.push(record);
      for (const { port1 } of channels) port1.postMessage(elite);
    }
  };
  if (archive) {
    for (const e of entries.filter((x) => x.recording)) {
      const keys = fromRecording(sim, e.recording, e.frames);
      const trace = referenceTrace(sim, track, keys, e.frames);
      Atomics.add(ticks, 0, BigInt(e.frames));
      insert({ id: `human-${e.position}`, source: "human", frames: e.frames, keys: keys.slice(0, e.frames + 10),
        labels: labelLap(families, trace), splits: sectionTimes(trace, families.sections.length) });
    }
  }
  const workers = Array.from({ length: threads }, (_, i) => new Worker(new URL(import.meta.url), {
    workerData: { versionDir, trackName: values.track, seed: Number(values.seed) * 1000 + i, shared,
      candidates: Number(values.candidates), start: values.start, logDir: values["log-candidates"] || null, workerIndex: i,
      rankerPath: values.ranker || null, pool: Number(values.pool), top: Number(values.top),
      editParamsName: values["edit-params"], familiesPath: values.archive || null, archivePort: channels[i]?.port2,
      switchProb: Number(values["switch-prob"]), insert: !values["archive-human-only"], allocCounts: alloc ? alloc.counts : null },
    transferList: channels[i] ? [channels[i].port2] : [] }));
  const done = workers.map((worker, i) => new Promise((resolve) => {
    worker.on("message", (m) => {
      workerStats[i] = m.stats;
      if (m.type === "lap") insert(m.lap);
      if (m.type === "pass") passes.push({ worker: i, from: m.from, finished: m.finished, frames: m.frames, ref_frames: m.ref_frames,
        ticks: Number(Atomics.load(ticks, 0)), ...(m.pass ? { pass: m.pass } : {}) });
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
          if (m.pass) {
            Object.assign(point, { lap_id: m.pass.lap_id, parent: incumbents.get(m.ref_frames), pass: m.pass });
            incumbents.set(m.frames, m.pass.lap_id);
          }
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
  for (const { port1 } of channels) port1.close();
  const finalFrames = Atomics.load(meta, 1);
  const final = verifyTranscript(sim, track, bestKeys, finalFrames);
  const totals = Object.values(workerStats).reduce((acc, s) => {
    for (const [k, v] of Object.entries(s)) acc[k] = (acc[k] ?? 0) + v;
    return acc;
  }, {});
  const armSuffix = values.archive ? (values["archive-human-only"] ? "-b-human" : "-b")
    : values.ranker ? `-pi-${values.ranker.split("/").at(-2)}` : values["edit-params"] === "small" ? "-small"
      : values.alloc ? "-sigma" : "";
  const report = { schema: "polybot.search-m1.v1", arm: `m1-c${values.candidates}${armSuffix}`, seed: Number(values.seed), threads,
    budget_ticks: budget, ticks: Number(Atomics.load(ticks, 0)), wall_s: (performance.now() - started) / 1000,
    base_frames: entry.frames, final_frames: finalFrames, improvement_ms: entry.frames - finalFrames,
    params: { ...M1_PARAMS, candidates: Number(values.candidates), start: values.start,
      log_candidates: values["log-candidates"] || null, ranker: values.ranker || null,
      pool: values.ranker ? Number(values.pool) : null, top: values.ranker ? Number(values.top) : null,
      edit_params: values["edit-params"],
      ...(alloc ? { alloc: values.alloc, alloc_sha256: sha256File(values.alloc), alloc_profile_ticks: alloc.profile_ticks } : {}) },
    stats: totals, trajectory, passes,
    final_verification: { replay_frames: final.replay_frames, game_verify: final.game_verify, ok: final.ok },
    final_recording: final.recording, provenance: prov };
  if (archive) {
    const labels = (keys, frames) => labelLap(families, referenceTrace(sim, track, keys, frames));
    report.archive = { families: values.archive, families_sha256: sha256File(values.archive), switch_prob: Number(values["switch-prob"]),
      switch_limit_ms: ARCHIVE_PARAMS.switchLimitMs, insert: !values["archive-human-only"], insertions,
      cells: [...archive.cells.values()].map(({ keys: _keys, ...elite }) => elite),
      final_lap_id: incumbents.get(finalFrames), final_labels: labels(bestKeys, finalFrames),
      base_labels: labels(fromRecording(sim, entry.recording, entry.frames), entry.frames) };
  }
  mkdirSync(dirname(values.out), { recursive: true });
  writeFileSync(values.out, JSON.stringify(report, null, 2));
  console.log(`done: ${entry.frames} → ${finalFrames} (Δ ${entry.frames - finalFrames}), ${(report.ticks / 1e9).toFixed(2)}e9 ticks, ` +
    `${report.wall_s.toFixed(0)} s, verified ${final.ok}; ${JSON.stringify(totals)}`);
}
