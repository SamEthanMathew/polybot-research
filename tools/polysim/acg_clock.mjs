// Timing-matched control for both releases. Source checked by acg_clock_runs.py.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { check, config, development, environment, meter, sha } from "./acg_penalty.mjs";
import { expired, skipDecisions, splicePrefix, sweepFrom } from "./acg_release.mjs";
import { rng } from "./edits.mjs";
import { alignIndex, drive, referenceTrace, stateHeading, statePosition, stateSpeed } from "./repair.mjs";
import { endScore, G1_PARAMS } from "./search_g1.mjs";
import { fromRecording } from "./transcript.mjs";
import { donorCentres } from "./acg_editable.mjs";

function measure(car, ref) {
  const t = car.frames - 1;
  const { j, dist } = alignIndex(ref, statePosition(car.state), t, 4000);
  const theta = Math.abs(((stateHeading(car.state) - ref.heading[j] + 540) % 360) - 180);
  const loss = ref.speed[j] - stateSpeed(car.state);
  return {distance:dist, heading:theta, lag:t-j, speed_deficit:loss,
    value:endScore(car, ref, car.frames, G1_PARAMS, new Float64Array(3))};
}

export async function run({pair,receiver,mode,h,control}) {
  const {track:name,seed,worker,split,standard,once} = pair;
  assert(["standard","once"].includes(receiver));
  assert([0,1000].includes(split));
  assert(!control && (h===0 || h===3000));
  assert(h===0 ? mode==="immediate" : mode==="exchange");
  const job = development.indexOf(name);
  assert(job>=0 && seed>=7 && seed<=11 && worker>=0 && worker<8);
  const b = split+1000, stop = b+h;
  const stream = (control ? 0 : 280000000+100000*job) + 1000*seed + worker;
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
  const donor=fromRecording(sim,pair[other].recording,pair[other].finish_ms,keys.length-pair[other].finish_ms);
  assert.deepEqual(donor.subarray(0,decoded[other].length),decoded[other]);
  // Replace the centre, preserving proposals 1-64 and every other aspect of the policy.
  // Compare the same draws to Partner until the first *actual* divergence of the two pools.
  const audit=donorCentres(opts.propose,keys);
  const otherAudit=donorCentres(opts.propose,donor);
  let firstPool=null;
  opts.propose=(roll,scratch,a,z)=>{
    if (firstPool!==null) return audit.propose(roll,scratch,a,z);
    const shadow=scratch.slice(), randoms=[];
    audit.propose(()=>{const u=roll();randoms.push(u);return u;},scratch,a,z);
    let k=0;
    otherAudit.propose(()=>{assert(k<randoms.length);return randoms[k++];},shadow,a,z);
    assert.equal(k,randoms.length);
    if (Buffer.compare(scratch.subarray(a,z),shadow.subarray(a,z))) firstPool=a;
  };
  const template_sha256=sha(keys.subarray(0,T));
  const same_suffix=Buffer.compare(keys.subarray(b,T+2000),donor.subarray(b,T+2000))===0;
  const same_release=Buffer.compare(keys.subarray(stop,T+300),donor.subarray(stop,T+300))===0;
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
    firstPool, template_sha256, same_suffix, same_release,
    centres:audit.summaries(path,applied,endFrame), donor_sha256:pair[other].input_sha256,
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
