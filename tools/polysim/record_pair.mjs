// Record per-tick states of the WR and a bruteforce result for side-by-side comparison
// (input to tools/render_ghost_video.py).
// Usage: node tools/polysim/record_pair.mjs --best runs/research/summer-5/phase2/bf-uniform-seed2.json
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { parseArgs } from "node:util";
import { loadMessage, loadSim } from "./polysim.mjs";
import { COLUMNS, decodeRow } from "./record_states.mjs";

const { values } = parseArgs({ options: {
  export: { type: "string", default: "runs/leaderboard/summer-5-top50.json" }, best: { type: "string" },
  track: { type: "string", default: "summer-5" }, cache: { type: "string", default: ".cache/polytrack/0.6.3" },
  out: { type: "string", default: "runs/research/summer-5/compare" },
} });
const sim = await loadSim(values.cache);
sim.init(loadMessage(join(values.cache, "init.json")));
const track = loadMessage(join(values.cache, "tracks", `${values.track}.json`));
const wr = JSON.parse(readFileSync(values.export, "utf8")).entries[0];
const best = JSON.parse(readFileSync(values.best, "utf8"));
mkdirSync(values.out, { recursive: true });
for (const [name, rec, frames] of [["wr", wr.recording, wr.frames], ["best", best.final_recording, best.final_frames]]) {
  const car = sim.createCar(track);
  const controls = sim.recordingControls(rec);
  const out = new Float32Array(frames * COLUMNS.length);
  const row = new Float64Array(COLUMNS.length);
  while (!car.hasFinished && car.frames < frames + 100) {
    decodeRow(sim.step(car, controls.getControls(car.frames)), row);
    out.set(row, (car.frames - 1) * COLUMNS.length);
  }
  if (car.frames !== frames) throw new Error(`${name} did not reproduce`);
  writeFileSync(join(values.out, `${name}.f32`), Buffer.from(out.buffer));
  console.log(name, car.frames);
}
