// Reconstruct the first split and exchange verified continuations, offline only.
import assert from "node:assert/strict";
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { config, development, environment, meter, sha, values } from "./acg_penalty.mjs";
import { alignedReplay, drive, referenceTrace, stateHeading, statePosition, stateSpeed } from "./repair.mjs";
import { fromRecording, toRecording } from "./transcript.mjs";
import { rng } from "./edits.mjs";

const root = "results/research/acg-extension/";
const read = f=>JSON.parse(readFileSync(f));
const hash = f=>sha(readFileSync(f));
const sources = {script:hash(fileURLToPath(import.meta.url)),plan:hash("docs/paper/acg2027/dec24/swap-plan.md")};
assert.equal(sources.plan,"f3ba4568a6c01a17662d80e02060cc4d650c18511d9009e43b0c83ac0e61ea07");
const name = development[Number(process.argv[2])];
const {sim,track,keys,frames:T} = await environment(name);
const count = meter(sim);
const ref = referenceTrace(count,track,keys,T);
const opts = config(ref);
function load(file,digest) {
  sources[file] = hash(root+file+".json");
  assert.equal(sources[file],digest);
  return read(root+file+".json").rows.filter(r=>r.track===name);
}
const dev = load("development","13e862f7c9b5b8a5f2f1b0fbd8b00f40f5c18748fcb90c22f6f8ee356f9361ce");
const splits = load("splits","a8614b2f21f838f69a44a7c8cedbccb6b85ebda813d7591f92d28ddaf610fed0");
const timing = load("timing","775ada5fa9e3fd059781d5b8983affdd0c1f6fe8443bb592351728667509f6b7");
const cases = [], choices = [];
function replay(input,limit) {
  const car = sim.createCar(track);
  drive(count,car,i=>input[i],input,limit);
  const state = car.state.slice(0);
  const time = car.hasFinished ? car.frames : null;
  sim.deleteCar(car);
  if(time!==null) assert(sim.verify(track,toRecording(sim,input,time),time));
  return {state,time};
}
for(const measured of splits) {
  const {seed,worker,commit,first_ms:a,scores} = measured, b = a+1000;
  const same = r=>r.worker===worker && r.seed===seed;
  const log = dev.find(r=>same(r) && r.scheme==="relaxed");
  const {classes} = timing.find(same);
  assert.equal(log.first_split,a);
  const decision = log.decisions[a/1000];
  const random = rng(seed*1000+worker);
  let draws = 0, inputs;
  for(let s=0;s<=a;s+=1000) {
    const pool = [keys.slice(s,s+1000)];
    for(let i=1;i<129;i++) {
      const scratch = keys.slice();
      opts.propose(()=>{draws++;return random();},scratch,s,s+1000);
      pool.push(scratch.slice(s,s+1000));
    }
    assert.equal(draws,log.decisions[s/1000].draws);
    if(s<a) assert.deepEqual(log.decisions[s/1000].choices.slice(0,2),[0,0]);
    inputs = pool;
  }
  assert.deepEqual(classes,inputs.map(x=>inputs.findIndex(y=>Buffer.compare(x,y)===0)));
  const [x,y] = decision.choices;
  assert.notEqual(x,y);
  assert(y!==0);
  // Unequal costs certify a gate hit. Resolve any indistinguishable hits
  // directly with the simulator, then require the logged total including copies.
  const gate = scores.map(([f,g],i)=>f!==g || classes[i]===0);
  if(gate.filter(Boolean).length!==decision.gated) {
    const car = sim.createCar(track);
    const init = sim.snapshot(car);
    for(let i=0;i<129;i++) if(!gate[i]) {
      sim.restore(init,car);
      const align = alignedReplay(ref);
      drive(count,car,(t,state)=>t<a?keys[t]:t<b?inputs[i][t-a]:align(t,state),keys.slice(),b+3000,opts.cpLimits);
      const v = values(car,ref,b+3000,new Float64Array(3));
      assert.deepEqual(v.slice(0,2),scores[i]);
      gate[i] = v[4];
    }
    sim.deleteCar(car);
  }
  assert.equal(gate.filter(Boolean).length,decision.gated);
  const eligible = classes.filter((c,i)=>c===i && i && gate[i] && Number.isFinite(scores[i][0]));
  assert(eligible.includes(y));
  const forced = eligible.reduce((p,q)=>scores[p][0]<=scores[q][0]?p:q);
  choices.push({seed,worker,a,standard:x,once:y,forced,n:eligible.length});
  if(worker>=8) continue;
  assert.equal(x,0);
  const A = keys.slice(0,b), B = A.slice();
  B.set(inputs[y],a);
  const u = replay(A,b).state, v = replay(B,b).state;
  assert.deepEqual({
    changed_ticks:A.reduce((n,z,i)=>n+Number(z!==B[i]),0),
    position_gap_m:Math.hypot(...statePosition(u).map((z,i)=>z-statePosition(v)[i])),
    heading_gap_deg:Math.abs(((stateHeading(u)-stateHeading(v)+540)%360)-180),
    speed_gap_mps:Math.abs(stateSpeed(u)-stateSpeed(v)),
  },commit);
  const item = {seed,worker,b,position:commit.position_gap_m,heading:commit.heading_gap_deg,
    prefix:[sha(A),sha(B)],standard:null,once:null};
  const privateRows = read("runs/research/acg-extension/dev/"+name+"-"+seed+"-"+worker+".json").rows;
  const suffixes = {};
  for (const [which,self] of [["base",0],["standard",0],["once",1]]) {
    let input = keys, length = T;
    if(which!=="base") {
      const {recording,...row} = privateRows.find(r=>r.scheme===which);
      assert.deepEqual({input_sha256:null,...row},dev.find(r=>same(r)&&r.scheme===which));
      assert.equal(row.prefix_sha256,log.prefix_sha256);
      if(!row.verified) { assert.equal(row.finish_ms,null); continue; }
      length = row.finish_ms;
      input = fromRecording(sim,recording,length,0);
      assert.equal(sha(input),row.input_sha256);
    }
    assert.deepEqual(input.subarray(0,b),self?B:A);
    const tape = new Uint8Array(T+2000);
    tape.set(input.subarray(0,length));
    tape.fill(input[length-1],length);
    suffixes[which] = sha(tape.subarray(b));
    const times = [A,B].map(prefix=>{
      const applied = tape.slice();
      applied.set(prefix);
      return replay(applied,applied.length).time;
    });
    assert.equal(times[self],length);
    item[which] = {self:length,cross:times[1-self],changed:suffixes.base!==suffixes[which]};
  }
  item.same_suffix = item.standard && item.once ? suffixes.standard===suffixes.once : null;
  cases.push(item);
}
assert.equal(choices.length,80);
assert.equal(cases.length,40);
const path = (process.argv[3] || "results/research/acg-dec24")+"/swap-"+name+".json";
writeFileSync(path,JSON.stringify({name,T,sources,ticks:count.ticks,choices,cases})+"\n");
console.log(name,count.ticks);
