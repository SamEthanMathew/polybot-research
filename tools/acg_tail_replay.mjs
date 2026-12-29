// Independent of the reconstruction and search loops. Only read from private stdin.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { environment } from "./polysim/acg_penalty.mjs";
import { CONTROLS } from "./polysim/transcript.mjs";

const start = performance.now(), cpu = process.cpuUsage();
const {name, expected, cutoff} = JSON.parse(readFileSync(0,"utf8"));
const {sim,track,keys,frames:T} = await environment(name);
const hash = bytes => createHash("sha256").update(bytes).digest("hex");
function cp(buffer) {
  const value = new DataView(buffer);
  return value.getUint16(value.getUint8(11)&2 ? 15 : 12,true);
}

function replay(bytes, cut) {
  const car = sim.createCar(track), crossings = [];
  for (const key of bytes) {
    assert(!car.hasFinished,"first finish preceded declared endpoint");
    const state = sim.step(car,CONTROLS[key]);
    const next = cp(state);
    assert(next >= crossings.length);
    while (crossings.length < next) crossings.push(car.frames);
    if (cut && car.frames === cut.frame) {
      assert(!car.hasFinished && !cut.finished && car.frames === T+300);
      assert.equal(hash(new Uint8Array(state)),cut.state_sha256);
      assert.equal(next,cut.checkpoint);
    }
  }
  const end = {frame:car.frames,finished:car.hasFinished,checkpoint:crossings.length,
    state_sha256:hash(new Uint8Array(car.state)),input_sha256:hash(bytes)};
  sim.deleteCar(car);
  return {end,crossings};
}

const source = replay(keys.subarray(0,T));
assert(source.end.finished && source.end.frame === T);
const {recording,...target} = expected;
const next = sim.recordingControls(recording);
const bytes = new Uint8Array(target.frame);
for (let i=0; i<bytes.length; ++i) {
  const c = next.getControls(i);
  assert(!c.reset);
  bytes[i] = (c.up ? 1 : 0) | (c.right ? 2 : 0) | (c.down ? 4 : 0) | (c.left ? 8 : 0);
}
next.dispose?.();
const endpoint = replay(bytes,cutoff);
assert.deepEqual(endpoint.end,target);
if (cutoff) {
  assert(bytes.length > T+300 && bytes.length <= T+2000);
  assert.equal(hash(bytes.subarray(0,T+300)),cutoff.input_sha256);
} else assert(bytes.length <= T+300);
assert(endpoint.crossings.length <= source.crossings.length);
const violations = [];
for (const [i,t] of endpoint.crossings.entries()) {
  const limit = source.crossings[i]+2000;
  if (t > limit) violations.push({checkpoint:i, frame:t, limit});
}
if (target.finished) {
  assert.equal(endpoint.crossings.length,source.crossings.length);
  assert.equal(sim.verify(track,recording,target.frame),true);
} else assert.equal(bytes.length,T+(cutoff ? 2000 : 300));
const consumed = process.cpuUsage(cpu);
console.log(JSON.stringify({end:endpoint.end,reference_crossings:source.crossings,crossings:endpoint.crossings,
  strict_violations:violations, cutoff_sha256:cutoff ? hash(bytes.subarray(0,T+300)) : null,
  verification_steps:T+bytes.length, game_verified:target.finished || null, verifier_calls:Number(target.finished),
  cpu_us:consumed.user+consumed.system, worker_ms:Math.round(performance.now()-start)}));
