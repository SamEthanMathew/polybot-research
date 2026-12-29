// Fresh cars only. Input is private. Output contains digests and numerical
// diagnostics only. The Python coordinator removes the per-slot details.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {advance, environmentClock, handoff, openJob, poolData, rollout} from "./acg_slot_replay_core.mjs";

const clock = environmentClock();
const request = JSON.parse(readFileSync(0,"utf8"));
assert.equal(request.cutoff, "legacy");
const job = await openJob(request);
// A future refactor cannot silently introduce a save/restore in this phase.
job.sim.snapshot = job.sim.restore = () => { throw new Error("unexpected state operation"); };
const slots = [], segments = [];
let start, prefixSteps = 0, forecast = 0, direct = 0;
for (let index = 0; index < 129; index++) {
  const car = job.create();
  const measured = handoff(job,car);
  if (index === 0) start = measured;
  else assert.deepEqual(measured,start);
  prefixSteps += car.frames;
  if (measured.initial.late) {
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
  const car = job.create();
  assert.deepEqual(handoff(job,car),start);
  advance(job,car,job.stop+1000,t => chosen[t-job.stop],false);
  assert(!car.hasFinished && car.frames === job.stop+1000);
  commitment = car.frames-job.stop;
  direct = car.frames;
  job.dispose(car);
}
const ticks = job.ticks;
assert.equal(ticks,job.ref.t+prefixSteps+forecast+direct);
console.log(JSON.stringify({info:job.info, start, slots, pool, final_draws:job.draws,
  prefix_steps:prefixSteps, rollout_steps:forecast, direct_steps:direct, ticks,
  original_first_charge:forecast+commitment, ...clock()}));
