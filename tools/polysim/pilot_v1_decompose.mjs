// Pilot V1 follow-up: split R3's finish delta into the edit's own cost and the repair cost.
// Re-creates each edit deterministically from its task seed (same RNG order as pilot_v1.mjs),
// runs the edited window, then measures the lag behind the reference at the car's position
// after a settling period with R1 (the edit's cost before any repair search).
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { parseArgs } from "node:util";
import { editWindow, rng } from "./edits.mjs";
import { loadMessage, loadSim } from "./polysim.mjs";
import { alignIndex, alignedReplay, drive, referenceTrace, statePosition } from "./repair.mjs";
import { CONTROLS, fromRecording } from "./transcript.mjs";

const { values } = parseArgs({ options: {
  pilot: { type: "string", default: "runs/research/summer-5/phase3/pilot_v1.json" },
  export: { type: "string", default: "runs/leaderboard/summer-5-top50.json" },
  cache: { type: "string", default: ".cache/polytrack/0.6.3" }, track: { type: "string", default: "summer-5" },
  settle: { type: "string", default: "300" }, method: { type: "string", default: "r3" },
} });
const pilot = JSON.parse(readFileSync(values.pilot, "utf8"));
const sim = await loadSim(values.cache);
sim.init(loadMessage(join(values.cache, "init.json")));
const track = loadMessage(join(values.cache, "tracks", `${values.track}.json`));
const entry = JSON.parse(readFileSync(values.export, "utf8")).entries[0];
const ref = referenceTrace(sim, track, fromRecording(sim, entry.recording, entry.frames), entry.frames);
const M = values.method;
const rows = pilot.records.filter((r) => r[M] && !r.control && !r.null_edit);
const settle = Number(values.settle);
const p = new Float64Array(3);
const out = [];
for (const r of rows) {
  const random = rng(r.seed);
  const keys = ref.keys.slice();
  editWindow(random, keys, r.w0, r.w1);
  const car = sim.createCar(track);
  for (let f = 0; f < r.w1; f++) sim.step(car, CONTROLS[keys[f]]);
  const applied = keys.slice();
  drive(sim, car, alignedReplay(ref), applied, r.w1 + settle);
  let lag = null;
  let dev = null;
  if (car.frames === r.w1 + settle && car.state) {
    statePosition(car.state, p);
    const a = alignIndex(ref, p, car.frames - 1, 4000);
    lag = car.frames - 1 - a.j;
    dev = a.dist;
  }
  sim.deleteCar(car);
  out.push({ section: r.section, w0: r.w0, w1: r.w1, r3_finished: r[M].finished, r3_delta_ms: r[M].finished ? r[M].frames - ref.frames : null,
    edit_lag_ms: lag, edit_dev_m: dev, repair_cost_ms: r[M].finished && lag !== null ? r[M].frames - ref.frames - lag : null, method: M });
}
writeFileSync(values.pilot.replace(/\.json$/, M === "r3" ? "_decompose.json" : `_decompose_${M}.json`), JSON.stringify(out, null, 2));
const med = (xs) => { const s = xs.filter((x) => x !== null).sort((a, b) => a - b); return s.length ? s[Math.floor(s.length / 2)] : null; };
const fin = out.filter((o) => o.r3_finished && o.edit_lag_ms !== null);
console.log(`R3 edits ${out.length}, finished ${fin.length}`);
console.log(`finished: median total delta ${med(fin.map((o) => o.r3_delta_ms))} ms = median edit lag ${med(fin.map((o) => o.edit_lag_ms))} ms + median repair cost ${med(fin.map((o) => o.repair_cost_ms))} ms`);
console.log(`edit lag (all R3 edits, ${settle} ms after window): median ${med(out.map((o) => o.edit_lag_ms))} ms; finished vs not: ${med(fin.map((o) => o.edit_lag_ms))} vs ${med(out.filter((o) => !o.r3_finished).map((o) => o.edit_lag_ms))}`);
const small = fin.filter((o) => Math.abs(o.edit_lag_ms) <= 10);
console.log(`finished edits with |edit lag| <= 10 ms: ${small.length}; their median repair cost ${med(small.map((o) => o.repair_cost_ms))} ms; their median total ${med(small.map((o) => o.r3_delta_ms))} ms`);
console.log("repair cost quartiles", [0.1, 0.25, 0.5, 0.75, 0.9].map((q) => { const s = fin.map((o) => o.repair_cost_ms).sort((a, b) => a - b); return s[Math.floor(q * (s.length - 1))]; }));
