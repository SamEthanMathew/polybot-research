// H1 causal test: what do keys do while airborne?
//
// For every airborne phase of a reference lap, restore the take-off savestate,
// hold one key combination for the whole flight (from take-off until any wheel
// touches down), then resume the lap's recorded inputs at the same frame
// numbers. Measures angular response in the air, landing attitude and speed,
// time to the next checkpoint, and whether and when the lap finishes.
//
// Usage: node tools/polysim/air_control.mjs --export runs/leaderboard/summer-5-top50.json \
//          --track summer-5 --run 1 --out runs/research/summer-5/phase1/air_control.json

import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { parseArgs } from "node:util";
import { loadMessage, loadSim } from "./polysim.mjs";
import { COLUMNS, decodeRow } from "./record_states.mjs";

const C = Object.fromEntries(COLUMNS.map((name, index) => [name, index]));
const K = (up, right, down, left) => ({ up, right, down, left, reset: false });
const VARIANTS = {
  none: K(false, false, false, false),
  up: K(true, false, false, false),
  down: K(false, false, true, false),
  up_down: K(true, false, true, false),
  left: K(false, false, false, true),
  right: K(false, true, false, false),
  left_right: K(false, true, false, true),
  up_left: K(true, false, false, true),
  up_down_left: K(true, false, true, true),
};

function attitude(row) {
  const [x, y, z, w] = [row[C.qx], row[C.qy], row[C.qz], row[C.qw]];
  const n = Math.hypot(x, y, z, w);
  const [qx, qy, qz, qw] = [x / n, y / n, z / n, w / n];
  // y-components of the rotated forward (0,0,1) and left (1,0,0) axes.
  const fwdY = 2 * (qy * qz - qw * qx);
  const leftY = 2 * (qx * qy + qw * qz);
  const fwdX = 2 * (qx * qz + qw * qy);
  const fwdZ = 1 - 2 * (qx * qx + qy * qy);
  return { pitch: Math.asin(Math.max(-1, Math.min(1, fwdY))) * 180 / Math.PI,
    roll: Math.asin(Math.max(-1, Math.min(1, leftY))) * 180 / Math.PI,
    heading: Math.atan2(fwdX, fwdZ) * 180 / Math.PI };
}

const contacts = (row) => row[C.contact_fl] + row[C.contact_fr] + row[C.contact_rl] + row[C.contact_rr];

const { values } = parseArgs({ options: {
  export: { type: "string" }, track: { type: "string", default: "summer-5" }, run: { type: "string", default: "1" },
  version: { type: "string", default: "0.6.3" }, cache: { type: "string", default: ".cache/polytrack" },
  out: { type: "string", default: "runs/research/summer-5/phase1/air_control.json" },
} });
const dir = join(values.cache, values.version);
const sim = await loadSim(dir);
sim.init(loadMessage(join(dir, "init.json")));
const track = loadMessage(join(dir, "tracks", `${values.track}.json`));
const entry = JSON.parse(readFileSync(values.export, "utf8")).entries.find((e) => e.position === Number(values.run));
const recorded = sim.recordingControls(entry.recording);
const row = new Float64Array(COLUMNS.length);

// Pass 1: find airborne phases (>= 100 ms) in the recorded lap.
const car = sim.createCar(track);
const phases = [];
let start = null;
while (!car.hasFinished) {
  decodeRow(sim.step(car, recorded.getControls(car.frames)), row);
  const air = contacts(row) === 0;
  if (air && start === null) start = car.frames - 1;
  if (!air && start !== null) {
    if (car.frames - 1 - start >= 100) phases.push({ takeoff_frame: start, recorded_landing_frame: car.frames - 1 });
    start = null;
  }
}
sim.deleteCar(car);

const results = [];
for (const phase of phases) {
  // Savestate at take-off (state before the first airborne tick is applied).
  const base = sim.createCar(track);
  while (base.frames < phase.takeoff_frame) sim.step(base, recorded.getControls(base.frames));
  const save = sim.snapshot(base);
  const variants = {};
  for (const [name, keys] of Object.entries({ recorded: null, ...VARIANTS })) {
    sim.restore(save, base);
    const trace = [];
    let landed = null;
    let landSpeed = null;
    let nextCp = null;
    let cpFrame = null;
    let speedBefore = null;
    while (!base.hasFinished && base.frames < phase.takeoff_frame + 20000) {
      const inAir = landed === null;
      const controls = inAir && keys ? keys : recorded.getControls(base.frames);
      decodeRow(sim.step(base, controls), row);
      const frame = base.frames - 1;
      if (nextCp === null) nextCp = row[C.next_checkpoint];
      if (inAir) {
        const att = attitude(row);
        if (frame - phase.takeoff_frame < 2000) trace.push([frame - phase.takeoff_frame, att.pitch, att.roll, att.heading]);
        speedBefore = row[C.speed_kmh];
        if (frame > phase.takeoff_frame + 5 && contacts(row) > 0) {
          landed = { frame, ...attitude(row), wheels: ["fl", "fr", "rl", "rr"].filter((w) => row[C[`contact_${w}`]]).join(""),
            speed_before_kmh: speedBefore };
        }
      } else if (landSpeed === null && frame >= landed.frame + 50) {
        landSpeed = row[C.speed_kmh];
      }
      if (cpFrame === null && row[C.next_checkpoint] > nextCp) cpFrame = frame;
      if (cpFrame !== null && landSpeed !== null && !values.full) break;
    }
    // Continue to the finish with recorded inputs to get the lap outcome.
    while (!base.hasFinished && base.frames < entry.frames + 5000) sim.step(base, recorded.getControls(base.frames));
    const rate = (k) => {
      // Mean angular rate (deg/s) over the first 200 ms of flight.
      const a = trace[0];
      const b = trace[Math.min(trace.length - 1, 200)];
      return a && b && b[0] > a[0] ? ((b[k] - a[k]) / (b[0] - a[0])) * 1000 : null;
    };
    variants[name] = {
      air_ms: landed ? landed.frame - phase.takeoff_frame : null,
      landing_pitch_deg: landed?.pitch ?? null, landing_roll_deg: landed?.roll ?? null,
      landing_wheels: landed?.wheels ?? null, speed_before_land_kmh: landed?.speed_before_kmh ?? null,
      speed_50ms_after_land_kmh: landSpeed,
      pitch_rate_first200ms_deg_s: rate(1), roll_rate_first200ms_deg_s: rate(2), yaw_rate_first200ms_deg_s: rate(3),
      next_checkpoint_frame: cpFrame, finished: base.hasFinished, finish_frame: base.hasFinished ? base.frames : null,
      pitch_trace_every_50ms: trace.filter((p) => p[0] % 50 === 0).map((p) => [p[0], +p[1].toFixed(2), +p[2].toFixed(2)]),
    };
  }
  sim.deleteCar(base);
  const ref = variants.recorded;
  for (const v of Object.values(variants)) {
    v.checkpoint_delta_ms = v.next_checkpoint_frame !== null && ref.next_checkpoint_frame !== null
      ? v.next_checkpoint_frame - ref.next_checkpoint_frame : null;
    v.finish_delta_ms = v.finish_frame !== null && ref.finish_frame !== null ? v.finish_frame - ref.finish_frame : null;
  }
  results.push({ ...phase, variants });
  console.log(`take-off ${phase.takeoff_frame} ms (recorded flight ${phase.recorded_landing_frame - phase.takeoff_frame} ms)`);
  for (const [name, v] of Object.entries(variants)) {
    console.log(`  ${name.padEnd(13)} pitch ${String(v.pitch_rate_first200ms_deg_s?.toFixed(1)).padStart(7)} deg/s  ` +
      `roll ${String(v.roll_rate_first200ms_deg_s?.toFixed(1)).padStart(7)} deg/s  air ${v.air_ms} ms  ` +
      `land pitch ${v.landing_pitch_deg?.toFixed(1)}  speed ${v.speed_before_land_kmh?.toFixed(0)}→${v.speed_50ms_after_land_kmh?.toFixed(0)}  ` +
      `cp Δ ${v.checkpoint_delta_ms} ms  finish ${v.finished ? `Δ ${v.finish_delta_ms} ms` : "DNF"}`);
  }
}
mkdirSync(dirname(values.out), { recursive: true });
writeFileSync(values.out, JSON.stringify({ run: entry.position, lap_frames: entry.frames, phases: results }, null, 2));

// Down-duration sweep (up held throughout the flight). Outcome is measured at a
// fixed time, 500 ms after the recorded landing, as progress along the recorded
// lap's direction of travel at that moment (metres; positive = ahead of the
// recording), which avoids the chaotic full-lap outcome.
const sweep = [];
for (const phase of phases) {
  const base = sim.createCar(track);
  while (base.frames < phase.takeoff_frame) sim.step(base, recorded.getControls(base.frames));
  const save = sim.snapshot(base);
  const evalFrame = phase.recorded_landing_frame + 500;
  const runVariant = (downMs, recordedInAir) => {
    sim.restore(save, base);
    let landed = null;
    let before = null;
    let after = null;
    let pos = null;
    while (base.frames <= evalFrame) {
      const air = landed === null;
      const controls = air && !recordedInAir
        ? { up: true, right: false, left: false, reset: false, down: base.frames - phase.takeoff_frame < downMs }
        : recorded.getControls(base.frames);
      decodeRow(sim.step(base, controls), row);
      const frame = base.frames - 1;
      if (air) {
        before = row[C.speed_kmh];
        if (frame > phase.takeoff_frame + 5 && contacts(row) > 0) landed = { frame, ...attitude(row) };
      } else if (after === null && frame >= landed.frame + 50) after = row[C.speed_kmh];
      if (frame === evalFrame) pos = [row[C.px], row[C.py], row[C.pz]];
    }
    return { landed, before, after, pos, speed_eval_kmh: row[C.speed_kmh] };
  };
  const ref = runVariant(0, true);
  // Direction of travel of the recording at the evaluation frame.
  const next = (() => {
    sim.restore(save, base);
    while (base.frames <= evalFrame + 20) decodeRow(sim.step(base, recorded.getControls(base.frames)), row);
    return [row[C.px], row[C.py], row[C.pz]];
  })();
  const dir = next.map((v, i) => v - ref.pos[i]);
  const norm = Math.hypot(...dir);
  const ahead = (p) => p.reduce((s, v, i) => s + (v - ref.pos[i]) * dir[i] / norm, 0);
  const flight = phase.recorded_landing_frame - phase.takeoff_frame;
  const rows = [];
  for (let downMs = 0; downMs <= flight + 50; downMs += 50) {
    const v = runVariant(downMs, false);
    rows.push({ down_ms: downMs, air_ms: v.landed ? v.landed.frame - phase.takeoff_frame : null,
      landing_pitch_deg: v.landed?.pitch ?? null, speed_before_kmh: v.before, speed_50ms_after_kmh: v.after,
      landing_efficiency: v.after && v.before ? v.after / v.before : null,
      progress_vs_recorded_m: ahead(v.pos), speed_at_eval_kmh: v.speed_eval_kmh });
  }
  sim.deleteCar(base);
  const best = rows.reduce((a, b) => (b.progress_vs_recorded_m > a.progress_vs_recorded_m ? b : a));
  sweep.push({ takeoff_frame: phase.takeoff_frame, recorded: { landing_pitch_deg: ref.landed?.pitch,
    landing_efficiency: ref.after / ref.before, speed_at_eval_kmh: ref.speed_eval_kmh }, rows, best });
  console.log(`sweep take-off ${phase.takeoff_frame}: recorded land pitch ${ref.landed?.pitch.toFixed(1)}, ` +
    `eff ${(ref.after / ref.before).toFixed(3)}; best down ${best.down_ms} ms → pitch ${best.landing_pitch_deg?.toFixed(1)}, ` +
    `eff ${best.landing_efficiency?.toFixed(3)}, progress ${best.progress_vs_recorded_m.toFixed(2)} m vs recorded`);
  for (const r of rows.filter((_, i) => i % 3 === 0)) {
    console.log(`   down ${String(r.down_ms).padStart(5)}  pitch ${r.landing_pitch_deg?.toFixed(1).padStart(6)}  ` +
      `eff ${r.landing_efficiency?.toFixed(3)}  progress ${r.progress_vs_recorded_m.toFixed(2)} m`);
  }
}
writeFileSync(values.out.replace(/\.json$/, "_sweep.json"), JSON.stringify({ run: entry.position, sweep }, null, 2));
