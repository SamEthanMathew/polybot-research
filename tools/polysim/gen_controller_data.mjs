// Training data for the learned repair controller (A3).
//
// Two sources, both written as float32 features (FEATURE_SIZE) + uint8 labels (key bits):
//   human:    every tick of each top-50 lap, features against that lap's own trace (on-line tracking);
//   recovery: random edits on the WR (Phase 2 operators, sections 1-7) repaired by R3b rolling repair;
//             every finished repair is replayed from the edit and each tick's features (against the WR)
//             are labelled with the key the search committed. Repairs that did not finish are dropped.
//
// Usage: node tools/polysim/gen_controller_data.mjs --repairs 200 --candidates 64 --threads 16 --seed 11 \
//          --out runs/research/summer-5/phase3/controller/data_round0

import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { parseArgs } from "node:util";
import { Worker, isMainThread, parentPort, workerData } from "node:worker_threads";
import { FEATURE_SIZE, FEATURE_VERSION, controllerFeatures } from "./controller.mjs";
import { editWindow, rng } from "./edits.mjs";
import { loadMessage, loadSim } from "./polysim.mjs";
import { alignIndex, referenceTrace, rollingRepair, statePosition } from "./repair.mjs";
import { CONTROLS, fromRecording } from "./transcript.mjs";

async function setup(versionDir, trackName, exportPath) {
  const sim = await loadSim(versionDir);
  sim.init(loadMessage(join(versionDir, "init.json")));
  const track = loadMessage(join(versionDir, "tracks", `${trackName}.json`));
  const entries = JSON.parse(readFileSync(exportPath, "utf8")).entries.filter((e) => e.recording);
  return { sim, track, entries };
}

/** Replay keys from frame ``from`` to ``to`` on ``car`` recording features against ``ref``. */
function record(sim, car, ref, keys, from, to, feats, labels) {
  const recent = [];
  let guess = null;
  const f = new Float32Array(FEATURE_SIZE);
  for (let frame = from; frame < to && !car.hasFinished; frame++) {
    if (car.state) {
      if (guess === null) guess = alignIndex(ref, statePosition(car.state), frame - 1, 4000).j;
      const { j } = controllerFeatures(car.state, ref, frame, guess, recent, f);
      guess = j;
      feats.push(Float32Array.from(f));
      labels.push(keys[frame]);
    }
    recent.push(keys[frame]);
    if (recent.length > 100) recent.shift();
    sim.step(car, CONTROLS[keys[frame]]);
  }
}

if (!isMainThread) {
  const { versionDir, trackName, exportPath, tasks, candidates, humans } = workerData;
  const { sim, track, entries } = await setup(versionDir, trackName, exportPath);
  const wr = referenceTrace(sim, track, fromRecording(sim, entries[0].recording, entries[0].frames), entries[0].frames);
  const limit = wr.frames + 3000;
  const cpLimits = wr.crossings.map((c) => c + 2000);
  // Human on-line data for the laps assigned to this worker.
  for (const idx of humans) {
    const e = entries[idx];
    const keys = fromRecording(sim, e.recording, e.frames);
    const ref = referenceTrace(sim, track, keys, e.frames);
    const feats = [];
    const labels = [];
    const car = sim.createCar(track);
    record(sim, car, ref, keys, 0, e.frames, feats, labels);
    sim.deleteCar(car);
    parentPort.postMessage({ type: "data", source: "human", position: e.position, feats: packF(feats), labels: Uint8Array.from(labels) });
  }
  for (const task of tasks) {
    const random = rng(task.seed);
    const keys = wr.keys.slice();
    editWindow(random, keys, task.w0, task.w1);
    const car = sim.createCar(track);
    for (let f = 0; f < task.w1; f++) sim.step(car, CONTROLS[keys[f]]);
    const atW1 = sim.snapshot(car);
    const applied = keys.slice();
    const r = rollingRepair(sim, car, wr, random, { candidates, segment: 1000, horizon: 3000, metrePenaltyMs: 100,
      speedPenaltyMs: 20, headingPenaltyMs: 5, limit, cpLimits, applied });
    let payload = null;
    if (r.finished) {
      sim.restore(atW1, car);
      const feats = [];
      const labels = [];
      record(sim, car, wr, applied, task.w1, r.frames, feats, labels);
      payload = { feats: packF(feats), labels: Uint8Array.from(labels) };
    }
    sim.deleteCar(car);
    parentPort.postMessage({ type: "data", source: "recovery", task, finished: r.finished,
      delta_ms: r.finished ? r.frames - wr.frames : null, ticks: r.ticks, ...(payload ?? {}) });
  }
  parentPort.postMessage({ type: "done" });
}

function packF(rows) {
  const out = new Float32Array(rows.length * FEATURE_SIZE);
  rows.forEach((r, i) => out.set(r, i * FEATURE_SIZE));
  return out;
}

if (isMainThread) {
  const { values } = parseArgs({ options: {
    export: { type: "string", default: "runs/leaderboard/summer-5-top50.json" }, track: { type: "string", default: "summer-5" },
    cache: { type: "string", default: ".cache/polytrack" }, version: { type: "string", default: "0.6.3" },
    repairs: { type: "string", default: "200" }, candidates: { type: "string", default: "64" },
    threads: { type: "string", default: "16" }, seed: { type: "string", default: "11" },
    out: { type: "string", default: "runs/research/summer-5/phase3/controller/data_round0" },
  } });
  const versionDir = join(values.cache, values.version);
  const { sim, track, entries } = await setup(versionDir, values.track, values.export);
  const wr = referenceTrace(sim, track, fromRecording(sim, entries[0].recording, entries[0].frames), entries[0].frames);
  const bounds = [0, ...wr.crossings, wr.frames];
  const random = rng(Number(values.seed));
  const tasks = [];
  for (let i = 0; i < Number(values.repairs); i++) {
    const k = i % 7; // sections 1-7
    const w0 = bounds[k] + Math.floor(random() * Math.max(1, bounds[k + 1] - bounds[k] - 100));
    tasks.push({ section: k + 1, w0, w1: Math.min(w0 + 100 + Math.floor(random() * 1400), wr.frames - 50),
      seed: Math.floor(random() * 2 ** 31) });
  }
  const threads = Number(values.threads);
  mkdirSync(values.out, { recursive: true });
  const parts = { human: { f: [], l: [] }, recovery: { f: [], l: [] } };
  const meta = { feature_version: FEATURE_VERSION, feature_size: FEATURE_SIZE, candidates: Number(values.candidates),
    seed: Number(values.seed), repairs: [], humans: [] };
  await Promise.all(Array.from({ length: threads }, (_, t) => new Promise((resolve, reject) => {
    const worker = new Worker(new URL(import.meta.url), { workerData: {
      versionDir, trackName: values.track, exportPath: values.export, candidates: Number(values.candidates),
      tasks: tasks.filter((_, i) => i % threads === t),
      humans: entries.map((_, i) => i).filter((i) => i % threads === t) } });
    worker.on("message", (m) => {
      if (m.type === "data") {
        if (m.feats) { parts[m.source].f.push(m.feats); parts[m.source].l.push(m.labels); }
        if (m.source === "recovery") {
          meta.repairs.push({ ...m.task, finished: m.finished, delta_ms: m.delta_ms, ticks: m.ticks, rows: m.labels?.length ?? 0 });
          if (meta.repairs.length % 20 === 0) console.log(`${meta.repairs.length}/${tasks.length} repairs`);
        } else meta.humans.push({ position: m.position, rows: m.labels.length });
      } else if (m.type === "done") resolve();
    });
    worker.on("error", reject);
  })));
  for (const [name, p] of Object.entries(parts)) {
    const rows = p.l.reduce((s, l) => s + l.length, 0);
    const f = new Float32Array(rows * FEATURE_SIZE);
    const l = new Uint8Array(rows);
    let o = 0;
    p.f.forEach((chunk, i) => { f.set(chunk, o * FEATURE_SIZE); l.set(p.l[i], o); o += p.l[i].length; });
    writeFileSync(join(values.out, `${name}_features.f32`), Buffer.from(f.buffer));
    writeFileSync(join(values.out, `${name}_labels.u8`), Buffer.from(l.buffer));
    meta[`${name}_rows`] = rows;
  }
  writeFileSync(join(values.out, "meta.json"), JSON.stringify(meta, null, 2));
  const fin = meta.repairs.filter((r) => r.finished);
  console.log(`human rows ${meta.human_rows}, recovery rows ${meta.recovery_rows}; repairs finished ${fin.length}/${meta.repairs.length}`);
  void sim; void track;
}
