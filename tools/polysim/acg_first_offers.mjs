// Diagnostic replay only. Score the existing Partner first pool and check selection.
// The two comparison pools tell us which control segments were also available.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { auditChoice, replayEdits } from "./acg_clock_audit.mjs";
import { config, environment, meter, sha } from "./acg_penalty.mjs";
import { skipDecisions, splicePrefix } from "./acg_release.mjs";
import { rng } from "./edits.mjs";
import { alignedReplay, drive, referenceTrace } from "./repair.mjs";
import { endScore, selectBeam } from "./search_g1.mjs";
import { fromRecording } from "./transcript.mjs";

const code = v=>Buffer.from(v).toString("base64");

export function summarizeOffers({base,clock,partner},scores,chosen) {
  assert(base.length===partner.length && clock.length===base.length && scores.length===base.length);
  assert(Number.isFinite(scores[chosen]));
  assert.equal(scores[chosen],Math.min(...scores));
  assert.equal(chosen,scores.indexOf(scores[chosen]));
  const existing=new Set([...base,...clock].map(code)), unique=new Map();
  let slots=0, otherBest=false, exclusiveBest=false;
  for(const [i,k] of partner.entries()){
    const bytes=code(k);
    if(existing.has(bytes)){
      if(scores[i]===scores[chosen]) otherBest=true;
      continue;
    }
    if(scores[i]===scores[chosen]) exclusiveBest=true;
    slots++;
    if(unique.has(bytes)) assert.equal(unique.get(bytes),scores[i]);
    unique.set(bytes,scores[i]);
  }
  const finite=[...unique.values()].filter(Number.isFinite);
  return {
    slots, distinct:unique.size, finite:finite.length,
    beatsAligned:finite.filter(v=>v<scores[0]).length,
    sharedMinimum:otherBest && exclusiveBest,
    exclusiveMinimum:!otherBest && exclusiveBest,
    chosenExclusive:!existing.has(code(partner[chosen])),
    alignedSurvived:Number.isFinite(scores[0]),
    totalFinite:scores.filter(Number.isFinite).length,
  };
}

async function check({pair,previous,comparison}) {
  const {track:name,seed,worker,b,h,receiver,mode,stream}=previous;
  const {sim,track,keys,frames:T}=await environment(name);
  assert.equal(previous.base_ms,T);
  const counter=meter(sim), ref=referenceTrace(counter,track,keys,T), opts=config(ref);
  const decode = arm=>{
    const q=pair[arm];
    const v=fromRecording(sim,q.recording,q.finish_ms,keys.length-q.finish_ms);
    assert.equal(sha(v.subarray(0,q.finish_ms)),q.input_sha256);
    return v;
  };
  const own=decode(receiver), donor=decode(receiver==="standard"?"once":"standard");
  const start=splicePrefix(keys,own,donor,b,h);
  const a=b+h, end=a+4000, z=a+1000;
  assert(a===previous.prefix_ticks && previous.path[0].a===a && previous.centres[0].used===1000);
  assert(end<opts.limit);
  assert.equal(sha(start.subarray(0,b)),previous.prefix_sha256);
  assert.equal(sha(start.subarray(b,a)),previous.lock_sha256);
  const car=sim.createCar(track), applied=keys.slice();
  drive(counter,car,k=>start[k],applied,a,opts.cpLimits);
  assert(!car.hasFinished && car.frames===a);
  const gen=rng(stream);
  let draws=0;
  const random=()=>{draws++;return gen();};
  skipDecisions(opts.propose,random,keys,a);
  assert.equal(draws,previous.draws);
  const save=sim.snapshot(car), scratch=applied.slice(), p=new Float64Array(3);
  const pool=[];
  let choices;
  for(let i=0;i<=128;i++){
    sim.restore(save,car);
    scratch.set(applied);
    const follow=alignedReplay(ref);
    if(i===0){
      drive(counter,car,follow,scratch,end,opts.cpLimits);
      const aligned=scratch.slice(a,z);
      applied.set(aligned,a);
      choices=replayEdits(opts.propose,random,aligned,donor.slice(a,z),keys.slice(a,z));
    } else {
      const candidate=choices.partner[i];
      drive(counter,car,(f,state)=>f<z?candidate[f-a]:follow(f,state),scratch,end,opts.cpLimits);
    }
    pool.push({parent:0,index:i,keys:choices.partner[i],score:endScore(car,ref,end,opts.opts,p)});
  }
  const best=selectBeam(pool,1)[0];
  assert(best && best.index===previous.path[0].index);
  assert.equal(draws,previous.path[0].draws);
  sim.restore(save,car);
  drive(counter,car,f=>best.keys[f-a],applied,z);
  assert.equal(car.frames,z);
  assert.deepEqual(applied.subarray(a,z),best.keys);
  sim.deleteCar(car);
  const {base,partner,clock}=choices;
  const m=auditChoice(base,partner,clock,best.index,z-a), info=previous.centres[0];
  assert.deepEqual({a,different:m.different,outsideClock:m.outsideClock,neither:m.neither},comparison);
  assert(m.unique===info.unique && m.changed===info.changed && m.outsideBase===info.new_used);
  assert.equal(info.seeded,best.index>64);
  assert.equal(info.edited_used,info.seeded && code(best.keys)!==code(donor.slice(a,z)));
  const metrics=summarizeOffers(choices,pool.map(q=>q.score),best.index);
  assert(metrics.chosenExclusive===m.neither);
  assert(metrics.slots<=m.different && metrics.distinct<=info.unique);
  assert.equal(counter.ticks,T+a+previous.path[0].steps);
  return {track:name,seed,worker,receiver,h,mode,a,stream,draws,ticks:counter.ticks,index:best.index,...metrics};
}

if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href)
  console.log(JSON.stringify(await check(JSON.parse(readFileSync(0,"utf8")))));
