// Restart after the allocation-length diagnostic. Same first-decision search
// and independent fresh-car method. Compare the full variable-length record.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {advance, environmentClock, handoff, hash, openJob, poolData, rollout} from "./acg_slot_replay_core.mjs";
import {recordBody} from "./acg_slot_replay_payload.mjs";

const clock = environmentClock();
const request = JSON.parse(readFileSync(0,"utf8"));
assert.equal(request.cutoff, "legacy");
const job = await openJob(request);
job.sim.snapshot = job.sim.restore = () => { throw new Error("unexpected state operation"); };
const slots = [], segments = [];
let start, firstBody, prefixSteps = 0, forecast = 0, direct = 0;
let differentPadding = 0, repeated = 0;
function newlyStarted() {
  const car = job.create();
  const measured = handoff(job,car);
  const used = recordBody(car);
  if (!start) {
    start = measured;
    firstBody = used.slice();
  } else {
    assert.equal(Buffer.compare(firstBody,used), 0, "handoff differs within the serialized fields");
    repeated++;
    if (measured.body_sha256 !== start.body_sha256) differentPadding++;
    for (const field of ["initial","release","crossings"]) assert.deepEqual(measured[field],start[field]);
  }
  return car;
}
for (let index = 0; index < 129; index++) {
  const car = newlyStarted();
  prefixSteps += car.frames;
  if (start.initial.late) {
    assert.equal(index,0);
    job.dispose(car);
    break;
  }
  const {slot,segment} = rollout(job,car,index,job.stop+1000,job.stop+4000,segments[0]);
  forecast += car.frames-job.stop;
  slots.push(slot);
  segments.push(segment);
  job.dispose(car);
}
const pool = slots.length ? poolData(slots,segments) : null;
let commitment = 0;
if (pool && pool.winner >= 0) {
  const chosen = segments[pool.winner];
  const car = newlyStarted();
  advance(job,car,job.stop+1000,t => chosen[t-job.stop],false);
  assert(!car.hasFinished && car.frames === job.stop+1000);
  commitment = car.frames-job.stop;
  direct = car.frames;
  job.dispose(car);
}
const ticks = job.ticks;
assert.equal(ticks,job.ref.t+prefixSteps+forecast+direct);
const state_check = {repeated, different_padding:differentPadding, payload_sha256:hash(firstBody)};
console.log(JSON.stringify({info:job.info, start, slots, pool, final_draws:job.draws,
  prefix_steps:prefixSteps, rollout_steps:forecast, direct_steps:direct, ticks, state_check,
  original_first_charge:forecast+commitment, ...clock()}));
