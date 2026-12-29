// Follow the 3 s exchange with a different proposal source for slots 65-128.
// All simulation and selection after release uses the original sweepFrom function.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { check, config, development, environment, meter, sha } from "./acg_penalty.mjs";
import { expired, skipDecisions, splicePrefix, sweepFrom } from "./acg_release.mjs";
import { rng } from "./edits.mjs";
import { alignIndex, drive, referenceTrace, stateHeading, statePosition, stateSpeed } from "./repair.mjs";
import { endScore, G1_PARAMS } from "./search_g1.mjs";
import { fromRecording } from "./transcript.mjs";

const code = keys => Buffer.from(keys).toString("base64");

/** Shadow the standard pool on the ACTUAL visited state and the same draws.
 * A novel winner has a segment absent from the entire 129-entry ordinary pool.
 * It is not the counterfactual winner at a different state. */
export function donorCentres(pulse, donor) {
  const pools=[];
  function propose(random,scratch,a,b) {
    const base = code(scratch.subarray(a,b));
    assert(b<=donor.length);
    if (pools.at(-1)?.a !== a) pools.push({a,b,original:[base],active:[base],donor:code(donor.subarray(a,b))});
    const g=pools.at(-1);
    const i=g.active.length;
    assert(i<=128 && g.b===b && base===g.active[0]);
    if (i<=64) {
      pulse(random,scratch,a,b);
      const v=code(scratch.subarray(a,b));
      g.active.push(v);
      g.original.push(v);
    } else {
      const copy=scratch.slice(),draws=[];
      scratch.set(donor.subarray(a,b),a);
      pulse(()=>{const v=random(); draws.push(v); return v;},scratch,a,b);
      let k=0;
      pulse(()=>{assert(k<draws.length);return draws[k++];},copy,a,b);
      assert.equal(k,draws.length);
      g.active.push(code(scratch.subarray(a,b)));
      g.original.push(code(copy.subarray(a,b)));
    }
  }
  function summaries(path, applied=null, end=Infinity) {
    assert.equal(path.length,pools.length);
    return pools.map((g,n)=>{
      const {a,index}=path[n];
      assert(a===g.a && g.original.length===129 && g.active.length===129);
      const original = new Set(g.original);
      const changed = g.active.filter((v,i)=>v!==g.original[i]).length;
      const unique = new Set(g.active.filter(v=>!original.has(v))).size;
      const seeded=index>64;
      const novel=seeded && !original.has(g.active[index]);
      const mutated=seeded && g.active[index]!==g.donor;
      assert(unique<=changed && changed<=64);
      assert(!novel || unique>0);
      // A lap may finish after only a few controls of a selected segment.
      // Audit full proposals and actually executed prefixes independently.
      const used=index<0 ? 0 : Math.min(g.b,end)-a;
      assert(used>=0 && (used===0)===(index===-1));
      const prefix=v=>Buffer.from(v,"base64").subarray(0,used);
      if (used && applied) assert(prefix(g.active[index]).equals(applied.subarray(a,a+used)));
      const new_used=novel && !g.original.some(v=>prefix(g.active[index]).equals(prefix(v)));
      const edited_used=mutated && !prefix(g.active[index]).equals(prefix(g.donor));
      if(used===g.b-a) assert(new_used===novel && edited_used===mutated);
      return {a,changed,unique,seeded,novel,mutated,used,new_used,edited_used};
    });
  }
  return {propose,summaries};
}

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
  assert(!control && h===3000 && mode==="exchange");
  assert(h===0 ? mode==="immediate" : ["own","exchange"].includes(mode));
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
  const audit=donorCentres(opts.propose,donor);
  opts.propose=audit.propose;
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
