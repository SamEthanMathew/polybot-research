// Phase 0 gate tests for the headless simulator (docs/research/roadmap.md).
//
//   T1 fidelity      every leaderboard recording finishes at its recorded frame
//                    (direct stepping and the game's own Verify path)
//   T2 determinism   independent simulator instances produce identical state streams
//   T3 savestates    memory snapshot/restore is byte-exact, including after divergence
//   T4 throughput    ticks/s on one core and with parallel worker threads
//
// Usage: node tools/polysim/phase0.mjs --export runs/leaderboard/summer-5-top50.json \
//          --track summer-5 [--out runs/research/phase0] [--threads 1,2,4,8,16]

import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import os from "node:os";
import { join } from "node:path";
import { parseArgs } from "node:util";
import { Worker, isMainThread, parentPort, workerData } from "node:worker_threads";
import { decodeBasic, loadMessage, loadSim, stateHash } from "./polysim.mjs";

const NEUTRAL = { up: false, right: false, down: false, left: false, reset: false };

async function setup(versionDir, trackName) {
  const sim = await loadSim(versionDir);
  sim.init(loadMessage(join(versionDir, "init.json")));
  const track = loadMessage(join(versionDir, "tracks", `${trackName}.json`));
  return { sim, track };
}

/** Run a recording to the finish; return frames and a hash over every state. */
function runRecording(sim, track, recording, limit, onTick) {
  const car = sim.createCar(track);
  const controls = sim.recordingControls(recording);
  const hash = createHash("sha256");
  while (!car.hasFinished && car.frames < limit) {
    const state = sim.step(car, controls.getControls(car.frames));
    hash.update(new Uint8Array(state));
    onTick?.(car, controls);
  }
  const result = { frames: car.frames, finished: car.hasFinished, streamHash: hash.digest("hex").slice(0, 16),
    final: decodeBasic(car.state) };
  controls.dispose?.();
  sim.deleteCar(car);
  return result;
}

if (!isMainThread) {
  // T2/T4 worker: independent V8 isolate and WASM instance.
  const { versionDir, trackName, recording, frames, mode, seconds } = workerData;
  const { sim, track } = await setup(versionDir, trackName);
  if (mode === "determinism") {
    parentPort.postMessage(runRecording(sim, track, recording, frames + 2000));
  } else {
    let ticks = 0;
    let laps = 0;
    const start = performance.now();
    while (performance.now() - start < seconds * 1000) {
      ticks += runRecording(sim, track, recording, frames + 2000).frames;
      laps += 1;
    }
    parentPort.postMessage({ ticks, laps, elapsed_s: (performance.now() - start) / 1000 });
  }
} else {
  const { values } = parseArgs({ options: {
    export: { type: "string" }, track: { type: "string", default: "summer-5" },
    version: { type: "string", default: "0.6.3" }, cache: { type: "string", default: ".cache/polytrack" },
    out: { type: "string", default: "runs/research/phase0" }, threads: { type: "string", default: "1,2,4,8,16" },
    seconds: { type: "string", default: "10" },
  } });
  const versionDir = join(values.cache, values.version);
  const exported = JSON.parse(readFileSync(values.export, "utf8"));
  const entries = exported.entries.filter((entry) => entry.recording);
  const wr = entries[0];
  const report = {
    schema: "polybot.phase0-report.v1", started_at: new Date().toISOString(),
    host: { cpus: os.cpus().length, cpu_model: os.cpus()[0]?.model, node: process.version, platform: process.platform },
    game_files: JSON.parse(readFileSync(join(versionDir, "manifest.json"), "utf8")).files,
    track: values.track, track_id: exported.track_id, recordings: entries.length,
  };

  const loadStart = performance.now();
  const { sim, track } = await setup(versionDir, values.track);
  report.load_ms = Math.round(performance.now() - loadStart);
  report.test_determinism = sim.testDeterminism()?.isDeterminstic ?? null;
  console.log(`loaded in ${report.load_ms} ms; game testDeterminism=${report.test_determinism}`);

  // T1 fidelity
  const fidelity = [];
  for (const entry of entries) {
    const direct = runRecording(sim, track, entry.recording, entry.frames + 2000);
    const verified = sim.verify(track, entry.recording, entry.frames);
    const ok = direct.finished && direct.frames === entry.frames && verified;
    fidelity.push({ position: entry.position, id: entry.id, expected_frames: entry.frames, frames: direct.frames,
      finished: direct.finished, verify: verified, exact: ok, stream_hash: direct.streamHash });
    if (!ok) console.log(`  MISMATCH #${entry.position}: expected ${entry.frames}, got ${direct.frames} verify=${verified}`);
  }
  const exact = fidelity.filter((row) => row.exact).length;
  report.t1_fidelity = { exact, total: fidelity.length, rows: fidelity };
  console.log(`T1 fidelity: ${exact}/${fidelity.length} exact`);

  // T2 determinism across independent instances
  const runInWorker = (data) => new Promise((resolve, reject) => {
    const worker = new Worker(new URL(import.meta.url), { workerData: data });
    worker.once("message", resolve);
    worker.once("error", reject);
  });
  const base = { versionDir, trackName: values.track, recording: wr.recording, frames: wr.frames };
  const instances = await Promise.all([1, 2, 3].map(() => runInWorker({ ...base, mode: "determinism" })));
  const mainHash = fidelity[0].stream_hash;
  const hashes = [mainHash, ...instances.map((item) => item.streamHash)];
  report.t2_determinism = { identical: hashes.every((hash) => hash === mainHash), hashes };
  console.log(`T2 determinism: ${report.t2_determinism.identical ? "identical" : "DIFFERENT"} across ${hashes.length} instances`);

  // T3 savestates at several points, including the early airborne window (~4 s).
  const savestates = [];
  for (const at of [4500, 20000, 35000, 45000]) {
    const car = sim.createCar(track);
    const controls = sim.recordingControls(wr.recording);
    while (car.frames < at) sim.step(car, controls.getControls(car.frames));
    const memoryBefore = sim.memoryBytes();
    let t = performance.now();
    const snap = sim.snapshot(car);
    const snapshotMs = performance.now() - t;

    const reference = [];
    const window = 5000;
    for (let i = 0; i < window; i++) reference.push(stateHash(sim.step(car, controls.getControls(car.frames))));
    const after = sim.api.mod.HEAPU8;
    let dirtyPages = 0;
    for (let page = 0; page < snap.memory.length; page += 4096) {
      const a = snap.memory.subarray(page, page + 4096);
      const b = after.subarray(page, page + 4096);
      if (Buffer.compare(a, b) !== 0) dirtyPages += 1;
    }

    t = performance.now();
    sim.restore(snap, car);
    const restoreMs = performance.now() - t;
    let replayMatches = true;
    for (let i = 0; i < window; i++) {
      if (stateHash(sim.step(car, controls.getControls(car.frames))) !== reference[i]) { replayMatches = false; break; }
    }

    // Diverge (hard left, full brake), restore, then finish the lap with the recorded inputs.
    sim.restore(snap, car);
    for (let i = 0; i < 3000; i++) sim.step(car, { ...NEUTRAL, left: true, down: true });
    sim.restore(snap, car);
    while (!car.hasFinished && car.frames < wr.frames + 2000) sim.step(car, controls.getControls(car.frames));
    const finishAfterDivergence = car.frames;

    // Repeated restore cost.
    t = performance.now();
    for (let i = 0; i < 100; i++) sim.restore(snap, car);
    const restore100Ms = performance.now() - t;
    savestates.push({ at, memory_bytes: snap.memory.length, memory_bytes_after: sim.memoryBytes(), memory_before: memoryBefore,
      snapshot_ms: +snapshotMs.toFixed(3), restore_ms: +restoreMs.toFixed(3), restore_avg_ms: +(restore100Ms / 100).toFixed(3),
      dirty_pages_after_5000_ticks: dirtyPages, total_pages: Math.ceil(snap.memory.length / 4096),
      replay_identical: replayMatches, finish_after_divergence: finishAfterDivergence,
      finish_matches: finishAfterDivergence === wr.frames });
    controls.dispose?.();
    sim.deleteCar(car);
    console.log(`T3 savestate @${at}: replay ${replayMatches ? "identical" : "DIFFERENT"}, ` +
      `finish after divergence ${finishAfterDivergence} (${finishAfterDivergence === wr.frames ? "ok" : "MISMATCH"}), ` +
      `snapshot ${snapshotMs.toFixed(2)} ms, restore ${restoreMs.toFixed(2)} ms, dirty pages ${dirtyPages}/${Math.ceil(snap.memory.length / 4096)}`);
  }
  report.t3_savestates = { all_ok: savestates.every((row) => row.replay_identical && row.finish_matches), rows: savestates };

  // T4 throughput
  const single = runRecording(sim, track, wr.recording, wr.frames + 2000);
  let t = performance.now();
  for (let i = 0; i < 3; i++) runRecording(sim, track, wr.recording, wr.frames + 2000);
  const singleRate = (3 * single.frames) / ((performance.now() - t) / 1000);
  const parallel = [];
  for (const count of values.threads.split(",").map(Number)) {
    const results = await Promise.all(Array.from({ length: count },
      () => runInWorker({ ...base, mode: "throughput", seconds: Number(values.seconds) })));
    const ticks = results.reduce((sum, item) => sum + item.ticks, 0);
    const elapsed = Math.max(...results.map((item) => item.elapsed_s));
    parallel.push({ threads: count, ticks_per_s: Math.round(ticks / elapsed), laps_per_s: +(results.reduce((s, r) => s + r.laps, 0) / elapsed).toFixed(2) });
    console.log(`T4 throughput: ${count} threads → ${Math.round(ticks / elapsed).toLocaleString()} ticks/s`);
  }
  report.t4_throughput = { single_thread_ticks_per_s: Math.round(singleRate), parallel };
  console.log(`T4 single thread: ${Math.round(singleRate).toLocaleString()} ticks/s`);

  report.gate = {
    fidelity_pass: exact >= Math.min(48, entries.length),
    savestate_pass: report.t3_savestates.all_ok,
    determinism_pass: report.t2_determinism.identical,
  };
  report.gate.pass = report.gate.fidelity_pass && report.gate.savestate_pass && report.gate.determinism_pass;
  report.finished_at = new Date().toISOString();
  mkdirSync(values.out, { recursive: true });
  const path = join(values.out, `phase0-${values.track}-${report.started_at.replace(/[:.]/g, "-")}.json`);
  writeFileSync(path, JSON.stringify(report, null, 2));
  console.log(`GATE ${report.gate.pass ? "PASS" : "FAIL"}; report ${path}`);
}
