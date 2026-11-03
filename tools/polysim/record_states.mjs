// Replay leaderboard recordings headless and write the full decoded car state
// for every 1 ms tick (Phase 1 data). One float32 row per tick; columns are
// listed in COLUMNS and written to columns.json beside the data.
//
// Usage: node tools/polysim/record_states.mjs --export runs/leaderboard/summer-5-top50.json \
//          --track summer-5 --out runs/research/summer-5/states

import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { parseArgs } from "node:util";
import { loadMessage, loadSim } from "./polysim.mjs";

const WHEELS = ["fl", "fr", "rl", "rr"]; // order as reported by the physics (see docs/research/phase1-mechanics.md)
export const COLUMNS = [
  "frame", "speed_kmh", "started", "finished", "can_respawn", "next_checkpoint",
  "px", "py", "pz", "qx", "qy", "qz", "qw",
  "impulse_count", "impulse0", "impulse1", "impulse2", "impulse3",
  ...WHEELS.map((w) => `contact_${w}`),
  ...WHEELS.flatMap((w) => [0, 1, 2, 3, 4, 5].map((k) => `contactpt_${w}_${k}`)),
  ...WHEELS.map((w) => `susp_len_${w}`), ...WHEELS.map((w) => `susp_vel_${w}`),
  ...WHEELS.map((w) => `wheel_rot_${w}`), ...WHEELS.map((w) => `skid_${w}`),
  "steering", "key_up", "key_right", "key_down", "key_left", "key_reset", "brake_light",
];

/** Decode the 227-byte state record into one row (same layout as the bridge's decodeState). */
export function decodeRow(state, row) {
  const bytes = new Uint8Array(state);
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  row.fill(Number.NaN);
  let o = 4;
  row[0] = bytes[o] | (bytes[o + 1] << 8) | (bytes[o + 2] << 16); o += 3;
  row[1] = view.getFloat32(o, true); o += 4;
  const flags = bytes[o]; o += 1;
  row[2] = flags & 1 ? 1 : 0; row[3] = flags & 2 ? 1 : 0; row[4] = flags & 4 ? 1 : 0;
  const contacts = [8, 16, 32, 64].map((mask) => Boolean(flags & mask));
  if (flags & 2) o += 3; // finish frames (equal to frame on the finishing tick)
  row[5] = view.getUint16(o, true); o += 2;
  for (let k = 0; k < 3; k++) row[6 + k] = view.getFloat32(o + 4 * k, true);
  o += 12;
  for (let k = 0; k < 4; k++) row[9 + k] = view.getFloat32(o + 4 * k, true);
  o += 16;
  const impulses = view.getUint8(o); o += 1;
  row[13] = impulses;
  for (let k = 0; k < 4; k++) row[14 + k] = 0;
  for (let k = 0; k < impulses; k++) { row[14 + k] = view.getFloat32(o, true); o += 4; }
  for (let w = 0; w < 4; w++) {
    row[18 + w] = contacts[w] ? 1 : 0;
    if (contacts[w]) {
      for (let k = 0; k < 6; k++) row[22 + 6 * w + k] = view.getFloat32(o + 4 * k, true);
      o += 24;
    }
  }
  for (let f = 0; f < 16; f++) { row[46 + f] = view.getFloat32(o, true); o += 4; }
  row[62] = view.getFloat32(o, true); o += 4;
  const control = view.getUint8(o);
  [1, 2, 4, 8, 16, 32].forEach((mask, k) => { row[63 + k] = control & mask ? 1 : 0; });
  return row;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const { values } = parseArgs({ options: {
    export: { type: "string" }, track: { type: "string", default: "summer-5" },
    version: { type: "string", default: "0.6.3" }, cache: { type: "string", default: ".cache/polytrack" },
    out: { type: "string", default: "runs/research/summer-5/states" },
  } });
  const dir = join(values.cache, values.version);
  const sim = await loadSim(dir);
  sim.init(loadMessage(join(dir, "init.json")));
  const track = loadMessage(join(dir, "tracks", `${values.track}.json`));
  const exported = JSON.parse(readFileSync(values.export, "utf8"));
  mkdirSync(values.out, { recursive: true });
  const index = [];
  for (const entry of exported.entries.filter((item) => item.recording)) {
    const car = sim.createCar(track);
    const controls = sim.recordingControls(entry.recording);
    const data = new Float32Array((entry.frames + 1) * COLUMNS.length);
    const row = new Float64Array(COLUMNS.length);
    while (!car.hasFinished && car.frames < entry.frames + 1000) {
      decodeRow(sim.step(car, controls.getControls(car.frames)), row);
      data.set(row, (car.frames - 1) * COLUMNS.length);
    }
    sim.deleteCar(car);
    if (car.frames !== entry.frames) throw new Error(`#${entry.position}: finished at ${car.frames}, expected ${entry.frames}`);
    const file = `${String(entry.position).padStart(3, "0")}-${entry.id}.f32`;
    writeFileSync(join(values.out, file), Buffer.from(data.buffer, 0, car.frames * COLUMNS.length * 4));
    index.push({ position: entry.position, id: entry.id, frames: entry.frames, file, rows: car.frames });
    process.stdout.write(`#${entry.position} `);
  }
  writeFileSync(join(values.out, "columns.json"), JSON.stringify({ columns: COLUMNS, dtype: "float32",
    tick_s: 0.001, note: "row i is the state after tick i+1; wheel order fl, fr, rl, rr assumed", runs: index }, null, 2));
  console.log(`\nwrote ${index.length} runs to ${values.out}`);
}
