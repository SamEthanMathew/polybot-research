// Verify eligibility and run all four full combinations for a qualifying pair.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {check, environment, meter, sha} from "./polysim/acg_penalty.mjs";
import {drive, stateCheckpoint, stateHeading, statePosition} from "./polysim/repair.mjs";
import {fromRecording} from "./polysim/transcript.mjs";

const {track:name, replicate, arms} = JSON.parse(readFileSync(0,"utf8"));
const names = ["standard","once"];
const {sim, track, keys:source, frames:T} = await environment(name);
const start = performance.now(), cpu = process.cpuUsage(), counter = meter(sim);
const base = arms.standard.row;
const split = base.first_split;
const b = split === null ? null : split + 1000;
const reasons = [], full = [], tapes = {};
for (const arm of names) {
  const {row, verification} = arms[arm];
  assert.equal(row.track, name);
  assert.equal(row.arm, arm);
  assert.equal(row.replicate, replicate);
  assert.equal(row.base_ms, T);
  assert.equal(row.source_sha256, sha(source.subarray(0,T)));
  assert.equal(row.stream, base.stream);
  assert.equal(row.first_split, split);
  assert.equal(row.prefix_sha256, base.prefix_sha256);
  if (row.finish_ms === null) {
    reasons.push(arm + "_no_finish");
    continue;
  }
  assert(row.verified && verification.fresh_process_verified);
  if (verification.strict_violations.length > 0) reasons.push(arm + "_late_crossing");
  const decoded = fromRecording(sim,row.recording,row.finish_ms,60000-row.finish_ms);
  assert.equal(row.input_sha256,sha(decoded.subarray(0,row.finish_ms)));
  tapes[arm] = decoded;
  if (b !== null && row.finish_ms <= b+8000) reasons.push(arm + "_insufficient_tape");
}
if (split === null) reasons.push("no_disagreement");
let geometry = null;
if (reasons.length === 0) {
  const A = tapes.standard, B = tapes.once;
  assert.equal(sha(A.subarray(0,split)),sha(B.subarray(0,split)));
  assert.notEqual(sha(A.subarray(0,b)),sha(B.subarray(0,b)));
  const states = {}, cut = {}, windows = {};
  for (const arm of names) {
    const tape = tapes[arm];
    const car = counter.createCar(track), applied = source.slice();
    drive(counter,car,f=>tape[f],applied,b);
    assert(!car.hasFinished && car.frames === b);
    states[arm] = {pos:statePosition(car.state), heading:stateHeading(car.state)};
    cut[arm] = {prefix_sha256:sha(tape.subarray(0,b)), checkpoint:stateCheckpoint(car.state),
      position_sha256:sha(new Uint8Array(states[arm].pos.buffer)),
      state_sha256:sha(new Uint8Array(car.state)), matches_source:sha(tape.subarray(0,b)) === sha(source.subarray(0,b))};
    counter.deleteCar(car);
  }
  const a = states.standard, c = states.once;
  const distance_m = Math.hypot(...a.pos.map((v,i)=>v-c.pos[i]));
  const heading_deg = Math.abs(((a.heading-c.heading+540)%360)-180);
  for (const h of [3000,8000]) {
    windows[h] = {standard:sha(A.subarray(b,b+h)), once:sha(B.subarray(b,b+h)),
      source:sha(source.subarray(b,b+h)), differing_ticks:A.subarray(b,b+h).reduce((n,k,i)=>n+(k!==B[b+i]),0)};
  }
  geometry = {distance_m, heading_deg, cut, windows, source_prefix_sha256:sha(source.subarray(0,b)),
    prefix_differing_ticks:A.subarray(0,b).reduce((n,k,i)=>n+(k!==B[i]),0)};
  for (const receiver of names) for (const donor of names) {
    const own = receiver === donor, original = arms[receiver].row;
    const inputs = tapes[donor].slice(), applied = source.slice();
    inputs.set(tapes[receiver].subarray(0,b));
    const car = counter.createCar(track);
    drive(counter,car,f=>inputs[f],applied,T+2000);
    const frames = car.frames, finish = car.hasFinished ? frames : null;
    assert(frames === T+2000 || finish !== null);
    assert.deepEqual(applied.subarray(0,frames),inputs.subarray(0,frames));
    const end = Math.min(original.finish_ms,frames);
    const first = inputs.subarray(b,end).findIndex((k,i)=>k !== tapes[receiver][b+i]);
    const row = {track:name, replicate, base_ms:T, receiver, donor, b, end_frame:frames,
      lock_sha256:sha(inputs.subarray(b,T+2000)), first_difference_ms:first < 0 ? null : first,
      finish_ms:finish, terminal:finish === null ? "limit" : "finish", input_sha256:null, verified:null};
    counter.deleteCar(car);
    if (finish !== null) Object.assign(row,check(sim,track,applied,finish),{verified:true});
    if (own) {
      assert.equal(finish,original.finish_ms);
      assert.equal(row.input_sha256,original.input_sha256);
      assert.equal(row.first_difference_ms,null);
    }
    full.push(row);
  }
}
const usage = process.cpuUsage(cpu);
const cut_ticks = geometry ? 2*b : 0;
assert.equal(counter.ticks,cut_ticks+full.reduce((n,r)=>n+r.end_frame,0));
console.log(JSON.stringify({track:name,replicate,base_ms:T,stream:base.stream,b,eligible:reasons.length===0,
  exclusion_reasons:reasons, geometry, full, cut_ticks, ticks:counter.ticks, cpu_us:usage.user+usage.system,
  wall_ms:Math.round(performance.now()-start)}));
