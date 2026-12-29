// Private recordings in both directions. Invoke through acg_tail_runs.py only.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { development, environment, meter, sha } from "./polysim/acg_penalty.mjs";
import { splicePrefix } from "./polysim/acg_deadline.mjs";
import { alignedReplay, drive, referenceTrace } from "./polysim/repair.mjs";
import { fromRecording, toRecording } from "./polysim/transcript.mjs";
import { OLD, LATE, WINDOW, SEARCH_BOUND, endpoint, reconstruct,
  releaseMeasurement, standardTail } from "./acg_tail_core.mjs";

const started = performance.now(), cpu = process.cpuUsage();
const task = JSON.parse(readFileSync(0,"utf8"));
const {phase,job} = task;
const [name,seed,worker,receiver,h,mode] = job;
assert(development.includes(name) && [3000,8000].includes(h));
assert(["standard","once"].includes(receiver) && ["own","exchange"].includes(mode));
const label = 280_000_000 + 100_000 * development.indexOf(name) + 1000 * seed + worker;
const {sim, track, keys, frames:T} = await environment(name);
const L = T+OLD, U = T+LATE;
assert(U < keys.length);
const counter = meter(sim);
const ref = referenceTrace(counter,track,keys.slice(),T);
const car = counter.createCar(track);
assert.equal(counter.ticks,T);

function archive(applied) {
  const recording = toRecording(sim,applied,car.frames);
  const decoded = fromRecording(sim,recording,car.frames,0);
  assert(Buffer.compare(decoded,applied.subarray(0,car.frames)) === 0, "encoded controls changed");
  return {...endpoint(car,applied),recording};
}

function rebuild() {
  const {pair, prior, archived} = task;
  assert.deepEqual([pair.track,pair.seed,pair.worker,pair.split+1000],[name,seed,worker,prior.b]);
  assert.deepEqual([prior.track,prior.seed,prior.worker,prior.receiver,prior.h,prior.mode],job);
  assert.equal(prior.stream,label);
  assert.equal(prior.base_ms,T);
  const decoded = {}, b = prior.b, stop = b+h;
  for (const arm of ["standard","once"]) {
    const row = pair[arm];
    assert(row.finish_ms > stop && row.finish_ms <= L);
    decoded[arm] = fromRecording(sim,row.recording,row.finish_ms,0);
    assert.equal(sha(decoded[arm]),row.input_sha256);
  }
  const partner = receiver === "standard" ? "once" : "standard";
  const donor = mode === "own" ? receiver : partner;
  const inputs = splicePrefix(keys,decoded[receiver],decoded[donor],b,h);
  const applied = keys.slice();
  drive(counter,car,f=>inputs[f],applied,stop,[]);
  assert(!car.hasFinished && car.frames === stop);
  const prefix = sha(applied.subarray(0,b)), lock = sha(applied.subarray(b,stop));
  assert.equal(prefix,prior.prefix_sha256);
  assert.equal(lock,prior.lock_sha256);
  const release = releaseMeasurement(car,ref);
  assert(Object.keys(release).every(k=>release[k] === prior.release[k]));
  const details = reconstruct(counter,car,ref,applied,prior);
  const last = archive(applied);
  if (last.finished) {
    assert.equal(last.input_sha256,prior.input_sha256);
    const original = fromRecording(sim,archived,car.frames,0);
    assert(Buffer.compare(original,applied.subarray(0,car.frames)) === 0,"saved finish mismatch");
  } else {
    assert(car.frames === L && archived === null && prior.input_sha256 === null);
  }
  assert.equal(counter.ticks,T+stop+details.base_steps+details.commit_steps);
  return {stream:label, base_ms:T, b, prefix_sha256:prefix, lock_sha256:lock, release, prefix_ticks:stop,
    draws_at_release:prior.draws, ...details, historical_steps:prior.ticks, historical_input_match:last.finished || null,
    endpoint:last, ticks:counter.ticks};
}

function extend() {
  const {cut} = task;
  assert(!cut.endpoint.finished && cut.endpoint.frame === L);
  assert.equal(cut.stream,label);
  const locked = fromRecording(sim,cut.endpoint.recording,L,0);
  const frozen = keys.slice();
  drive(counter,car,f=>locked[f],frozen,L,[]);
  const {recording, ...expected} = cut.endpoint;
  assert.deepEqual(endpoint(car,frozen),expected);
  const snapshot = counter.snapshot(car);
  const heap = sha(snapshot.memory);
  const setup = counter.ticks;
  assert.equal(setup,T+L);
  const begin = () => {
    counter.restore(snapshot,car);
    assert.deepEqual(endpoint(car,frozen),expected);
    assert.equal(sha(counter.snapshot(car).memory),heap);
    return frozen.slice();
  };
  const finish = (applied,from,info={}) => {
    assert(car.frames > L && car.frames <= U && (car.hasFinished || car.frames === U));
    assert(Buffer.compare(applied.subarray(0,L),locked) === 0, "pre-cap controls changed");
    return {ticks:counter.ticks-from, cutoff_sha256:sha(applied.subarray(0,L)), ...info, endpoint:archive(applied)};
  };
  const replayApplied = begin();
  drive(counter,car,alignedReplay(ref),replayApplied,U,[]);
  const alignedEndpoint = endpoint(car,replayApplied);
  const aligned = finish(replayApplied,setup);
  assert(aligned.ticks <= WINDOW);
  const searchApplied = begin(), before = counter.ticks;
  const details = standardTail(counter,car,ref,searchApplied,label,cut.end_draws,alignedEndpoint);
  const standard = finish(searchApplied,before,details);
  assert(standard.ticks <= SEARCH_BOUND);
  return {stream:label, base_ms:T, draws_at_cutoff:cut.end_draws, cutoff:expected,
    heap_sha256:heap, setup_steps:setup, aligned, standard, ticks:counter.ticks};
}

assert(["reconstruct","extend"].includes(phase));
const output = phase === "reconstruct" ? rebuild() : extend();
counter.deleteCar(car);
const elapsed = process.cpuUsage(cpu);
console.log(JSON.stringify({job,phase,...output,cpu_us:elapsed.user+elapsed.system,
  worker_ms:Math.round(performance.now()-started)}));
