// Reconstruct candidate inputs at the states actually visited by Partner.
// The selected action is read from the historical path. Alternative pools are never scored.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { config, environment, meter, sha } from "./acg_penalty.mjs";
import { skipDecisions, splicePrefix } from "./acg_release.mjs";
import { rng } from "./edits.mjs";
import { alignedReplay, drive, referenceTrace } from "./repair.mjs";
import { fromRecording } from "./transcript.mjs";

const code = (v,n=v.length) => Buffer.from(v.subarray(0,n)).toString("base64");

export function auditChoice(base,partner,clock,index,used) {
  assert(base.length===partner.length && partner.length===clock.length);
  assert(index>=-1 && index<base.length && used>=0 && used<=base[0].length);
  assert.equal(index===-1,used===0);
  const ordinary=new Set(base.map(v=>code(v)));
  const changed=partner.filter((v,i)=>code(v)!==code(base[i])).length;
  const different=partner.filter((v,i)=>code(v)!==code(clock[i])).length;
  const unique=new Set(partner.map(v=>code(v)).filter(v=>!ordinary.has(v))).size;
  const selected=index>=0 ? partner[index] : null;
  const absent=pool=>selected!==null && !pool.some(v=>code(v,used)===code(selected,used));
  const outsideBase=absent(base), outsideClock=absent(clock);
  return {changed,different,unique,outsideBase,outsideClock,neither:outsideBase && outsideClock};
}

export function replayEdits(propose,random,aligned,donor,starting) {
  const length=aligned.length;
  assert(length===donor.length && length===starting.length);
  const base=[aligned],partner=[aligned],clock=[aligned];
  for(let i=1;i<=128;i++) {
    const ops=[], v=aligned.slice();
    propose(()=>{const u=random();ops.push(u);return u;},v,0,length);
    function apply(source) {
      const output=source.slice();
      let j=0;
      propose(()=>{assert(j<ops.length);return ops[j++];},output,0,length);
      assert.equal(j,ops.length);
      return output;
    }
    base.push(v);
    partner.push(i<=64?v:apply(donor));
    clock.push(i<=64?v:apply(starting));
  }
  return {base,partner,clock};
}

async function reconstruct({pair,previous:p}) {
  const {track:name,seed,worker,b,h,receiver,mode,stream}=p;
  const {sim,track,keys,frames:T}=await environment(name);
  assert.equal(T,p.base_ms);
  const count=meter(sim);
  const ref=referenceTrace(count,track,keys,T);
  const opts=config(ref);
  function load(arm) {
    const r=pair[arm];
    const path=fromRecording(sim,r.recording,r.finish_ms,keys.length-r.finish_ms);
    assert.equal(sha(path.subarray(0,r.finish_ms)),r.input_sha256);
    return path;
  }
  const own=load(receiver), donor=load(receiver==="standard"?"once":"standard");
  const start=splicePrefix(keys,own,donor,b,h);
  assert.equal(p.prefix_sha256,sha(start.subarray(0,b)));
  assert.equal(p.lock_sha256,sha(start.subarray(b,b+h)));
  const car=sim.createCar(track), applied=keys.slice();
  drive(count,car,i=>start[i],applied,b+h,opts.cpLimits);
  assert.equal(car.frames,p.prefix_ticks);
  const r=rng(stream);
  let draws=0;
  const random=()=>{draws++;return r();};
  skipDecisions(opts.propose,random,keys,b+h);
  assert.equal(draws,p.draws);
  const checks=[];
  for(const [j,d] of p.path.entries()){
    const a=car.frames, z=Math.min(opts.limit,a+1000);
    assert.equal(a,d.a);
    const init=sim.snapshot(car);
    const scratch=applied.slice();
    drive(count,car,alignedReplay(ref),scratch,Math.min(opts.limit,z+3000),opts.cpLimits);
    const aligned=scratch.slice(a,z);
    applied.set(aligned,a);
    const tpl=donor.slice(a,z);
    const {base,partner,clock}=replayEdits(opts.propose,random,aligned,tpl,keys.slice(a,z));
    assert.equal(draws,d.draws);
    sim.restore(init,car);
    const i=d.index, chosen=partner[i];
    if(i>=0) drive(count,car,f=>chosen[f-a],applied,z);
    const used=car.frames-a;
    const m=auditChoice(base,partner,clock,i,used);
    const selected=i>64;
    const full=selected && !base.some(v=>code(v)===code(chosen));
    const mutated=selected && code(chosen)!==code(tpl);
    const changedUsed=selected && code(chosen,used)!==code(tpl,used);
    assert.deepEqual(p.centres[j],{a,changed:m.changed,unique:m.unique,seeded:selected,novel:full,mutated,used,
                                   new_used:m.outsideBase,edited_used:changedUsed});
    assert(!m.neither || (m.different && m.changed && selected));
    checks.push({a,different:m.different,outsideClock:m.outsideClock,neither:m.neither});
  }
  assert.equal(car.frames,p.end_frame);
  assert.equal(car.hasFinished ? car.frames : null,p.finish_ms);
  const hash=sha(applied.subarray(0,car.frames));
  if(car.hasFinished) assert.equal(hash,p.input_sha256);
  else if(p.terminal==="limit") assert.equal(car.frames,opts.limit);
  else if(p.terminal==="no_candidate") assert.equal(p.path.at(-1).index,-1);
  else assert(p.terminal==="deadline" && !p.path.length);
  sim.deleteCar(car);
  return {track:name,seed,worker,b,h,receiver,mode,stream,checks,hash,draws,ticks:count.ticks,
          terminal:p.terminal,end_frame:p.end_frame,input_sha256:p.input_sha256};
}

if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href)
  console.log(JSON.stringify(await reconstruct(JSON.parse(readFileSync(0,"utf8")))));
