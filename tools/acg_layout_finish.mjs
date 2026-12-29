// Apply two full continuations and the completion-first rule to a saved, failed
// Source pass. Every returned recording remains in the private acquisition tree.
import {readFileSync} from "node:fs";
import assert from "node:assert/strict";
import {environment, meter, sha} from "./polysim/acg_penalty.mjs";
import {CONTROLS, fromRecording, toRecording} from "./polysim/transcript.mjs";
import {drive, alignedReplay, referenceTrace, stateCheckpoint} from "./polysim/repair.mjs";
import {endScore, G1_PARAMS} from "./polysim/search_g1.mjs";
import {proposalFor} from "./polysim/mechanism.mjs";
import {endpoint, standardTail, stream, OLD, LATE, WINDOW, SEARCH_BOUND} from "./acg_tail_core.mjs";
import {fieldDigest} from "./acg_finish_record.mjs";

const start = performance.now(), cpu = process.cpuUsage();
const {prior, recording} = JSON.parse(readFileSync(0, "utf8"));
const name = prior.track;
const {sim, track, keys, frames:T} = await environment(name);
const L = T+OLD, U = T+LATE, mid = L+1000;
assert(prior.guide === "source" && prior.terminal === "limit");
assert(prior.base_ms === T && prior.limit_ms === L && prior.end_frame === L);
assert.equal(sha(recording), prior.cutoff.recording_sha256);
const seed = prior.stream, draws = prior.path.at(-1).draws;
const refTicks = meter(sim), ref = referenceTrace(refTicks,track,keys.slice(),T);
assert.deepEqual(ref.crossings.map(f=>f+2000), prior.checkpoint_limits);
assert.equal(sha(keys.subarray(0,T)),prior.guide_sha256);
const car = refTicks.createCar(track), hist = keys.slice(), s = prior.b+prior.h;
const old = fromRecording(sim,recording,L,0);
assert.equal(sha(old),prior.cutoff.input_sha256);
assert.equal(sha(old.subarray(0,prior.b)),prior.prefix_sha256);
assert.equal(sha(old.subarray(prior.b,s)),prior.lock_sha256);
hist.set(old);
const crossings = [];
let handoff;
for (let t=0; t<L; ++t) {
  assert(!car.hasFinished);
  const state = refTicks.step(car, CONTROLS[old[t]]);
  const cp = stateCheckpoint(state);
  assert(cp >= crossings.length && cp <= ref.crossings.length);
  while(crossings.length < cp) crossings.push(t+1);
  if (car.frames === s) {
    handoff = {...endpoint(car,hist), fields_sha256:fieldDigest(car)};
    assert.equal(handoff.frame,prior.handoff.frame);
    assert.equal(handoff.checkpoint,prior.handoff.checkpoint);
    assert.equal(handoff.input_sha256,prior.handoff.input_sha256);
    assert.equal(handoff.fields_sha256,prior.cutoff.handoff_fields_sha256);
  }
}
const saved = endpoint(car,hist), fields = fieldDigest(car);
assert(handoff && !saved.finished && saved.frame === L);
assert.equal(fields,prior.cutoff.fields_sha256);
assert.equal(saved.input_sha256,prior.cutoff.input_sha256);
assert.equal(saved.checkpoint,prior.cutoff.checkpoint);
const setup = refTicks.ticks;
assert.equal(setup,T+L);
const gate = crossings.length === ref.crossings.length && crossings.every((f,i)=>f<=ref.crossings[i]+2000);
const snapshot = refTicks.snapshot(car);
const heap = sha(snapshot.memory);
function reset() {
  refTicks.restore(snapshot,car);
  assert.deepEqual(endpoint(car,hist),saved);
  assert.equal(sha(refTicks.snapshot(car).memory),heap);
  return hist.slice();
}
function exportTrial(applied,before,extra={}) {
  const end = endpoint(car,applied);
  assert(end.frame > L && end.frame <= U && (end.finished || end.frame===U));
  assert.equal(sha(applied.subarray(0,L)),saved.input_sha256);
  const encode = toRecording(sim,applied,end.frame);
  assert.equal(sha(fromRecording(sim,encode,end.frame,0)),end.input_sha256);
  return {...extra, endpoint:end, ticks:refTicks.ticks-before, recording_sha256:sha(encode), recording:encode};
}

// Compute a single Standard decision, then follow the reference with a
// new alignment. Its selection has no access to the second full search.
function oneDecision(startAt, alignedEnd) {
  const out = reset(), gen = stream(seed,draws), propose = proposalFor("pulse");
  const buffer = new Float64Array(3);
  let selected, first;
  for (let i=0; i<129; ++i) {
    refTicks.restore(snapshot,car);
    const trial = out.slice();
    const follow = alignedReplay(ref);
    if (i===0) {
      drive(refTicks,car,follow,trial,U,[]);
      assert.deepEqual(endpoint(car,trial),alignedEnd);
      out.set(trial.subarray(L,mid),L);
    } else {
      propose(gen.random,trial,L,mid);
      drive(refTicks,car,(f,t)=>f<mid ? trial[f] : follow(f,t),trial,U,[]);
    }
    const value = endScore(car,ref,U,G1_PARAMS,buffer);
    assert(Number.isFinite(value));
    if (!selected || value < selected.value) {
      selected = {index:i,value};
      first = trial.slice(L,mid);
    }
  }
  const rollout = refTicks.ticks - startAt;
  refTicks.restore(snapshot,car);
  const commit = drive(refTicks,car,f=>first[f-L],out,mid,[]).ticks;
  const firstDigest = sha(out.subarray(L,L+commit));
  const direct = car.hasFinished ? 0 : drive(refTicks,car,alignedReplay(ref),out,U,[]).ticks;
  const row = exportTrial(out,startAt,{first:{a:L,index:selected.index,rollout,commit,draws:gen.draws},
                                      first_sha256:firstDigest,direct});
  assert(row.ticks === rollout+commit+direct && row.ticks <= 129*WINDOW+WINDOW);
  return row;
}

const follow = reset();
drive(refTicks,car,alignedReplay(ref),follow,U,[]);
const aligned = exportTrial(follow,setup);
assert(aligned.ticks <= WINDOW);
const extra = aligned.endpoint.finished ? null : oneDecision(refTicks.ticks,aligned.endpoint);
const full = reset(), before = refTicks.ticks;
const result = standardTail(refTicks,car,ref,full,seed,draws,aligned.endpoint);
const standard = exportTrial(full,before,result);
assert(standard.ticks <= SEARCH_BOUND);
if (extra) {
  assert.deepEqual(extra.first,standard.path[0]);
  assert.equal(extra.first_sha256,sha(full.subarray(L,L+extra.first.commit)));
  if (standard.path.length===1 || standard.path[1].index===0)
    assert.deepEqual(extra.endpoint,standard.endpoint);
}
refTicks.deleteCar(car);
const usage = process.cpuUsage(cpu);
console.log(JSON.stringify({T,seed,draws,saved,fields,heap,handoff,crossings,gate,setup,aligned,extra,standard,
  ticks:refTicks.ticks,cpu_us:usage.user+usage.system,worker_ms:Math.round(performance.now()-start)}));
