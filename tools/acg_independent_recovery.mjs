// Adaptive one-pair recovery pilot; fixed playback followed by one Standard sweep.
// See docs/research/acg-followup/independent/recovery-plan.md. Private input and output include
// recordings. The reduced release archive deliberately drops these recordings.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { check, config, development, environment, meter, sha } from "./acg_independent_pair.mjs";
import { rng } from "./polysim/edits.mjs";
import { alignIndex, alignedReplay, drive, referenceTrace, stateCheckpoint, stateHeading,
  statePosition, stateSpeed } from "./polysim/repair.mjs";
import { endScore, G1_PARAMS, selectBeam } from "./polysim/search_g1.mjs";
import { fromRecording } from "./polysim/transcript.mjs";

/** For skipped decisions draw only the proposal randomness. The Pulse operator
 * consumes draws according to operation type and count, never input values. */
export function skipDecisions(propose, random, keys, stop) {
  assert(stop >= 0 && stop % 1000 === 0 && stop <= keys.length);
  const scratch = keys.slice();
  for (let start = 0; start < stop; start += 1000) {
    for (let c = 0; c < 128; c++) {
      scratch.set(keys.subarray(start, start + 1000), start);
      propose(random, scratch, start, start + 1000);
    }
  }
}

/** Everything after release comes from the common reference or from search. */
export function splicePrefix(reference, receiver, donor, b, h) {
  const stop = b + h;
  assert(b <= receiver.length && stop < donor.length && stop < reference.length);
  const result = reference.slice();
  result.set(receiver.subarray(0, b), 0);
  result.set(donor.subarray(b, stop), b);
  return result;
}

function measure(car, ref) {
  const t = car.frames - 1;
  const { j, dist } = alignIndex(ref, statePosition(car.state), t, 4000);
  const theta = Math.abs(((stateHeading(car.state) - ref.heading[j] + 540) % 360) - 180);
  const loss = ref.speed[j] - stateSpeed(car.state);
  return {distance:dist, heading:theta, lag:t-j, speed_deficit:loss,
    value:endScore(car, ref, car.frames, G1_PARAMS, new Float64Array(3))};
}

export function expired(car, limits) {
  const cp = stateCheckpoint(car.state);
  return cp < limits.length && car.frames > limits[cp];
}

/** Width-one implementation of search_g1.beamSweep starting at a supplied car.
 * Keep the raw proposed input for the whole segment, even on a short rollout. */
export function sweepFrom(sim, car, ref, applied, options, random, draws) {
  const {beam, segment, horizon, candidates, limit, cpLimits, propose, opts} = options;
  assert.deepEqual([beam,segment,horizon,candidates], [1,1000,3000,128]);
  assert(!car.hasFinished && car.frames % segment === 0);
  const decisions = [], scratch = ref.keys.slice(), p = new Float64Array(3);
  while (car.frames < limit && !car.hasFinished) {
    const startTicks = sim.ticks;
    const a = car.frames, b = Math.min(limit,a+segment), end = Math.min(limit,b+horizon);
    const save = sim.snapshot(car);
    const pool = [];
    for (let i=0; i<=candidates; i++) {
      sim.restore(save,car);
      scratch.set(applied);
      const follow = alignedReplay(ref);
      let keys;
      if (i===0) {
        drive(sim,car,follow,scratch,end,cpLimits);
        keys = scratch.slice(a,b);
        applied.set(keys,a);
      } else {
        propose(random,scratch,a,b);
        keys = scratch.slice(a,b);
        drive(sim,car,(f,state)=>f<b ? keys[f-a] : follow(f,state),scratch,end,cpLimits);
      }
      const score = endScore(car,ref,end,opts,p);
      pool.push({parent:0,index:i,score,keys});
    }
    const chosen = selectBeam(pool,1)[0];
    sim.restore(save,car);
    if (chosen) {
      drive(sim,car,f=>chosen.keys[f-a],applied,b);
    }
    decisions.push({a, steps:sim.ticks-startTicks, draws:draws(), index:chosen?.index ?? -1});
    if (!chosen) break;
  }
  return decisions;
}

export async function run({pair,receiver,mode,h,control}) {
  const {track:name,seed,worker,split,standard,once} = pair;
  assert(["standard","once"].includes(receiver));
  assert([0,1000].includes(split));
  assert([0,1000,3000,8000].includes(h));
  assert(h===0 ? mode==="immediate" : ["own","exchange"].includes(mode));
  assert(name === "winter-1" && seed === 510001 && worker === 0 && split === 1000);
  const b = split+1000, stop = b+h;
  assert(!control);
  const stream = 610000000;
  assert(!control || mode==="immediate");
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
  const row = {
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
