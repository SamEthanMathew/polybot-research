// Offline challenges for the 24 December review. Call with a track index 0..10.
// No player identifiers, trajectories, controls or game files in the output.
import assert from "node:assert/strict";
import { readFileSync, writeFileSync, renameSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { check, config, environment, meter, sha, transfer, values } from "./acg_penalty.mjs";
import { alignedReplay, alignIndex, drive, referenceTrace, stateHeading, statePosition } from "./repair.mjs";
import { endScore, G1_PARAMS, selectBeam } from "./search_g1.mjs";
import { fromRecording, toRecording } from "./transcript.mjs";
import { rng } from "./edits.mjs";
import { SafeSet, SAFESET_PARAMS, safeSetScore } from "./safeset.mjs";

const read = path => JSON.parse(readFileSync(path));
const hash = path => sha(readFileSync(path));
const ledger = "results/research/acg-extension/transfer.json";
const plan = "docs/paper/acg2027/dec24/";
const sources = {
  parent: hash(ledger), script: hash(fileURLToPath(import.meta.url)),
  design: hash(plan+"plan.md"), control: hash(plan+"replan.md"),
};
assert.equal(sources.design, "211c2570f756446ba8a769c4e235490bc5af78873936f915360f303ee87fa7ef");
assert.equal(sources.control, "4e3a55ac49c3e4274b28a36eff370bcd1f69496d5972202f308d6c723160f765");
assert.equal(sources.parent, "45861d9057eca8c97bb0aa63791c511bb975ecd6d48141066ee4b1af36a79644");
const {rows, provenance} = read(ledger);
for (const [file, digest] of Object.entries(provenance.hashes)) assert.equal(hash(file), digest, file);
const index = Number(process.argv[2]);
const name = transfer[index];
assert(name);
const {sim, keys, track, frames:T} = await environment(name);
const counter = meter(sim);
const ref = referenceTrace(counter, track, keys, T);
check(sim, track, keys, T);
const safe = new SafeSet(SAFESET_PARAMS);
assert(safe.addLap(ref));
const opts = config(ref);
const limit = T+2000;
const car = sim.createCar(track);
const start = sim.snapshot(car);
let verified = 0;
function finish(applied) {
  if (!car.hasFinished) return null;
  assert(sim.verify(track, toRecording(sim, applied, car.frames), car.frames));
  verified++;
  return car.frames;
}
function prefix(input, t, applied) {
  sim.restore(start,car);
  drive(counter,car,i=>input[i],applied,t);
  assert(!car.hasFinished && car.frames===t);
  assert.deepEqual(input.subarray(0,t),applied.subarray(0,t));
}

// From an intact or improved output under the original whole-lap Single gate.
function horizon(input, own, id) {
  const cases = [];
  for (const h of [2000,8000]) {
    const t = T-h;
    const applied = keys.slice();
    prefix(input,t,applied);
    const hit = safe.nearest(statePosition(car.state), stateHeading(car.state));
    const score = safeSetScore(car,ref,t,G1_PARAMS,new Float64Array(3),safe,()=>Infinity);
    assert.equal(Number.isFinite(score),!!hit);
    const u = hit ? hit.row+1 : null;
    const row = {id,own,h, prefix:sha(input.subarray(0,t)), changed:!Buffer.from(input.subarray(0,t)).equals(keys.subarray(0,t)),
      u, score:hit?score:null, matched:null};
    for (const [kind,policy] of [["clock",i=>keys[i]],["aligned",alignedReplay(ref)],
         ["matched",i=>keys[Math.min(T-1,u+i-t)]]]) {
      if (!hit && kind==="matched") continue;
      prefix(input,t,applied);
      drive(counter,car,policy,applied,limit);
      const time = finish(applied);
      let diff = 0;
      for(let i=t;i<Math.min(own,car.frames);i++) diff += +(applied[i]!==input[i]);
      if(diff===0) assert.equal(time,own);
      row[kind] = {time,diff};
    }
    if (u===t) assert.deepEqual(row.matched,row.clock);
    if(id==="base") {
      assert.equal(u,t);
      assert.equal(score,T);
      for (const k of ["matched","clock","aligned"]) assert.deepEqual(row[k],{time:T,diff:0});
    }
    cases.push(row);
  }
  return cases;
}

// Width-one specialization of beamSweep starting from a locked prefix whose
// length need not be a multiple of 1000. Use the same proposal, ties and scorer.
function replan(input, s, seed) {
  const before = counter.ticks;
  const random = rng(seed+10000000), applied = keys.slice(), p = new Float64Array(3);
  prefix(input,s,applied);
  const bound = opts.limit;
  let segments = 0;
  while (!car.hasFinished && car.frames<bound) {
    const a = car.frames, b = Math.min(a+1000,bound), end = Math.min(b+3000,bound);
    const save = sim.snapshot(car), pool = [];
    for (let i=0;i<=16;i++) {
      sim.restore(save,car);
      const scratch = applied.slice(), align = alignedReplay(ref);
      if(i>0) opts.propose(random,scratch,a,b);
      const policy = (f,state) => i && f<b ? scratch[f] : align(f,state);
      drive(counter,car,policy,scratch,end,opts.cpLimits);
      if(i===0) applied.set(scratch.subarray(a,b),a);
      pool.push({parent:0,keys:scratch.slice(a,b),score:endScore(car,ref,end,G1_PARAMS,p)});
    }
    segments++;
    const chosen = selectBeam(pool,1)[0];
    sim.restore(save,car);
    if(!chosen) break;
    drive(counter,car,f=>chosen.keys[f-a],applied,b);
  }
  const time = finish(applied);
  if (time!==null) check(sim,track,applied,time);
  return {time,segments,ticks:counter.ticks-before};
}

function pool(h,rep,seed) {
  const a = T-h, b = a+1000, end = b+3000, random = rng(seed);
  const before = counter.ticks, applied = keys.slice(), p = new Float64Array(3);
  prefix(keys,a,applied);
  const save = sim.snapshot(car), candidates = [], inputs = new Map(), seen = new Map();
  for (let i=0;i<=128;i++) {
    const scratch = keys.slice();
    if(i) opts.propose(random,scratch,a,b);
    const signature = Buffer.from(scratch.subarray(a,b)).toString("hex");
    if(seen.has(signature)) { seen.get(signature).count++; continue; }
    inputs.set(i,scratch.slice());
    sim.restore(save,car);
    const align = alignedReplay(ref);
    drive(counter,car,(f,state)=>f<b?scratch[f]:align(f,state),scratch,end,opts.cpLimits);
    const [standard,relaxed,,,gate] = values(car,ref,end,p);
    assert.equal(standard,endScore(car,ref,end,G1_PARAMS,p));
    const row = {i,count:1,gate,standard,relaxed,matched:null,aligned:null};
    if (Number.isFinite(standard)) {
      assert.equal(car.frames,end);
      assert(!car.hasFinished);
      const anchor = sim.snapshot(car);
      const u = alignIndex(ref,statePosition(car.state),end-1,4000).j+1;
      drive(counter,car,align,scratch,limit);
      row.aligned = finish(scratch);
      sim.restore(anchor,car);
      drive(counter,car,f=>keys[Math.min(T-1,u+f-end)],scratch,limit);
      row.matched = finish(scratch);
      if(i===0) {
        assert.equal(u,end);
        assert.equal(standard,0);
        assert.equal(relaxed,0);
        assert.equal(row.aligned,T);
        assert.equal(row.matched,T);
      }
    } else assert(i!==0);
    candidates.push(row);
    seen.set(signature,row);
  }
  const best = (list,col) => list.reduce((x,y)=>x[col]<=y[col]?x:y);
  const eligible = candidates.filter(r=>r.i!==0 && r.gate);
  const standard = best(candidates,"standard").i, relaxed = best(candidates,"relaxed");
  const active = !!(relaxed.i && relaxed.gate);
  const choices = {standard, relaxed:relaxed.i,
    forced:active?best(eligible,"standard").i:relaxed.i,
    random:active?eligible[Math.floor(rng(seed+20000000)()*eligible.length)].i:relaxed.i};
  const ticks = counter.ticks-before;
  const replans = {};
  for(const i of new Set(Object.values(choices))) replans[i]=replan(inputs.get(i),b,seed);
  return {h,rep,seed,ticks,active,choices,candidates,replans};
}

const cases = horizon(keys,T,"base");
const jobs = rows.filter(r=>r.track===name);
assert.equal(jobs.length,10);
for (const r of jobs) {
  const id = name+"-"+r.rep+"-"+r.scheme;
  const {recording,...data} = read("runs/research/acg-extension/transfer/"+id+".json").row;
  assert.deepEqual(data,r);
  assert.equal(r.base_ms,T);
  const input = fromRecording(sim,recording,r.finish_ms,0);
  assert.equal(check(sim,track,input,r.finish_ms).input_sha256,r.input_sha256);
  if(r.finish_ms<T) cases.push(...horizon(input,r.finish_ms,id));
}
const horizonTicks = counter.ticks;
const pools = [];
for(const [j,h] of [6000,12000].entries()) for(const rep of [0,1])
  pools.push(pool(h,rep,240000000+index*100+10*j+rep));
sim.deleteCar(car);
const report = {name,index,T,sources,verified,ticks:counter.ticks,horizonTicks,cases,pools};
const target = (process.argv[3] || "results/research/acg-dec24")+"/"+name+".json";
writeFileSync(target+".part",JSON.stringify(report)+"\n");
renameSync(target+".part",target);
console.log(name,report.ticks,"steps excluding independent verification,",verified,"verified finishes");
