// Synthetic examples with no game files, laps, or downloaded data.
import assert from "node:assert/strict";
import { test } from "node:test";
import { eligibleEdits, restrictedWinner } from "../tools/polysim/acg_departure.mjs";
import { expired, skipDecisions, splicePrefix, sweepFrom } from "../tools/polysim/acg_release.mjs";
import { config, meter } from "../tools/polysim/acg_penalty.mjs";
import { rng } from "../tools/polysim/edits.mjs";
import { proposalFor } from "../tools/polysim/mechanism.mjs";
import { beamSweep } from "../tools/polysim/search_g1.mjs";

test("a zero score can be eligible, duplicates have one vote, ties keep the first", () => {
  const keys = [0, 0, 1, 2, 3, 2, 4, 5].map(x => Uint8Array.of(1, x));
  const scores = [-3, -3, 0, 0, -1, 0, Infinity, 2].map((x,i) => [x, x, x, x, i!==4]);
  assert.deepEqual(eligibleEdits(keys,scores),[2,3,7]);
  assert.deepEqual(restrictedWinner(keys,scores,"forced",2),{eligible:[2,3,7], forced:2, index:2});
  assert.equal(restrictedWinner(keys,scores,"uniform",1).index,3);
  assert.throws(()=>restrictedWinner(keys,scores,"uniform",3));
  assert.throws(()=>restrictedWinner(keys.slice(0,2),scores.slice(0,2),"forced",0));
});

test("withheld future controls never enter the search buffer", () => {
  const start = Uint8Array.of(1,2,3,4,5,6,7,8);
  const receiver = Uint8Array.of(8,7,6,5,4,3,2,1);
  const donor = Uint8Array.of(0,0,9,9,9,9,9,9);
  assert.deepEqual([...splicePrefix(start,receiver,donor,2,3)], [8,7,9,9,9,6,7,8]);
  assert.deepEqual([...splicePrefix(start,receiver,donor,2,0)], [8,7,3,4,5,6,7,8]);
  assert.deepEqual([...start], [1,2,3,4,5,6,7,8]);
  assert.throws(()=>splicePrefix(start,receiver,donor,2,6));
});

test("skipped Pulse decisions advance an identical stream for different inputs", () => {
  const pulse = proposalFor("pulse");
  for (const seed of [7002, 280007002, 280411007]) {
    const a = rng(seed), b = rng(seed);
    const keys = new Uint8Array(10000);
    skipDecisions(pulse,a,keys,10000);
    for (let t=0;t<10000;t+=1000) for (let j=0;j<128;j++) {
      const proposal = keys.slice().fill(j%16);
      pulse(b,proposal,t,t+1000);
    }
    assert(keys.every(x=>!x));
    assert.equal(a(),b());
    assert.throws(()=>skipDecisions(pulse,a,keys,510));
  }
});

function state(checkpoint=0, extended=false) {
  const s = new ArrayBuffer(227), v = new DataView(s);
  v.setUint8(11,extended ? 2 : 0);
  v.setUint16(extended ? 15 : 12,checkpoint,true);
  v.setFloat32(extended ? 41 : 38,1,true);
  return s;
}

test("a deadline is breached only after the limit with a pending checkpoint", () => {
  for (const extended of [true,false]) {
    const car = {frames:40,state:state(0,extended)};
    assert(!expired(car,[40,50]));
    car.frames++;
    assert(expired(car,[40,50]));
    car.state = state(1,extended);
    assert(!expired(car,[40,50]));
    car.frames=51;
    assert(expired(car,[40,50]));
    assert(!expired(car,[40]));
  }
});

function model(finish) {
  const s = state();
  return meter({
    createCar: () => ({frames:0,state:null,hasFinished:false}),
    step(car) {
      car.frames++;
      car.state = s;
      car.hasFinished = car.frames === finish;
      return s;
    },
    deleteCar() {},
    snapshot: car => ({...car}),
    restore: (snapshot, car) => Object.assign(car,snapshot),
  });
}

test("width-one released search matches the planner at finish, exhaustion and truncation", () => {
  for (const [finish,limits,index] of [[1001,[],0],[Infinity,[],0],[Infinity,[14],-1]]) {
    const n = 701;
    const ref = {frames:n,keys:new Uint8Array(2048).fill(1),crossings:[],
      pos:new Float64Array(3*n),heading:new Float64Array(n),speed:new Float64Array(n)};
    const opts = {...config(ref),cpLimits:limits};
    const sim = model(finish), control = model(finish);
    const car = sim.createCar(), applied = ref.keys.slice();
    const random = rng(179);
    let draws = 0;
    const path = sweepFrom(sim,car,ref,applied,opts,()=>{draws++;return random();},()=>draws);
    const old = beamSweep(control,null,ref,rng(179),opts);
    assert.equal(sim.ticks,control.ticks);
    assert.equal(sim.ticks,path.reduce((n,p)=>n+p.steps,0));
    assert.equal(path.at(-1).index,index);
    assert.equal(old!==null,car.hasFinished);
    if (old) {
      assert.equal(old.frames,car.frames);
      assert.deepEqual(old.keys.subarray(0,old.frames),applied.subarray(0,old.frames));
    }
  }
});

import { donorCentres } from "../tools/polysim/acg_editable.mjs";
import { firstEdit } from "../tools/polysim/acg_late.mjs";

test("a change in unused padding is not a changed exchange", () => {
  const a=Uint8Array.of(1,2,3,4,5,6,7);
  const b=Uint8Array.of(7,2,3,4,6,6,7);
  assert.equal(firstEdit(b,a,1,4,7),null);
  assert.equal(firstEdit(b,a,1,7,4),null);
  assert.equal(firstEdit(b,a,1,5,5),3);
  assert.equal(firstEdit(b,a,4,6,7),0);
});

test("exactly 64 replacements, no extra draws and no edit outside the proposed segment", () => {
  const donor=new Uint8Array(1400).fill(8);
  const pulse=(r,a,b)=>{if(r()<=1) a[b]^=1;};
  const experiment=donorCentres(pulse,donor);
  let draws=0;
  for (let i=1;i<=128;i++) {
    const scratch=new Uint8Array(1400).fill(4);
    experiment.propose(()=>{draws++; return 1;},scratch,100,1100);
    assert.equal(scratch[99],4);
    assert.equal(scratch[100],i>64?9:5);
    assert.equal(scratch[101],i>64?8:4);
    assert.equal(scratch[1100],4);
  }
  assert.equal(draws,128);
  const counts={a:100,changed:64,unique:1,used:1000};
  assert.deepEqual(experiment.summaries([{a:100,index:64}]),[{...counts,new_used:false,edited_used:false,seeded:false,novel:false,mutated:false}]);
  assert.deepEqual(experiment.summaries([{a:100,index:65}]),[{...counts,new_used:true,edited_used:true,seeded:true,novel:true,mutated:true}]);
});

test("equivalent centres produce exactly the ordinary Pulse pool for both full and partial segments", () => {
  const keys=Uint8Array.from({length:1999},(_,i)=>i%7);
  const pulse=proposalFor("pulse"), exp=donorCentres(pulse,keys);
  const r=rng(281002003), baseline=rng(281002003);
  for (const [a,b] of [[0,1000],[1000,1999]]) {
    for (let i=1;i<=128;i++) {
      const act=keys.slice(), plain=keys.slice();
      pulse(baseline,plain,a,b);
      exp.propose(r,act,a,b);
      assert.deepEqual(act,plain);
    }
    assert.equal(r(),baseline());
  }
  const summary=exp.summaries([{a:0,index:87},{a:1000,index:-1}]);
  for (const x of summary) assert(x.changed===0 && x.unique===0 && !x.novel);
});

test("a replacement can be absent from the ordinary pool while retaining the donor keys intact", () => {
  const experiment=donorCentres(()=>{},new Uint8Array(10).fill(2));
  for(let i=0;i<128;i++) experiment.propose(()=>0,new Uint8Array(10),0,10);
  const [summary]=experiment.summaries([{a:0,index:65}]);
  assert(summary.novel && !summary.mutated && summary.seeded);
});

test("a newly proposed final segment can differ solely beyond the finish", () => {
  const original=new Uint8Array(100).fill(1);
  const donor=original.slice();
  donor[99]=3;
  const experiment=donorCentres(()=>{},donor);
  for(let i=0;i<128;i++) experiment.propose(()=>0,original.slice(),0,100);
  const [short]=experiment.summaries([{a:0,index:65}],original,99);
  assert.equal(short.used,99);
  assert(short.novel && !short.new_used);
  const [long]=experiment.summaries([{a:0,index:65}],donor,100);
  assert(long.new_used);
  assert.throws(()=>experiment.summaries([{a:0,index:65}],original,100));
});

import {rebuild} from "../tools/polysim/acg_runtime_inputs.mjs";

test("an exchanged recording uses the receiver until the cut and then the donor at the original tick", () => {
  const receiver=Uint8Array.of(123, 124, 125, 126, 127);
  const donor=Uint8Array.of(1, 2, 3, 4, 5);
  assert.deepEqual([...rebuild(receiver,donor,2,4)],[123,124,3,4]);
  assert.deepEqual([...rebuild(receiver,donor,2,8)],[123,124,3,4,5,5,5,5]);
  assert.throws(()=>rebuild(receiver,donor,5,7));
  assert.throws(()=>rebuild(receiver,donor,3,3));
});
