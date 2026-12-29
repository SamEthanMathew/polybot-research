// Simple open-loop baselines after the same original prefix and diagnostic input counts.
// Private pipe. The Python exporter removes recordings after an independent replay check.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { check, environment, meter, sha } from "./acg_penalty.mjs";
import { firstEdit } from "./acg_late.mjs";
import { decodeBasic } from "./polysim.mjs";
import { drive, statePosition, stateSpeed } from "./repair.mjs";
import { fromRecording, UP } from "./transcript.mjs";

export function simpleInput(original, cut, limit, policy) {
  assert(["hold", "throttle"].includes(policy));
  assert(0 < cut && cut <= original.length && cut < limit);
  const output = new Uint8Array(limit);
  output.set(original.subarray(0,cut));
  output.fill(policy==="hold" ? original[cut-1] : UP, cut);
  return output;
}

export function tickDifferences(first, second, b, length) {
  assert(b>=0 && b+length <= Math.min(first.length, second.length));
  let n=0;
  for(let i=b;i<b+length;i++) if(first[i]!==second[i]) n++;
  return n;
}

const separation=(a,b)=>Math.hypot(...a.map((z,i)=>z-b[i]));

async function measure({pair,expected}) {
  const {track:name,seed,worker,split}=pair;
  const {sim,track,frames:T}=await environment(name);
  const ticks=meter(sim);
  const limit=T+2000, b=split+1000;
  const arms=["standard","once"];
  assert.equal(b,expected.b);
  const trials=[], openings=[];
  const paths=arms.map((a,j)=>{
    const solution=pair[a];
    const {recording,input_sha256,finish_ms:t}=solution;
    const keys=fromRecording(sim,recording,t,0);
    assert.equal(input_sha256,sha(keys));
    assert(t>T-1000 && t>b+8000);
    for (const h of [1,3,8]) assert.equal(sha(keys.subarray(b,b+1000*h)),expected.locks[j][h]);
    const car=sim.createCar(track), applied=new Uint8Array(b);
    drive(ticks,car,i=>keys[i],applied,b-10);
    const prev=Array.from(statePosition(car.state));
    drive(ticks,car,i=>keys[i],applied,b);
    assert.deepEqual(applied,keys.subarray(0,b));
    const state=decodeBasic(car.state), p=Array.from(statePosition(car.state));
    assert.deepEqual(state.position,p);
    assert.equal(state.speedKmh/3.6,stateSpeed(car.state));
    assert.equal(state.nextCheckpointIndex,expected.stages[0].cp[j]);
    const v=p.map((x,i)=>(x-prev[i])/0.010);
    openings.push({speed:stateSpeed(car.state),contact:state.wheelContacts,fdSpeed:Math.hypot(...v),p,v});
    sim.deleteCar(car);
    return keys;
  });
  const [x,y]=openings;
  assert.equal(separation(x.p,y.p),expected.stages[0].d);
  assert.equal(Math.abs(x.speed-y.speed),expected.stages[0].speed);
  const fdGap=separation(x.v,y.v);
  const changed=[1,3,8].map(h=>tickDifferences(...paths,b,1000*h));
  for(const {cut} of expected.stages) {
    for(const [i,a] of arms.entries()) {
      for (const policy of ["hold","throttle"]) {
        const input=simpleInput(paths[i],cut,limit,policy);
        const car=sim.createCar(track);
        const actual=new Uint8Array(limit);
        drive(ticks,car,f=>input[f],actual,limit);
        const stop=car.frames, finish_ms=car.hasFinished ? stop : null;
        assert(stop>cut && (car.hasFinished || stop===limit));
        assert.deepEqual(actual.subarray(0,stop),input.subarray(0,stop));
        const change=firstEdit(actual,paths[i],cut,paths[i].length,stop);
        const digest=sha(actual.subarray(0,stop));
        const out=car.hasFinished ? check(sim,track,actual,stop) : {input_sha256:null};
        if(finish_ms!==null) assert.equal(out.input_sha256,digest);
        if(change===null) {
          assert.equal(finish_ms,paths[i].length);
          assert.equal(digest,pair[a].input_sha256);
        }
        trials.push({track:name,seed,worker,cut,receiver:a,policy,finish_ms,change,digest,
                     verified:finish_ms!==null ? true : null,...out});
        sim.deleteCar(car);
      }
    }
  }
  return {track:name,seed,worker,b,T,changed,
          openings:openings.map(({speed,contact,fdSpeed})=>({speed,contact,fdSpeed})),fdGap,trials,ticks:ticks.ticks};
}

if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href)
  console.log(JSON.stringify(await measure(JSON.parse(readFileSync(0,"utf8")))));
