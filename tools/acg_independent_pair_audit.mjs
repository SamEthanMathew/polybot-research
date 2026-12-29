// Fresh-process validation and eligibility accounting; private inputs on stdin.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { check, environment, sha } from "./acg_independent_pair.mjs";
import { stateHeading, statePosition } from "./polysim/repair.mjs";
import { CONTROLS, fromRecording, tracePositions } from "./polysim/transcript.mjs";

const name = process.argv[2];
assert(["desert-3", "winter-1"].includes(name));
const rows = JSON.parse(readFileSync(0, "utf8"));
assert.equal(rows.length, 2);
const standard = rows.find(r => r.scheme === "standard"), once = rows.find(r => r.scheme === "once");
assert(standard && once);
assert.equal(standard.track, name);
assert.equal(once.track, name);
assert.equal(standard.stream, once.stream);
assert.equal(standard.first_split, once.first_split);
assert.equal(standard.prefix_sha256, once.prefix_sha256);
const split = standard.first_split;
const shared = split === null ? Math.min(standard.decisions.length, once.decisions.length) : split / 1000 + 1;
assert.deepEqual(standard.decisions.slice(0, shared), once.decisions.slice(0, shared));
for (let i = 0; i < Math.min(standard.decisions.length, once.decisions.length); i++)
  assert.equal(standard.decisions[i].draws, once.decisions[i].draws);
const { sim, track, keys, frames } = await environment(name);
const reference = tracePositions(sim, track, keys, frames);
assert(reference.finished);
const decoded = {}, checks = {};
for (const row of rows) {
  if (row.finish_ms === null) {
    assert(!row.verified && !("recording" in row));
    checks[row.scheme] = {finish:false, strict_violations:null};
    continue;
  }
  assert(row.verified && row.finish_ms <= frames + 300);
  const input = fromRecording(sim, row.recording, row.finish_ms, 0);
  assert.equal(sha(input), row.input_sha256);
  assert.equal(check(sim, track, input, row.finish_ms).input_sha256, row.input_sha256);
  const trace = tracePositions(sim, track, input, row.finish_ms);
  assert(trace.finished && trace.crossings.length === reference.crossings.length);
  const violations = trace.crossings.map((frame, i) => ({checkpoint:i, frame,
    limit:reference.crossings[i] + 2000})).filter(x => x.frame > x.limit);
  decoded[row.scheme] = input;
  checks[row.scheme] = {finish:true, crossings:trace.crossings, strict_violations:violations};
}
const reasons = [];
if (!standard.verified) reasons.push("standard_no_finish");
if (!once.verified) reasons.push("once_no_finish");
if (split === null) reasons.push("no_disagreement");
else if (![0, 1000].includes(split)) reasons.push("unsupported_split");
for (const arm of ["standard", "once"])
  if (checks[arm].strict_violations?.length) reasons.push(`${arm}_late_checkpoint`);
let pair = null;
if (decoded.standard && decoded.once && split !== null && [0, 1000].includes(split)) {
  const b = split + 1000, a = decoded.standard, c = decoded.once;
  const distinctPrefix = Buffer.compare(a.subarray(0,b), c.subarray(0,b)) !== 0;
  if (!distinctPrefix) reasons.push("identical_prefix");
  if (!(a.length > b + 8000 && c.length > b + 8000)) reasons.push("insufficient_future");
  else {
    const differs = h => Buffer.compare(a.subarray(b,b+h), c.subarray(b,b+h)) !== 0;
    if (!differs(3000)) reasons.push("identical_3s_window");
    if (!differs(8000)) reasons.push("identical_8s_window");
  }
  const cars = [sim.createCar(track), sim.createCar(track)];
  for (let f=0; f<b; f++) for (let i=0; i<2; i++) {
    assert(!cars[i].hasFinished);
    sim.step(cars[i], CONTROLS[(i ? c : a)[f]]);
  }
  const [x,y] = cars.map(car => car.state);
  const p = statePosition(y);
  const distance_m = Math.hypot(...statePosition(x).map((z,i) => z-p[i]));
  const heading_deg = Math.abs(((stateHeading(x)-stateHeading(y)+540)%360)-180);
  for (const car of cars) sim.deleteCar(car);
  if (distance_m > 2 || heading_deg > 30) reasons.push("outside_proximity_gate");
  pair = {b, distance_m, heading_deg, standard_prefix_sha256:sha(a.subarray(0,b)),
    once_prefix_sha256:sha(c.subarray(0,b))};
}
console.log(JSON.stringify({track:name, split, reference_crossings:reference.crossings, checks,
  eligible:reasons.length === 0, exclusion_reasons:reasons, pair}));
