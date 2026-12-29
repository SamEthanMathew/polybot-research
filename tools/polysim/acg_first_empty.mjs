// Replay the six pre-handoff exits and 140 empty first pools. Record the stop at
// each restore in the original release driver, without changing its decisions.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { config, environment, meter, sha } from "./acg_penalty.mjs";
import { expired, skipDecisions, splicePrefix, sweepFrom } from "./acg_release.mjs";
import { rng } from "./edits.mjs";
import { drive, referenceTrace, stateCheckpoint } from "./repair.mjs";
import { fromRecording } from "./transcript.mjs";

export function readStop(car,limits) {
  const cp=stateCheckpoint(car.state);
  return {at:car.frames,cp,cutoff:limits[cp]??null,late:expired(car,limits)};
}

async function check({pair,original:r}) {
  const {track:name,seed,worker,receiver,mode,h,stream,b}=r;
  assert(h===8000 && mode==="exchange" && r.path.length<=1);
  const {sim,track,keys,frames:T}=await environment(name);
  const other=receiver==="standard"?"once":"standard";
  const decode=arm=>{
    const v=pair[arm], t=fromRecording(sim,v.recording,v.finish_ms,0);
    assert.equal(sha(t),v.input_sha256);
    return t;
  };
  const start=splicePrefix(keys,decode(receiver),decode(other),b,h);
  assert.equal(sha(start.subarray(0,b)),r.prefix_sha256);
  assert.equal(sha(start.subarray(b,b+h)),r.lock_sha256);
  const count=meter(sim), ref=referenceTrace(count,track,keys,T), opts=config(ref);
  const car=sim.createCar(track), applied=keys.slice();
  drive(count,car,i=>start[i],applied,b+h,opts.cpLimits);
  assert.equal(car.frames,r.prefix_ticks);
  const stops=[];
  const initial=readStop(car,opts.cpLimits);
  const gen=rng(stream);
  let draws=0;
  const random=()=>{draws++;return gen();};
  skipDecisions(opts.propose,random,keys,b+h);
  assert.equal(draws,r.draws);
  if(initial.late){
    assert.equal(r.terminal,"deadline");
    assert(!r.path.length);
  } else {
    assert.equal(car.frames,b+h);
    assert.equal(r.terminal,"no_candidate");
    assert(r.path.length===1 && r.path[0].index===-1);
    const reset=count.restore;
    let calls=0;
    count.restore=(state,c)=>{
      // The initial restore just loads the decision state. Every following call
      // has the state at which the preceding candidate stopped.
      if(calls++>0) stops.push(readStop(c,opts.cpLimits));
      reset(state,c);
    };
    const result=sweepFrom(count,car,ref,applied,opts,random,()=>draws);
    assert.deepEqual(result,r.path);
    assert.equal(stops.length,129);
    assert.equal(stops.reduce((n,q)=>n+q.at-b-h,0),r.path[0].steps);
  }
  assert.equal(car.frames,r.end_frame);
  assert.equal(count.ticks,r.ticks);
  assert(!car.hasFinished);
  sim.deleteCar(car);
  const bins=new Map();
  for (const q of stops) {
    const id=JSON.stringify(q);
    bins.set(id,(bins.get(id)||0)+1);
  }
  return {track:name,seed,worker,receiver,mode,h,b,initial,stops:[...bins].map(([k,n])=>({...JSON.parse(k),n})),
          ticks:count.ticks,draws,terminal:r.terminal};
}

if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href)
  console.log(JSON.stringify(await check(JSON.parse(readFileSync(0,"utf8")))));
