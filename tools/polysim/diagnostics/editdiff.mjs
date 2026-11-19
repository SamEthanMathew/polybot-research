// Where are the edits? Index-aligned input diff of each final lap against its base lap: changed frames per key (steering
// = left/right, throttle = up/down), first and last changed frame, and the share of changed frames before a given time.
// The search reports do not record operator types, so this is the closest available proxy. Exploratory, read-only.
//
// Usage: node tools/polysim/diagnostics/editdiff.mjs --track winter-3 --base 2 --horizon-ms 26400 --out out.json runs.../*.json

import { readFileSync, writeFileSync } from "node:fs";
import { basename, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";

const POLYSIM = join(dirname(fileURLToPath(import.meta.url)), "..");
const { loadMessage, loadSim } = await import(join(POLYSIM, "polysim.mjs"));
const { fromRecording, DOWN, LEFT, RIGHT, UP } = await import(join(POLYSIM, "transcript.mjs"));

const { values, positionals } = parseArgs({ allowPositionals: true, options: {
  track: { type: "string" }, base: { type: "string" }, "horizon-ms": { type: "string" }, out: { type: "string" },
  version: { type: "string", default: "0.6.3" }, cache: { type: "string", default: ".cache/polytrack" },
} });
const dir = join(values.cache, values.version);
const sim = await loadSim(dir);
sim.init(loadMessage(join(dir, "init.json")));
const entry = JSON.parse(readFileSync(`runs/tas/${values.track}.json`, "utf8")).entries
  .find((e) => e.position === Number(values.base));
const base = fromRecording(sim, entry.recording, entry.frames, 0);
const horizon = Number(values["horizon-ms"]);

const laps = [];
for (const path of positionals) {
  const run = JSON.parse(readFileSync(path, "utf8"));
  const frames = run.final_verification.replay_frames;
  const keys = fromRecording(sim, run.final_recording, frames, 0);
  let steer = 0, throttle = 0, any = 0, before = 0, first = null, last = null;
  for (let f = 0; f < frames; f++) {
    const d = keys[f] ^ base[f];
    if (!d) continue;
    any += 1;
    if (d & (LEFT | RIGHT)) steer += 1;
    if (d & (UP | DOWN)) throttle += 1;
    if (f < horizon) before += 1;
    if (first === null) first = f;
    last = f;
  }
  laps.push({ name: basename(path, ".json"), seed: run.seed, gain_ms: entry.frames - frames, changed_frames: any,
    steer_changed: steer, throttle_changed: throttle, changed_before_horizon: before, first_changed_ms: first,
    last_changed_ms: last });
}
writeFileSync(values.out, JSON.stringify({ track: values.track, base_frames: entry.frames, horizon_ms: horizon, laps }, null, 1));
for (const l of laps) console.log(values.track, l.name, l.gain_ms, l.changed_frames, l.steer_changed, l.throttle_changed,
  l.changed_before_horizon, l.first_changed_ms, l.last_changed_ms);
