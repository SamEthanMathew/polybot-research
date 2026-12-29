// Private input/output includes controls. See docs/research/acg-followup/slack/protocol.md.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { config, development, environment, meter, sha, check } from './polysim/acg_penalty.mjs';
import { skipDecisions, splicePrefix } from './polysim/acg_deadline.mjs';
import { rng } from './polysim/edits.mjs';
import { alignedReplay, drive, referenceTrace, stateCheckpoint } from './polysim/repair.mjs';
import { endScore, selectBeam, splitCandidates } from './polysim/search_g1.mjs';
import { fromRecording } from './polysim/transcript.mjs';

const BUDGET = 16_000_000;
const request = JSON.parse(readFileSync(0, 'utf8'));
const { pair, receiver, mode, h, allowance, width } = request;
const { track:name, seed, worker, split, standard, once } = pair;
assert(receiver === 'standard' && h === 8000 && ['own','exchange'].includes(mode));
assert([300,2000].includes(allowance) && [1,4].includes(width));
const job = development.indexOf(name), b = split + 1000, stop = b + h;
assert(job >= 0);
const env = await environment(name), {sim, track, keys, frames:T} = env;
assert(T + allowance < keys.length);
const counter = meter(sim), started = performance.now(), cpu = process.cpuUsage();
const decoded = {};
for (const [arm, row] of Object.entries({standard,once})) {
  decoded[arm] = fromRecording(sim, row.recording, row.finish_ms, 0);
  assert.equal(sha(decoded[arm]), row.input_sha256);
  assert(row.finish_ms > stop && row.finish_ms <= T + 300);
}
const ref = referenceTrace(counter, track, keys, T), opts = config(ref);
opts.cpLimits = []; opts.limit = T + allowance;
const inputs = splicePrefix(keys, decoded.standard, decoded[mode === 'own' ? 'standard' : 'once'], b, h);
const applied = keys.slice(), car = sim.createCar(track);
drive(counter, car, i => inputs[i], applied, stop, []);
assert.equal(car.frames,stop); assert(!car.hasFinished);
const release = { checkpoint:stateCheckpoint(car.state), state_sha256:sha(new Uint8Array(car.state)) };
const stream = 280000000 + 100000 * job + 1000 * seed + worker;
const generator = rng(stream); let draws = 0;
const random = () => { draws++; return generator(); };
skipDecisions(opts.propose, random, keys, stop);
const drawsAtRelease = draws;
let members = [{save:sim.snapshot(car), applied, frame:stop}], best = null, reason = null, terminalSave = null;
const path = [], scratch = keys.slice(), p = new Float64Array(3);
while (members.length) {
  terminalSave = members[0].save;
  const a = members[0].frame, endSegment = Math.min(a+1000, opts.limit);
  const end = Math.min(endSegment+3000, opts.limit);
  // One parent can yield up to `width` selected children; reserve for all commits.
  const bound = (128 + members.length) * (end-a) + width * (endSegment-a);
  if (counter.ticks + bound > BUDGET) { reason = 'budget'; break; }
  const before = counter.ticks, pool = [], counts = splitCandidates(128, members.length);
  members.forEach((m, mi) => {
    assert.equal(m.frame,a);
    for (let i=0; i<=counts[mi]; i++) {
      sim.restore(m.save,car); scratch.set(m.applied);
      const follow = alignedReplay(ref); let segmentKeys;
      if (i === 0) {
        drive(counter,car,follow,scratch,end,[]);
        segmentKeys = scratch.slice(a,endSegment);
        m.applied.set(segmentKeys,a);
      } else {
        opts.propose(random,scratch,a,endSegment);
        segmentKeys = scratch.slice(a,endSegment);
        drive(counter,car,(f,state)=>f<endSegment ? segmentKeys[f-a] : follow(f,state),scratch,end,[]);
      }
      pool.push({parent:mi,index:i,score:endScore(car,ref,end,opts.opts,p),keys:segmentKeys});
    }
  });
  const chosen = selectBeam(pool,width), next = [];
  for (const x of chosen) {
    const m = members[x.parent]; sim.restore(m.save,car);
    const out = m.applied.slice(); out.set(x.keys,a);
    drive(counter,car,f=>x.keys[f-a],out,endSegment,[]);
    if (car.hasFinished) {
      if (!best || car.frames < best.frames) best = {frames:car.frames,keys:out,checkpoint:stateCheckpoint(car.state)};
    } else if (car.frames < opts.limit) next.push({save:sim.snapshot(car),applied:out,frame:car.frames});
  }
  path.push({a, members:members.length, candidates:pool.length, chosen:chosen.map(x=>[x.parent,x.index]),
    ticks:counter.ticks-before, draws});
  assert(counter.ticks<=BUDGET);
  if (best) { reason='finish'; break; }
  if (!chosen.length) reason='no_candidate';
  else if (!next.length) reason='limit';
  members = next;
}
assert(reason);
let terminalFrame, terminalCheckpoint;
if (best) { terminalFrame=best.frames; terminalCheckpoint=best.checkpoint; }
else {
  const last = members[0];
  if (last) sim.restore(last.save,car);
  else if (reason === 'no_candidate') sim.restore(terminalSave,car);
  terminalFrame=car.frames; terminalCheckpoint=stateCheckpoint(car.state);
}
sim.deleteCar(car);
const time = process.cpuUsage(cpu);
const row = {track:name, seed, worker, b, receiver, mode, h, allowance, width, stream,
  base_ms:T, finish_ms:best?.frames ?? null, terminal:reason, end_frame:terminalFrame,
  end_checkpoint:terminalCheckpoint, release, prefix_sha256:sha(inputs.subarray(0,b)),
  lock_sha256:sha(inputs.subarray(b,stop)), draws_at_release:drawsAtRelease, path,
  ticks:counter.ticks, budget:BUDGET, cpu_us:time.user+time.system,
  wall_ms:Math.round(performance.now()-started), verified:null, input_sha256:null,
  verification_replay_ticks:0, game_verify_ticks:'unmetered'};
if (best) {
  const verifyStart = performance.now();
  Object.assign(row,check(sim,track,best.keys,best.frames),{verified:true,
    verification_replay_ticks:best.frames, verification_wall_ms:Math.round(performance.now()-verifyStart)});
}
console.log(JSON.stringify(row));
