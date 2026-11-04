// Phase 3 pilot V2 (headroom): can real human early-section gains reach the finish once
// downstream inputs are repaired?
//
// For each section k in 1..7, the three non-WR runs with the fastest split in k are donors.
// From the WR's state at the start of section k, rolling repair (R3b scoring) tracks the
// donor's lap while the car is in section k, then tracks the WR for the rest of the lap.
// Controls: the same repair tracking only the WR from a section start (no donor).
// Pre-declared (log 2026-11-04): PASS if >= 1 verified finish faster than the WR.
//
// Usage: node tools/polysim/pilot_v2.mjs --candidates 512 --threads 16 \
//          --out runs/research/summer-5/phase3/pilot_v2.json

import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { parseArgs } from "node:util";
import { Worker, isMainThread, parentPort, workerData } from "node:worker_threads";
import { rng } from "./edits.mjs";
import { loadMessage, loadSim } from "./polysim.mjs";
import { referenceTrace, rollingRepair, stateCheckpoint } from "./repair.mjs";
import { CONTROLS, fromRecording, verifyTranscript } from "./transcript.mjs";

async function setup(versionDir, trackName, exportPath) {
  const sim = await loadSim(versionDir);
  sim.init(loadMessage(join(versionDir, "init.json")));
  const track = loadMessage(join(versionDir, "tracks", `${trackName}.json`));
  const entries = JSON.parse(readFileSync(exportPath, "utf8")).entries.filter((e) => e.recording);
  const refs = entries.map((e) => ({ position: e.position,
    ...referenceTrace(sim, track, fromRecording(sim, e.recording, e.frames), e.frames) }));
  return { sim, track, refs };
}

if (!isMainThread) {
  const { versionDir, trackName, exportPath, tasks, options } = workerData;
  const { sim, track, refs } = await setup(versionDir, trackName, exportPath);
  const wr = refs[0];
  const limit = wr.frames + 3000;
  const cpLimits = wr.crossings.map((c) => c + 2000);
  for (const task of tasks) {
    const start = task.section === 1 ? 0 : wr.crossings[task.section - 2];
    const car = sim.createCar(track);
    for (let f = 0; f < start; f++) sim.step(car, CONTROLS[wr.keys[f]]);
    const applied = wr.keys.slice();
    const donor = task.donor === null ? null : refs.find((r) => r.position === task.donor);
    // Track the donor while still inside section k (k-1 checkpoints passed), the WR afterwards.
    const refSelector = donor ? (state) => (stateCheckpoint(state) < task.section ? donor : wr) : null;
    const result = rollingRepair(sim, car, wr, rng(task.seed), { ...options, limit, cpLimits, applied, refSelector });
    sim.deleteCar(car);
    parentPort.postMessage({ type: "record", record: { ...task, start, finished: result.finished,
      frames: result.finished ? result.frames : null, segments: result.segments, ticks: result.ticks,
      keys: result.finished ? Buffer.from(applied.subarray(0, result.frames + 10)).toString("base64") : null } });
  }
  parentPort.postMessage({ type: "done" });
} else {
  const { values } = parseArgs({ options: {
    export: { type: "string", default: "runs/leaderboard/summer-5-top50.json" }, track: { type: "string", default: "summer-5" },
    cache: { type: "string", default: ".cache/polytrack" }, version: { type: "string", default: "0.6.3" },
    candidates: { type: "string", default: "512" }, donors: { type: "string", default: "3" },
    "control-sections": { type: "string", default: "1,4" }, threads: { type: "string", default: "16" },
    seed: { type: "string", default: "2" }, out: { type: "string", default: "runs/research/summer-5/phase3/pilot_v2.json" },
  } });
  const versionDir = join(values.cache, values.version);
  const started = performance.now();
  const { sim, track, refs } = await setup(versionDir, values.track, values.export);
  const wr = refs[0];
  const splits = (r) => { const b = [0, ...r.crossings, r.frames]; return b.slice(1).map((v, i) => v - b[i]); };
  const wrSplits = splits(wr);
  const random = rng(Number(values.seed));
  const tasks = [];
  for (let k = 1; k <= 7; k++) {
    const ranked = refs.slice(1).map((r) => ({ position: r.position, split: splits(r)[k - 1] }))
      .sort((a, b) => a.split - b.split).slice(0, Number(values.donors));
    for (const d of ranked) {
      tasks.push({ section: k, donor: d.position, donor_split_ms: d.split, wr_split_ms: wrSplits[k - 1],
        donor_advantage_ms: wrSplits[k - 1] - d.split, seed: Math.floor(random() * 2 ** 31) });
    }
  }
  for (const k of values["control-sections"].split(",").filter(Boolean).map(Number)) {
    tasks.push({ section: k, donor: null, control: true, seed: Math.floor(random() * 2 ** 31) });
  }
  // Longest tasks first for better packing.
  tasks.sort((a, b) => a.section - b.section);
  const threads = Math.min(Number(values.threads), tasks.length);
  const chunks = Array.from({ length: threads }, (_, t) => tasks.filter((_, i) => i % threads === t));
  const options = { candidates: Number(values.candidates), segment: 1000, horizon: 3000, metrePenaltyMs: 100,
    speedPenaltyMs: 20, headingPenaltyMs: 5 };
  const records = [];
  await Promise.all(chunks.map((chunk) => new Promise((resolve, reject) => {
    const worker = new Worker(new URL(import.meta.url), { workerData: {
      versionDir, trackName: values.track, exportPath: values.export, tasks: chunk, options } });
    worker.on("message", (m) => {
      if (m.type === "record") {
        records.push(m.record);
        const r = m.record;
        console.log(`section ${r.section} donor ${r.donor ?? "none"}: ${r.finished ? `${r.frames} (Δ ${r.frames - wr.frames} ms)` : "DNF"}` +
          (r.donor ? `; donor advantage ${r.donor_advantage_ms} ms` : " (control)"));
      } else if (m.type === "done") resolve();
    });
    worker.on("error", reject);
  })));
  // Verify every finish (full replay + game Verify).
  for (const r of records) {
    if (!r.finished) continue;
    const keys = new Uint8Array(wr.keys.length + 5000);
    const shipped = Buffer.from(r.keys, "base64");
    keys.set(shipped);
    keys.fill(shipped[shipped.length - 1] ?? 0, shipped.length);
    const check = verifyTranscript(sim, track, keys, r.frames);
    r.verified = check.ok;
    if (check.ok && r.frames < wr.frames) r.recording = check.recording;
    delete r.keys;
  }
  const faster = records.filter((r) => !r.control && r.verified && r.frames < wr.frames);
  const report = {
    schema: "polybot.pilot-v2.v1", wall_s: (performance.now() - started) / 1000,
    ticks: records.reduce((s, r) => s + r.ticks, 0), reference_frames: wr.frames, options,
    verdict: faster.length ? "PASS" : "FAIL", faster_verified: faster.length,
    best_frames: faster.length ? Math.min(...faster.map((r) => r.frames)) : null, records,
  };
  mkdirSync(dirname(values.out), { recursive: true });
  writeFileSync(values.out, JSON.stringify(report, null, 2));
  console.log(`verdict ${report.verdict}; faster verified ${faster.length}; best ${report.best_frames}; ` +
    `ticks ${report.ticks.toExponential(2)}; wall ${report.wall_s.toFixed(0)} s`);
}
