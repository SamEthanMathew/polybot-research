// Phase 4 SFT prior dataset (declared in docs/research/log.md, 2026-11-05). Human-difference edits (label 1) and random
// Phase 2 edits (label 0) from the same state, encoded exactly as the P4b ranker's inputs (proposer.mjs).
//
// Usage: node tools/polysim/sft_dataset.mjs --out runs/research/summer-5/phase4/sft/dataset
// Writes <out>.bin (Float32 rows: inputs + label + human position) and <out>.json (metadata).

import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { parseArgs } from "node:util";
import { FEATURE_SIZE, controllerFeatures } from "./controller.mjs";
import { editWindow, poisson, rng } from "./edits.mjs";
import { diffOps } from "./human_edits.mjs";
import { loadMessage, loadSim } from "./polysim.mjs";
import { INPUT_SIZE, editDescriptor } from "./proposer.mjs";
import { alignIndex, referenceTrace, statePosition } from "./repair.mjs";
import { CONTROLS, fromRecording } from "./transcript.mjs";

const SEGMENT = 1000;
const { values } = parseArgs({ options: {
  export: { type: "string", default: "runs/leaderboard/summer-5-top50.json" }, track: { type: "string", default: "summer-5" },
  version: { type: "string", default: "0.6.3" }, cache: { type: "string", default: ".cache/polytrack" },
  stride: { type: "string", default: "100" }, samples: { type: "string", default: "4" }, "max-offline": { type: "string", default: "5" },
  seed: { type: "string", default: "0" }, out: { type: "string" },
} });
const stride = Number(values.stride), samples = Number(values.samples), maxOffline = Number(values["max-offline"]);
const versionDir = join(values.cache, values.version);
const sim = await loadSim(versionDir);
sim.init(loadMessage(join(versionDir, "init.json")));
const track = loadMessage(join(versionDir, "tracks", `${values.track}.json`));
const entries = JSON.parse(readFileSync(values.export, "utf8")).entries;
const wr = entries.find((e) => e.position === 1);
const ref = referenceTrace(sim, track, fromRecording(sim, wr.recording, wr.frames, 0), wr.frames);
const random = rng(Number(values.seed));
const ROW = INPUT_SIZE + 2;
const rows = [];
const feats = new Float32Array(FEATURE_SIZE);
const counts = { runs: 0, anchors: 0, offline: 0, no_edits: 0, positives: 0, op_flip: 0, op_shift: 0, op_remove: 0 };
const addRow = (ops, s0, label, position) => {
  const row = new Float32Array(ROW);
  for (let k = 0; k < FEATURE_SIZE; k++) row[k] = Math.round(feats[k] * 1e4) / 1e4; // as logged for training
  row[FEATURE_SIZE] = s0 / 50000;
  editDescriptor(ops, s0, row, FEATURE_SIZE + 1);
  row[INPUT_SIZE] = label;
  row[INPUT_SIZE + 1] = position;
  rows.push(row);
};

for (const entry of entries) {
  if (entry.position === 1) continue;
  const human = fromRecording(sim, entry.recording, entry.frames, SEGMENT + 1);
  const car = sim.createCar(track);
  let guess = 0, state = null;
  while (!car.hasFinished && car.frames < entry.frames + 10) {
    state = sim.step(car, CONTROLS[human[car.frames]]);
    const s0 = car.frames;
    if (s0 % stride || s0 + SEGMENT > entry.frames) continue;
    counts.anchors += 1;
    const { j, dist } = alignIndex(ref, statePosition(state), guess, 4000);
    guess = j;
    if (dist > maxOffline || j + 1 + SEGMENT > ref.frames) { counts.offline += 1; continue; }
    const recent = Array.from(human.subarray(Math.max(0, s0 - 100), s0));
    controllerFeatures(state, ref, s0, j, recent, feats);
    const base = human.slice(0, s0 + SEGMENT + 1);
    base.set(ref.keys.subarray(j + 1, j + 1 + SEGMENT), s0);
    const available = diffOps(base, human, s0, s0 + SEGMENT);
    if (!available.length) { counts.no_edits += 1; continue; }
    for (let i = 0; i < samples; i++) {
      const pool = available.slice();
      const count = Math.min(pool.length, 1 + poisson(random, 1));
      const ops = Array.from({ length: count }, () => pool.splice(Math.floor(random() * pool.length), 1)[0]);
      ops.forEach((op) => { counts[`op_${op.split(":")[0]}`] += 1; });
      addRow(ops, s0, 1, entry.position);
      counts.positives += 1;
      addRow(editWindow(random, base.slice(), s0, s0 + SEGMENT), s0, 0, entry.position);
    }
  }
  if (!car.hasFinished || car.frames !== entry.frames) throw new Error(`run ${entry.position} finished at ${car.frames}`);
  sim.deleteCar(car);
  counts.runs += 1;
}
mkdirSync(dirname(values.out), { recursive: true });
const flat = new Float32Array(rows.length * ROW);
rows.forEach((r, i) => flat.set(r, i * ROW));
writeFileSync(`${values.out}.bin`, Buffer.from(flat.buffer));
writeFileSync(`${values.out}.json`, JSON.stringify({ schema: "polybot.phase4-sft-dataset.v1", input_size: INPUT_SIZE, row_size: ROW,
  rows: rows.length, stride, samples, max_offline_m: maxOffline, seed: Number(values.seed), counts }, null, 2));
console.log(JSON.stringify(counts));
