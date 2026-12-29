// Repeat one historical full search. The input omits all old winners,
// decisions, reconstructed controls, end states and prior terminal labels.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { config, development, environment, meter, sha } from "./polysim/acg_penalty.mjs";
import { skipDecisions, splicePrefix, sweepFrom } from "./polysim/acg_deadline.mjs";
import { rng } from "./polysim/edits.mjs";
import { drive, referenceTrace, stateCheckpoint } from "./polysim/repair.mjs";
import { fromRecording } from "./polysim/transcript.mjs";

const start = performance.now(), cpu = process.cpuUsage();
const payload = JSON.parse(readFileSync(0, "utf8"));
assert.deepEqual(Object.keys(payload).sort(),["control","h","mode","pair","receiver"]);
const {pair,receiver,h,mode,control} = payload;
const {track:name,seed,worker,split} = pair;
assert(!control && receiver === "once" && h === 8000 && mode === "exchange");
assert(development.includes(name));
const {sim,track,keys,frames:T} = await environment(name);
const tape = {};
for (const arm of ["standard","once"]) {
  const src = pair[arm];
  assert.deepEqual(Object.keys(src).sort(),["finish_ms","input_sha256","recording"]);
  tape[arm] = fromRecording(sim,src.recording,src.finish_ms,0);
  assert.equal(sha(tape[arm]),src.input_sha256);
}
const b = split+1000, stop = b+h;
const fixed = splicePrefix(keys,tape.once,tape.standard,b,h);
const stream = 280_000_000 + 100_000 * development.indexOf(name) + 1000*seed + worker;
const counted = meter(sim), ref = referenceTrace(counted,track,keys,T);
const options = config(ref);
options.cpLimits = [];
const applied = keys.slice();
const car = counted.createCar(track);
drive(counted,car,f=>fixed[f],applied,stop,options.cpLimits);
assert(!car.hasFinished && car.frames === stop);
const generator = rng(stream);
let draws = 0;
const random = () => { ++draws; return generator(); };
skipDecisions(options.propose,random,keys,stop);
const atRelease = draws;
const path = sweepFrom(counted,car,ref,applied,options,random,()=>draws);
const endpoint = {frame:car.frames,finished:car.hasFinished,checkpoint:stateCheckpoint(car.state),
  state_sha256:sha(new Uint8Array(car.state)),input_sha256:sha(applied.subarray(0,car.frames))};
counted.deleteCar(car);
const cost = process.cpuUsage(cpu);
console.log(JSON.stringify({label:[name,seed,worker,receiver,h,mode],base_ms:T,stream,
  prefix_sha256:sha(applied.subarray(0,b)),lock_sha256:sha(applied.subarray(b,stop)),
  draws:atRelease,path,endpoint,ticks:counted.ticks,cpu_us:cost.user+cost.system,
  worker_ms:Math.round(performance.now()-start)}));
