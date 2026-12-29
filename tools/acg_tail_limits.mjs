// Offline only. Private decoded controls go to the Python orchestrator by pipe.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { config, development, environment, meter, sha } from "./polysim/acg_penalty.mjs";
import { skipDecisions, splicePrefix, sweepFrom } from "./polysim/acg_deadline.mjs";
import { rng } from "./polysim/edits.mjs";
import { drive, referenceTrace, stateCheckpoint } from "./polysim/repair.mjs";
import { fromRecording } from "./polysim/transcript.mjs";

const start = performance.now(), cpu = process.cpuUsage();
const input = JSON.parse(readFileSync(0,"utf8"));

async function sweep({pair,receiver,h,mode,control}) {
  assert.deepEqual(Object.keys(input).sort(),["control","h","mode","pair","receiver"]);
  assert.deepEqual(Object.keys(pair).sort(),["once","seed","split","standard","track","worker"]);
  assert(!control && ["own","exchange"].includes(mode) && [3000,8000].includes(h));
  assert(["standard","once"].includes(receiver));
  const {track:name,seed,worker,split} = pair;
  assert(development.includes(name) && [0,1000].includes(split));
  const {sim,track,keys,frames:T} = await environment(name);
  const b = split+1000, stop = b+h, tape = {};
  for (const arm of ["standard","once"]) {
    const source = pair[arm];
    assert.deepEqual(Object.keys(source).sort(),["finish_ms","input_sha256","recording"]);
    assert(source.finish_ms>stop && source.finish_ms<=T+300);
    tape[arm] = fromRecording(sim,source.recording,source.finish_ms,0);
    assert.equal(sha(tape[arm]),source.input_sha256);
  }
  const other = receiver==="standard" ? "once" : "standard";
  const donor = mode==="own" ? receiver : other;
  const fixed = splicePrefix(keys,tape[receiver],tape[donor],b,h);
  const counted = meter(sim);
  const ref = referenceTrace(counted,track,keys,T);
  const options = config(ref);
  assert.equal(options.limit,T+300);
  options.cpLimits = [];
  const car = counted.createCar(track), applied = keys.slice();
  drive(counted,car,f=>fixed[f],applied,stop,options.cpLimits);
  assert(!car.hasFinished && car.frames===stop);
  const stream = 280_000_000 + 100_000*development.indexOf(name) + 1000*seed + worker;
  const random = rng(stream);
  let draws = 0;
  const next = () => { ++draws; return random(); };
  skipDecisions(options.propose,next,keys,stop);
  const atRelease = draws;
  // All candidates and their commitments are simulated by the original code.
  const path = sweepFrom(counted,car,ref,applied,options,next,()=>draws);
  const bytes = Buffer.from(applied.subarray(0,car.frames));
  const endpoint = {frame:car.frames,finished:car.hasFinished,checkpoint:stateCheckpoint(car.state),
    state_sha256:sha(new Uint8Array(car.state)),input_sha256:sha(bytes)};
  counted.deleteCar(car);
  return {label:[name,seed,worker,receiver,h,mode],base_ms:T,b,prefix_ticks:stop,stream,
    prefix_sha256:sha(bytes.subarray(0,b)),lock_sha256:sha(bytes.subarray(b,stop)),
    draws:atRelease,path,endpoint,ticks:counted.ticks,private_bytes:bytes.toString("base64")};
}

async function decode({name,frames,recording}) {
  assert.deepEqual(Object.keys(input).sort(),["frames","name","recording"]);
  const {sim,frames:T} = await environment(name);
  assert.equal(frames,T+300);
  const source = sim.recordingControls(recording);
  const bytes = Buffer.alloc(frames);
  for (let f=0; f<frames; ++f) {
    const c = source.getControls(f);
    assert(!c.reset);
    bytes[f] = (c.up?1:0) | (c.right?2:0) | (c.down?4:0) | (c.left?8:0);
  }
  source.dispose?.();
  return {input_sha256:sha(bytes),frames,private_bytes:bytes.toString("base64")};
}

const result = input.pair ? await sweep(input) : await decode(input);
const elapsed = process.cpuUsage(cpu);
console.log(JSON.stringify({...result,cpu_us:elapsed.user+elapsed.system,
  worker_ms:Math.round(performance.now()-start)}));
