// Fixed playback followed by one Standard sweep. Private input and output include
// recordings. The reduced release archive deliberately drops these recordings.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { check, config, development, environment, meter, sha } from "./polysim/acg_penalty.mjs";
import { rng } from "./polysim/edits.mjs";
import { alignIndex, alignedReplay, drive, referenceTrace, stateCheckpoint, stateHeading,
  statePosition, stateSpeed } from "./polysim/repair.mjs";
import { endScore, G1_PARAMS, selectBeam } from "./polysim/search_g1.mjs";
import { fromRecording } from "./polysim/transcript.mjs";

import {expired, skipDecisions, splicePrefix, sweepFrom} from "./polysim/acg_release.mjs";

function measure(car, ref) {
  const t = car.frames - 1;
  const { j, dist } = alignIndex(ref, statePosition(car.state), t, 4000);
  const theta = Math.abs(((stateHeading(car.state) - ref.heading[j] + 540) % 360) - 180);
  const loss = ref.speed[j] - stateSpeed(car.state);
  return {distance:dist, heading:theta, lag:t-j, speed_deficit:loss,
    value:endScore(car, ref, car.frames, G1_PARAMS, new Float64Array(3))};
}

export async function run({pair,receiver,mode,h,control,round,stream}) {
  const {track:name,seed,worker,split,standard,once} = pair;
  assert(["standard","once"].includes(receiver));
  assert([0,1000].includes(split));
  assert([0,1000,3000,8000].includes(h));
  assert(h===0 ? mode==="immediate" : ["own","exchange"].includes(mode));
  const job = development.indexOf(name);
  assert(job>=0 && seed>=7 && seed<=11 && worker>=0 && worker<8);
  const b = split+1000, stop = b+h;
  const original = (control ? 0 : 280000000+100000*job) + 1000*seed + worker;
  assert(!control || mode==="immediate");
  assert(!control && mode==="exchange" && h===8000 && [0,1,2,3].includes(round));
  assert(Number.isSafeInteger(stream) && (round===0 ? stream===original :
    (stream>=910000000+(round-1)*1000000 && stream<910000000+round*1000000)));
  const env = await environment(name);
  const {sim,track,keys,frames:T} = env;
  const counter = meter(sim);
  const decoded = {};
  for(const [arm,r] of Object.entries({standard,once})) {
    assert(r.finish_ms>stop && r.finish_ms<=T+300);
    const input = fromRecording(sim,r.recording,r.finish_ms,0);
    assert.equal(sha(input),r.input_sha256);
    decoded[arm] = input;
  }
  const other = receiver==="standard"?"once":"standard";
  const tape = mode==="exchange" ? other : receiver;
  const start = performance.now(), cpu = process.cpuUsage();
  const ref = referenceTrace(counter,track,keys,T);
  const opts = config(ref);
  const inputs = splicePrefix(keys,decoded[receiver],decoded[tape],b,h);
  const applied = keys.slice();
  assert.notDeepEqual(decoded.standard.subarray(split,b),decoded.once.subarray(split,b));
  const car = sim.createCar(track);
  drive(counter,car,i=>inputs[i],applied,stop,opts.cpLimits);
  assert(!car.hasFinished);
  const early = expired(car,opts.cpLimits);
  assert(early || car.frames===stop);
  assert.deepEqual(applied.subarray(0,car.frames),inputs.subarray(0,car.frames));
  assert.deepEqual(applied.subarray(car.frames),keys.subarray(car.frames));
  const release = early ? null : measure(car,ref);
  const playback = {
    playback_state_sha256:sha(new Uint8Array(car.state)),
    playback_input_sha256:sha(applied.subarray(0,car.frames)),
    playback_position_sha256:sha(new Uint8Array(statePosition(car.state).buffer)),
    playback_heading_deg:stateHeading(car.state), playback_checkpoint:stateCheckpoint(car.state)};
  const generator = rng(stream);
  let draws = 0;
  const random = () => {draws++;return generator();};
  skipDecisions(opts.propose,random,keys,stop);
  const atRelease = draws;
  const prefixTicks = car.frames;
  const path = early ? [] : sweepFrom(counter,car,ref,applied,opts,random,()=>draws);
  const time = car.hasFinished ? car.frames : null;
  const terminal = early ? "deadline" : time!==null ? "finish" :
    path.at(-1).index<0 ? "no_candidate" : "limit";
  const endFrame = car.frames;
  sim.deleteCar(car);
  assert.equal(counter.ticks,T+prefixTicks+path.reduce((n,d)=>n+d.steps,0));
  const cost = process.cpuUsage(cpu);
  assert(draws<100000);
  const row = {round,...playback,
    track:name,seed,worker,b,receiver,h,mode,control,stream,base_ms:T,terminal,
    release, end_frame:endFrame, prefix_ticks:prefixTicks, draws:atRelease, path,
    prefix_sha256:sha(applied.subarray(0,b)),lock_sha256:sha(inputs.subarray(b,stop)),
    ticks:counter.ticks, cpu_us:cost.user+cost.system, wall_ms:Math.round(performance.now()-start),
    finish_ms:time,verified:null,input_sha256:null,
  };
  if (time!==null) {
    assert.deepEqual(applied.subarray(0,stop),inputs.subarray(0,stop));
    Object.assign(row,check(sim,track,applied,time),{verified:true});
  }
  return row;
}

if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href)
  console.log(JSON.stringify(await run(JSON.parse(readFileSync(0,"utf8")))));
