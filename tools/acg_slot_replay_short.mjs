// Input is a source pair and design only. No original decisions or outcomes.
// Full numerical score and digest vectors go to restricted storage.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {rng} from "./polysim/edits.mjs";
import {pulseWindow} from "./polysim/pulse.mjs";
import {advance, environmentClock, handoff, hash, openJob, poolData, rollout} from "./acg_slot_replay_core.mjs";
import {recordBody, recordHash} from "./acg_slot_replay_payload.mjs";

const clock = environmentClock();
const request = JSON.parse(readFileSync(0,"utf8"));
const job = await openJob(request);
const car = job.create();
const start = handoff(job,car);
const rawHandoff = hash(new Uint8Array(car.state));
const releaseBody = recordBody(car).slice();
const early = job.guard && start.initial.late;
const applied = new Uint8Array(job.limit);
applied.set(job.prefix);
const committed = [], path = [], summaries = [], vectors = [];
let last = null;

// The short planner uses identical endpoints for scoring and commitment.
// Compare the simulated winning endpoint with the unguarded chosen action.
while (!early && !car.hasFinished && car.frames < job.limit) {
  const a = car.frames;
  const end = Math.min(job.limit, a+1000);
  const before = job.ticks;
  const snapshot = job.sim.snapshot(car);
  const beforeDraws = job.draws;
  const beforeBody = recordBody(car).slice();
  const beforeCrossings = committed.slice();
  const slots = [], segments = [];
  for (let i=0; i<129; i++) {
    job.sim.restore(snapshot,car);
    const {slot,segment} = rollout(job,car,i,end,end,segments[0]);
    slot.body_sha256 = recordHash(car);
    slots.push(slot);
    segments.push(segment);
  }
  const summary = poolData(slots,segments);
  const index = summary.winner;
  last = {a,end,beforeDraws,beforeBody,beforeCrossings,slots,summary};
  job.sim.restore(snapshot,car);
  if (index >= 0) {
    const selected = slots[index];
    const part = segments[index];
    applied.set(part,a);
    const events = advance(job,car,end,t => part[t-a],false);
    assert.deepEqual(events,selected.crossings);
    assert.equal(car.frames,selected.at);
    assert.equal(car.hasFinished,selected.finish);
    assert.equal(recordHash(car),selected.body_sha256);
    committed.push(...events);
  }
  summaries.push(summary);
  vectors.push(slots);
  path.push({a, steps:job.ticks-before, draws:job.draws, index, finite:summary.finite,
    expired_at_horizon:summary.endpoint_expiries,
    finite_expired:slots.filter(v => v.endpoint_expiry && v.score !== null).length});
  if (index < 0) break;
}
const finish = car.hasFinished ? car.frames : null;
const frame = car.frames;
const finalBody = recordBody(car).slice();
const terminal = early ? "deadline" : finish !== null ? "finish" :
  path.at(-1).index < 0 ? "no_candidate" : "limit";
if (terminal === "limit") assert.equal(frame,job.limit);
const finalPool = terminal === "no_candidate"
  ? last.slots.map(v => ({index:v.index, frame:v.at, cp:v.cp, deadline:v.cutoff})) : null;
const searchTicks = job.ticks;
assert.equal(searchTicks,job.ref.t+start.initial.at+path.reduce((a,d) => a+d.steps,0));
job.dispose(car);
job.sim.restore = job.sim.snapshot = () => { throw new Error("unexpected state operation in direct replay"); };

function fromZero(end, expected, crossings) {
  const direct = job.create();
  const seen = handoff(job,direct);
  for (const key of ["initial","release","crossings"]) assert.deepEqual(seen[key],start[key]);
  assert.equal(Buffer.compare(releaseBody,recordBody(direct)),0);
  const observed = advance(job,direct,end,t => applied[t],false);
  assert.deepEqual(observed,crossings);
  assert.equal(direct.frames,end);
  assert.equal(Buffer.compare(recordBody(direct),expected),0);
  return direct;
}

// First an unbroken execution of all selected actions. No state is restored.
const selectedCar = fromZero(frame,finalBody,committed);
assert.equal(selectedCar.hasFinished,finish !== null);
const selected = {end_frame:selectedCar.frames, finish:selectedCar.hasFinished,
  body_sha256:recordHash(selectedCar), crossings:committed.length};
job.dispose(selectedCar);
assert.equal(job.ticks-searchTicks,frame);

// Then rescore the last attempted decision entirely from zero. Reset the RNG
// by count, reconstruct the baseline, and use the absolute Pulse coordinates
// in a full buffer as a cross-check against the local-slice implementation.
let fresh = null;
if (last) {
  const {a,end,beforeDraws,beforeBody,beforeCrossings,slots,summary} = last;
  const randomSource = rng(job.info.stream);
  let draws = 0;
  const random = () => {draws++; return randomSource();};
  while (draws < beforeDraws) random();
  const replay = Object.create(job);
  const scratch = job.ref.reference.slice();
  replay.edit = base => {
    scratch.set(base,a);
    pulseWindow(random,scratch,a,end);
    return scratch.slice(a,end);
  };
  const repeated = [], segments = [];
  for (let i=0; i<129; i++) {
    const direct = fromZero(a,beforeBody,beforeCrossings);
    assert(!direct.hasFinished);
    const {slot,segment} = rollout(replay,direct,i,end,end,segments[0]);
    slot.body_sha256 = recordHash(direct);
    assert.deepEqual(slot,slots[i]);
    repeated.push(slot);
    segments.push(segment);
    job.dispose(direct);
  }
  assert.equal(draws,job.draws);
  const checked = poolData(repeated,segments);
  assert.deepEqual(checked,summary);
  fresh = {a, slots:repeated.length, winner:checked.winner, pool_sha256:checked.pool_sha256,
    ticks:repeated.reduce((u,v) => u+v.at,0)};
}
assert.equal(job.ticks,searchTicks+frame+(fresh?.ticks ?? 0));
const output = {
  info:job.info, start, path, terminal, end_frame:frame, finish_ms:finish,
  input_sha256:finish === null ? null : hash(applied.subarray(0,finish)),
  committed_crossings:committed, playback_end_state_sha256:rawHandoff,
  release_payload_sha256:hash(releaseBody), final_payload_sha256:hash(finalBody),
  final_pool:finalPool, pools:summaries, vectors, search_ticks:searchTicks,
  selected, fresh, ticks:job.ticks, ...clock(),
};
console.log(JSON.stringify(output));
