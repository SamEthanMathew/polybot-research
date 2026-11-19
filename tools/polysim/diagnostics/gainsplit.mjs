// Where along the lap does a search gain its time? For each final lap, the time gap to the base lap at matched position:
// for base-lap frame i, the nearest point j of the final lap (windowed search that follows the lap); the cumulative gain
// at base time i is i - j (positive = the final lap is ahead). Exploratory diagnostic (adapted from tassplit.mjs).
// Read-only and offline.
//
// Usage: node tools/polysim/diagnostics/gainsplit.mjs --track winter-3 --base 2 --horizon-ms 26400 --out out.json runs.../g1-pulse-seed2.json ...
//   --horizon-ms is the base-lap time at the measured horizon (base frames - horizon_remaining_s * 1000).

import { readFileSync, writeFileSync } from "node:fs";
import { basename, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";

const POLYSIM = join(dirname(fileURLToPath(import.meta.url)), "..");
const { loadMessage, loadSim } = await import(join(POLYSIM, "polysim.mjs"));
const { alignIndex, referenceTrace } = await import(join(POLYSIM, "repair.mjs"));
const { fromRecording } = await import(join(POLYSIM, "transcript.mjs"));

const { values, positionals } = parseArgs({ allowPositionals: true, options: {
  track: { type: "string" }, base: { type: "string" }, "horizon-ms": { type: "string" }, out: { type: "string" },
  version: { type: "string", default: "0.6.3" }, cache: { type: "string", default: ".cache/polytrack" },
  step: { type: "string", default: "100" },
} });
const dir = join(values.cache, values.version);
const sim = await loadSim(dir);
sim.init(loadMessage(join(dir, "init.json")));
const track = loadMessage(join(dir, "tracks", `${values.track}.json`));
const entry = JSON.parse(readFileSync(`runs/tas/${values.track}.json`, "utf8")).entries
  .find((e) => e.position === Number(values.base));
const base = referenceTrace(sim, track, fromRecording(sim, entry.recording, entry.frames, 0), entry.frames);
const horizon = Number(values["horizon-ms"]);
const step = Number(values.step);

/** Cumulative gain (base frame - matched final frame) at base frames 0, step, 2 step, ..., and at the horizon. */
function profile(lap) {
  const at = (i, guess) => alignIndex(lap, base.pos.subarray(3 * i, 3 * i + 3), guess, 400);
  const samples = [];
  let guess = 0, maxDist = 0, atHorizon = null;
  for (let i = 0; i < base.frames; i++) {
    const a = at(i, guess);
    guess = a.j;
    maxDist = Math.max(maxDist, a.dist);
    if (i === horizon - 1) atHorizon = i - a.j;
    if ((i + 1) % step === 0) samples.push([i + 1, i - a.j]);
  }
  return { samples, atHorizon, maxDist };
}

const laps = [];
for (const path of positionals) {
  const run = JSON.parse(readFileSync(path, "utf8"));
  if (run.base_frames !== entry.frames) throw new Error(`${path}: base ${run.base_frames} vs export ${entry.frames}`);
  const frames = run.final_verification.replay_frames;
  const lap = referenceTrace(sim, track, fromRecording(sim, run.final_recording, frames, 0), frames);
  const total = base.frames - frames;
  const p = total === 0 ? { samples: [], atHorizon: 0, maxDist: 0 } : profile(lap);
  laps.push({ name: basename(path, ".json"), path, arm: run.arm, seed: run.seed, final_frames: frames, gain_ms: total,
    gain_before_horizon_ms: p.atHorizon, gain_after_horizon_ms: total - p.atHorizon,
    max_line_distance_m: p.maxDist, cumulative_gain: p.samples });
}
writeFileSync(values.out, JSON.stringify({ track: values.track, base_position: Number(values.base), base_frames: base.frames,
  horizon_ms: horizon, step_ms: step, laps }, null, 1));
for (const l of laps) console.log(values.track, l.name, l.gain_ms, l.gain_before_horizon_ms, l.gain_after_horizon_ms);
