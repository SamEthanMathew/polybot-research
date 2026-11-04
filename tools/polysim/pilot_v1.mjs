// Phase 3 pilot V1: can downstream repair rescue edits made before the chaos horizon?
//
// For every checkpoint section of the reference lap, sample random input edits (the
// Phase 2 operators, with a true 1 + Poisson(1) edit count), then finish the lap with:
//   R0 open-loop replay, R1 position-aligned replay, R2 local repair (+R1),
//   R3 rolling repair (segment-wise local search scored by lag and line deviation; added
//   before the run after a diagnostic showed divergence surfaces seconds after an edit).
// Pre-declared rule (log 2026-11-04): PASS if, pooled over sections 1–7 and excluding
// null edits, some method finishes >= 30% of edits with median finish <= reference + 10 ms;
// STRONG PASS if some method also yields a verified finish faster than the reference.
//
// Usage: node tools/polysim/pilot_v1.mjs --export runs/leaderboard/summer-5-top50.json \
//          --edits 150 --r2-edits 40 --threads 16 --seed 1 --out runs/research/summer-5/phase3/pilot_v1.json

import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { parseArgs } from "node:util";
import { Worker, isMainThread, parentPort, workerData } from "node:worker_threads";
import { editWindow, rng } from "./edits.mjs";
import { loadMessage, loadSim } from "./polysim.mjs";
import { alignedReplay, drive, localRepair, openLoop, referenceTrace, rollingRepair, rollingRepairMulti, statePosition } from "./repair.mjs";
import { CONTROLS, fromRecording, verifyTranscript } from "./transcript.mjs";

const SLOW_LIMIT_MS = 3000; // a finish up to 3 s slower than the reference still counts as "finished"
const CP_SLACK_MS = 2000; // give up when a checkpoint is reached > 2 s later than the reference

async function setup(versionDir, trackName, exportPath, allRefs = false) {
  const sim = await loadSim(versionDir);
  sim.init(loadMessage(join(versionDir, "init.json")));
  const track = loadMessage(join(versionDir, "tracks", `${trackName}.json`));
  const entries = JSON.parse(readFileSync(exportPath, "utf8")).entries.filter((e) => e.recording);
  const traces = (allRefs ? entries : entries.slice(0, 1))
    .map((e) => referenceTrace(sim, track, fromRecording(sim, e.recording, e.frames), e.frames));
  return { sim, track, ref: traces[0], refs: traces };
}

if (!isMainThread) {
  const { versionDir, trackName, exportPath, tasks, r2Candidates, r2WindowMs, r3Candidates, r3Options, r4Options } = workerData;
  const { sim, track, ref, refs } = await setup(versionDir, trackName, exportPath, tasks.some((t) => t.r4));
  const limit = ref.frames + SLOW_LIMIT_MS;
  const cpLimits = ref.crossings.map((c) => c + CP_SLACK_MS);
  // One reference car advanced through the tasks in w0 order; savestate at each w0.
  tasks.sort((a, b) => a.w0 - b.w0);
  // Exactly one physics car per worker (as in every earlier phase): ``runner`` advances along
  // the reference; each task works on a JS record sharing its id and restores it afterwards.
  const runner = sim.createCar(track);
  const car = { ...runner };
  const p = new Float64Array(3);
  let ticks = 0;
  for (const task of tasks) {
    while (runner.frames < task.w0) { sim.step(runner, CONTROLS[ref.keys[runner.frames]]); ticks += 1; }
    const atW0 = sim.snapshot(runner);
    const random = rng(task.seed);
    const keys = ref.keys.slice();
    // Control tasks apply no edit: they measure what R3 gains on its own from an unedited state.
    const ops = task.control ? [] : editWindow(random, keys, task.w0, task.w1);
    // Apply the edited window.
    sim.restore(atW0, car);
    for (let f = task.w0; f < task.w1; f++) { sim.step(car, CONTROLS[keys[f]]); ticks += 1; }
    const atW1 = sim.snapshot(car);
    statePosition(car.state, p);
    const j = (task.w1 - 1) * 3;
    const divergence = Math.hypot(p[0] - ref.pos[j], p[1] - ref.pos[j + 1], p[2] - ref.pos[j + 2]);
    const record = { ...task, ops, divergence_m: divergence };
    if (task.control) {
      sim.restore(atW1, car);
      const r3Keys = keys.slice();
      // The control exercises the repair method under test (R4 when enabled, otherwise R3).
      const r3 = tasks.some((t) => t.r4)
        ? rollingRepairMulti(sim, car, refs, ref, random, { ...r4Options, limit, cpLimits, applied: r3Keys })
        : rollingRepair(sim, car, ref, random, { candidates: r3Candidates, ...r3Options, limit, cpLimits, applied: r3Keys });
      ticks += r3.ticks;
      record.r3 = { finished: r3.finished, frames: r3.finished ? r3.frames : null, segments: r3.segments,
        method: tasks.some((t) => t.r4) ? "r4" : "r3" };
      record.transcripts = r3.finished
        ? [{ method: "r3_control", frames: r3.frames, keys: Buffer.from(r3Keys.subarray(0, r3.frames + 10)).toString("base64") }] : [];
      parentPort.postMessage({ type: "record", record });
      sim.restore(atW0, runner);
      continue;
    }
    // R0 open-loop.
    sim.restore(atW1, car);
    const r0Keys = keys.slice();
    const r0 = drive(sim, car, (f) => keys[Math.min(f, keys.length - 1)], r0Keys, limit, cpLimits);
    ticks += r0.ticks;
    record.r0 = { finished: r0.finished, frames: r0.finished ? r0.frames : null };
    record.null_edit = divergence === 0 && r0.finished && r0.frames === ref.frames;
    // R1 position-aligned replay.
    sim.restore(atW1, car);
    const r1Keys = keys.slice();
    const r1 = drive(sim, car, alignedReplay(ref), r1Keys, limit, cpLimits);
    ticks += r1.ticks;
    record.r1 = { finished: r1.finished, frames: r1.finished ? r1.frames : null };
    const finishes = [];
    if (r0.finished) finishes.push(["r0", r0.frames, r0Keys]);
    if (r1.finished) finishes.push(["r1", r1.frames, r1Keys]);
    // R2 local repair.
    if (task.r2) {
      const r2 = localRepair(sim, car, atW1, ref, r1Keys, task.w1, random,
        { candidates: r2Candidates, windowMs: r2WindowMs, limit, cpLimits });
      ticks += r2.ticks;
      record.r2 = { finished: Boolean(r2.best), frames: r2.best?.frames ?? null, candidate: r2.best?.candidate ?? null };
      // Validity: candidate 0 is the unmodified R1 continuation, so R2 can never be worse than R1.
      if (r1.finished && (!r2.best || r2.best.frames > r1.frames)) record.r2_consistency_error = true;
      if (r2.best) finishes.push(["r2", r2.best.frames, r2.best.keys]);
    }
    // R4 retrieval repair (V1c).
    if (task.r4) {
      sim.restore(atW1, car);
      const r4Keys = keys.slice();
      const r4 = rollingRepairMulti(sim, car, refs, ref, random, { ...r4Options, limit, cpLimits, applied: r4Keys });
      ticks += r4.ticks;
      record.r4 = { finished: r4.finished, frames: r4.finished ? r4.frames : null, segments: r4.segments, refs_used: r4.refs_used };
      if (r4.finished) finishes.push(["r4", r4.frames, r4Keys]);
    }
    // R3 rolling repair (amendment logged before the run).
    if (task.r3) {
      sim.restore(atW1, car);
      const r3Keys = keys.slice();
      const r3 = rollingRepair(sim, car, ref, random, { candidates: r3Candidates, ...r3Options, limit, cpLimits, applied: r3Keys });
      ticks += r3.ticks;
      record.r3 = { finished: r3.finished, frames: r3.finished ? r3.frames : null, segments: r3.segments };
      if (r3.finished) finishes.push(["r3", r3.frames, r3Keys]);
    }
    // Ship transcripts for verification: every faster-than-reference finish, plus a 5% sample.
    record.transcripts = finishes
      .filter(([, frames]) => frames < ref.frames || random() < 0.05)
      .map(([method, frames, k]) => ({ method, frames, keys: Buffer.from(k.subarray(0, frames + 10)).toString("base64") }));
    parentPort.postMessage({ type: "record", record });
    sim.restore(atW0, runner); // put the reference car back at w0 before advancing to the next task
  }
  parentPort.postMessage({ type: "done", ticks });
} else {
  const { values } = parseArgs({ options: {
    export: { type: "string", default: "runs/leaderboard/summer-5-top50.json" }, track: { type: "string", default: "summer-5" },
    version: { type: "string", default: "0.6.3" }, cache: { type: "string", default: ".cache/polytrack" },
    edits: { type: "string", default: "150" }, "r2-edits": { type: "string", default: "40" },
    "r2-candidates": { type: "string", default: "40" }, "r2-window": { type: "string", default: "1500" },
    "r3-edits": { type: "string", default: "30" }, controls: { type: "string", default: "5" },
    "r3-segment": { type: "string", default: "1500" }, "r3-speed-penalty": { type: "string", default: "0" },
    "r3-heading-penalty": { type: "string", default: "0" }, "max-section": { type: "string", default: "99" },
    "r4-edits": { type: "string", default: "0" }, "r4-candidates": { type: "string", default: "32" },
    "r4-nearest": { type: "string", default: "8" }, "r3-candidates": { type: "string", default: "16" },
    threads: { type: "string", default: "16" }, seed: { type: "string", default: "1" },
    out: { type: "string", default: "runs/research/summer-5/phase3/pilot_v1.json" },
  } });
  const versionDir = join(values.cache, values.version);
  const started = performance.now();
  const { sim, track, ref } = await setup(versionDir, values.track, values.export);

  // ---- validity checks before any data counts ----
  const checks = [];
  const car = sim.createCar(track);
  for (const start of [0, 1, 7622, 25000, 44000]) {
    sim.deleteCar(car);
    Object.assign(car, sim.createCar(track));
    for (let f = 0; f < start; f++) sim.step(car, CONTROLS[ref.keys[f]]);
    const save = sim.snapshot(car);
    const applied = new Uint8Array(ref.keys.length);
    const a = drive(sim, car, openLoop(ref), applied, ref.frames + 100);
    sim.restore(save, car);
    const b = drive(sim, car, alignedReplay(ref), applied, ref.frames + 100);
    const keysMatch = applied.subarray(start, ref.frames).every((v, i) => v === ref.keys[start + i]);
    checks.push({ start, r0_frames: a.frames, r1_frames: b.frames, r1_keys_identical: keysMatch,
      ok: a.finished && a.frames === ref.frames && b.finished && b.frames === ref.frames && keysMatch });
  }
  sim.deleteCar(car);
  console.log("validity checks (no edit must reproduce the reference):", JSON.stringify(checks));
  if (!checks.every((c) => c.ok)) throw new Error("validity check failed; not running the pilot");

  // ---- tasks ----
  const bounds = [0, ...ref.crossings, ref.frames];
  const random = rng(Number(values.seed));
  const tasks = [];
  const editsPerSection = Number(values.edits);
  const controlsPerSection = Number(values.controls);
  const r2Edits = Number(values["r2-edits"]);
  for (let k = 0; k < Math.min(bounds.length - 1, Number(values["max-section"])); k++) {
    for (let i = 0; i < editsPerSection; i++) {
      const w0 = bounds[k] + Math.floor(random() * Math.max(1, bounds[k + 1] - bounds[k] - 100));
      const length = 100 + Math.floor(random() * 1400);
      const w1 = Math.min(w0 + length, ref.frames - 50);
      tasks.push({ section: k + 1, index: i, w0, w1, seed: Math.floor(random() * 2 ** 31), r2: i < r2Edits,
        r3: i < Number(values["r3-edits"]), r4: i < Number(values["r4-edits"]) });
    }
    for (let i = 0; i < controlsPerSection; i++) {
      const w0 = bounds[k] + Math.floor(random() * Math.max(1, bounds[k + 1] - bounds[k] - 100));
      tasks.push({ section: k + 1, index: i, w0, w1: w0, seed: Math.floor(random() * 2 ** 31), control: true });
    }
  }
  const threads = Number(values.threads);
  const chunks = Array.from({ length: threads }, (_, t) => tasks.filter((_, i) => i % threads === t));
  const records = [];
  let workerTicks = 0;
  await Promise.all(chunks.map((chunk) => new Promise((resolve, reject) => {
    const worker = new Worker(new URL(import.meta.url), { workerData: {
      versionDir, trackName: values.track, exportPath: values.export, tasks: chunk,
      r2Candidates: Number(values["r2-candidates"]), r2WindowMs: Number(values["r2-window"]),
      r3Candidates: Number(values["r3-candidates"]),
      r3Options: { segment: Number(values["r3-segment"]), speedPenaltyMs: Number(values["r3-speed-penalty"]),
        headingPenaltyMs: Number(values["r3-heading-penalty"]) },
      r4Options: { candidates: Number(values["r4-candidates"]), nearest: Number(values["r4-nearest"]) } } });
    worker.on("message", (m) => {
      if (m.type === "record") {
        records.push(m.record);
        if (records.length % 100 === 0) console.log(`${records.length}/${tasks.length} edits done`);
      } else if (m.type === "done") { workerTicks += m.ticks; resolve(); }
    });
    worker.on("error", reject);
  })));

  // ---- verify shipped transcripts with full replay + the game's Verify ----
  let verified = 0;
  let verifyFailures = 0;
  for (const record of records) {
    for (const t of record.transcripts) {
      const keys = new Uint8Array(ref.keys.length + 5000);
      keys.set(ref.keys.subarray(0, keys.length));
      const shipped = Buffer.from(t.keys, "base64");
      keys.set(shipped);
      keys.fill(shipped[shipped.length - 1] ?? 0, shipped.length);
      const check = verifyTranscript(sim, track, keys, t.frames);
      t.verified = check.ok;
      verified += 1;
      if (!check.ok) verifyFailures += 1;
      if (t.frames < ref.frames && check.ok) t.recording = check.recording;
      delete t.keys;
    }
  }

  // ---- summary and pre-declared evaluation ----
  function median(xs) {
    if (!xs.length) return null;
    const s = [...xs].sort((a, b) => a - b);
    return s.length % 2 ? s[(s.length - 1) / 2] : (s[s.length / 2 - 1] + s[s.length / 2]) / 2;
  }
  const summarise = (rows, method) => {
    const tried = rows.filter((r) => r[method]);
    const done = tried.filter((r) => r[method].finished);
    const deltas = done.map((r) => r[method].frames - ref.frames);
    const faster = records.flatMap((r) => (rows.includes(r) ? r.transcripts : []))
      .filter((t) => t.method === method && t.frames < ref.frames && t.verified);
    return { edits: tried.length, finished: done.length, finish_rate: tried.length ? done.length / tried.length : null,
      median_delta_ms: median(deltas), p25_delta_ms: deltas.length ? [...deltas].sort((a, b) => a - b)[Math.floor(deltas.length / 4)] : null,
      faster_than_reference_verified: faster.length, best_delta_ms: deltas.length ? Math.min(...deltas) : null };
  };
  const controls = records.filter((r) => r.control);
  const nonNull = records.filter((r) => !r.null_edit && !r.control);
  const controlSummary = {};
  for (let k = 1; k < bounds.length; k++) {
    const rows = controls.filter((r) => r.section === k);
    const deltas = rows.filter((r) => r.r3.finished).map((r) => r.r3.frames - ref.frames);
    controlSummary[k] = { runs: rows.length, finished: deltas.length, median_delta_ms: median(deltas),
      best_delta_ms: deltas.length ? Math.min(...deltas) : null };
  }
  const bySection = {};
  for (let k = 1; k < bounds.length; k++) {
    const rows = nonNull.filter((r) => r.section === k);
    bySection[k] = { null_edits: records.filter((r) => r.section === k && r.null_edit).length,
      r0: summarise(rows, "r0"), r1: summarise(rows, "r1"), r2: summarise(rows, "r2"), r3: summarise(rows, "r3"), r4: summarise(rows, "r4") };
  }
  const early = nonNull.filter((r) => r.section <= 7);
  const pooled = { r0: summarise(early, "r0"), r1: summarise(early, "r1"), r2: summarise(early, "r2"),
    r3: summarise(early, "r3"), r4: summarise(early, "r4") };
  const passing = Object.entries(pooled).filter(([, s]) => s.finish_rate >= 0.3 && s.median_delta_ms !== null && s.median_delta_ms <= 10);
  const strong = Object.entries(pooled).filter(([, s]) => s.faster_than_reference_verified > 0);
  const verdict = passing.length ? (strong.length ? "STRONG PASS" : "PASS") : "FAIL";
  const report = {
    schema: "polybot.pilot-v1.v1", started_at: new Date(Date.now() - (performance.now() - started)).toISOString(),
    wall_s: (performance.now() - started) / 1000, ticks: workerTicks, reference_frames: ref.frames,
    params: { edits_per_section: editsPerSection, r2_edits_per_section: r2Edits, r2_candidates: Number(values["r2-candidates"]),
      r2_window_ms: Number(values["r2-window"]), r3_edits_per_section: Number(values["r3-edits"]),
      r3_candidates: Number(values["r3-candidates"]), r3_segment_ms: Number(values["r3-segment"]),
      r3_speed_penalty_ms_per_mps: Number(values["r3-speed-penalty"]), r3_heading_penalty_ms_per_deg: Number(values["r3-heading-penalty"]),
      max_section: Number(values["max-section"]), r4_edits_per_section: Number(values["r4-edits"]),
      r4_candidates: Number(values["r4-candidates"]), r4_nearest: Number(values["r4-nearest"]), slow_limit_ms: SLOW_LIMIT_MS, cp_slack_ms: CP_SLACK_MS, seed: Number(values.seed) },
    validity_checks: checks, verification: { transcripts_verified: verified, failures: verifyFailures },
    r2_consistency_errors: records.filter((r) => r.r2_consistency_error).length,
    null_edits: records.length - nonNull.length - controls.length, pooled_sections_1_7: pooled, by_section: bySection,
    r3_control_no_edit: controlSummary,
    verdict, passing_methods: passing.map(([m]) => m), strong_methods: strong.map(([m]) => m), records,
  };
  mkdirSync(dirname(values.out), { recursive: true });
  writeFileSync(values.out, JSON.stringify(report, null, 2));
  console.log("R3 control (no edit):", JSON.stringify(controlSummary));
  console.log(JSON.stringify({ verdict, pooled_sections_1_7: pooled, null_edits: report.null_edits,
    verification: report.verification, r2_consistency_errors: report.r2_consistency_errors,
    ticks: workerTicks, wall_s: report.wall_s }, null, 1));
  for (const [k, s] of Object.entries(bySection)) {
    console.log(`section ${k}: null ${s.null_edits} | ` + ["r0", "r1", "r2", "r3", "r4"].map((m) =>
      `${m} ${s[m].finished}/${s[m].edits} med ${s[m].median_delta_ms} fast ${s[m].faster_than_reference_verified}`).join(" | "));
  }
}
