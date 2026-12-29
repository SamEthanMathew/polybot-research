// Standalone tests of the post-review comparisons. No simulator files or network.
import { test } from "node:test";
import assert from "node:assert/strict";
import { auditChoice, replayEdits } from "../tools/polysim/acg_clock_audit.mjs";
import { simpleInput, tickDifferences } from "../tools/polysim/acg_cut_checks.mjs";
import { readStop } from "../tools/polysim/acg_first_empty.mjs";
import { sweepFrom as relaxed } from "../tools/polysim/acg_deadline.mjs";
import { config, meter } from "../tools/polysim/acg_penalty.mjs";
import { sweepFrom as original } from "../tools/polysim/acg_release.mjs";
import { rng } from "../tools/polysim/edits.mjs";
import { proposalFor } from "../tools/polysim/mechanism.mjs";
import { UP } from "../tools/polysim/transcript.mjs";

test("Hold takes the last applied mask and Throttle overrides every subsequent key", () => {
  const own=Uint8Array.of(1,2,11,4,3);
  const expected=own.slice();
  assert.deepEqual([...simpleInput(own,3,7,"hold")], [1,2,11,11,11,11,11]);
  assert.deepEqual([...simpleInput(own,3,7,"throttle")], [1,2,11,UP,UP,UP,UP]);
  assert.deepEqual(own,expected);
  assert.throws(()=>simpleInput(own,0,7,"hold"));
  assert.throws(()=>simpleInput(own,4,4,"throttle"));
  assert.throws(()=>simpleInput(own,3,7,"unknown"));
});

test("planned differences count ticks once even when three control bits change", () => {
  const a=Uint8Array.of(1,2,3,4,5,6,7);
  const b=Uint8Array.of(0,3,3,3,5,7,0);
  assert.equal(tickDifferences(a,b,2,3),1);
  assert.equal(tickDifferences(a,b,2,4),2);
  assert.equal(tickDifferences(a,b,2,5),3);
  assert.equal(tickDifferences(a,b,4,0),0);
  assert.throws(()=>tickDifferences(a,b.subarray(0,4),2,3));
});

const pool = (...codes)=>codes.map(v=>Uint8Array.from(v));

test("an unmatched full action can match a shorter prefix in either comparison pool", () => {
  const base=pool([1,2,3],[2,3,1],[2,1,0]);
  const clock=pool([1,2,3],[2,3,1],[2,2,4]);
  const edited=pool([1,2,3],[2,3,1],[2,2,3]);
  assert.deepEqual(auditChoice(base,edited,clock,2,3), {
    changed:1,different:1,unique:1,outsideBase:true,outsideClock:true,neither:true
  });
  assert.deepEqual(auditChoice(base,edited,clock,2,2), {
    changed:1,different:1,unique:1,outsideBase:true,outsideClock:false,neither:false
  });
  assert.equal(auditChoice(base,edited,clock,2,1).outsideBase,false);
  assert.equal(auditChoice(base,edited,clock,-1,0).neither,false);
  assert.throws(()=>auditChoice(base,edited,clock,1,0));
  assert.throws(()=>auditChoice(base,edited,clock,-1,1));
  assert.throws(()=>auditChoice(base,edited,clock,1,4));
});

test("membership is by value anywhere in the pool, not by proposal index", () => {
  const base=pool([0],[1],[2],[1]);
  const changed=pool([0],[1],[3],[3]);
  const clock=pool([0],[1],[3],[4]);
  const v=auditChoice(base,changed,clock,3,1);
  assert.equal(v.unique,1);
  assert(v.outsideBase && !v.outsideClock && !v.neither);
  assert(!auditChoice(base,pool([0],[1],[1],[2]),clock,3,1).outsideBase);
});

test("the shadow pools replay the Pulse draws at the same clock without advancing them", () => {
  const pulse=proposalFor("pulse");
  for(const n of [1000,489,12]) {
    const local=rng(113), other=rng(113), input=new Uint8Array(n).fill(3);
    const source=new Uint8Array(n).fill(1);
    const {base,partner,clock}=replayEdits(pulse,local,input,source,source);
    assert.equal(base.length,129);
    assert.deepEqual(partner,clock);
    assert.deepEqual(partner.slice(0,65),base.slice(0,65));
    for(let i=1;i<=128;i++) {
      const expected=input.slice();
      pulse(other,expected,0,n);
      assert.deepEqual(base[i],expected);
    }
    assert.equal(local(),other());
    assert(input.every(x=>x===3) && source.every(x=>x===1));
  }
});

function stub(cp,extended=false) {
  const state=new ArrayBuffer(227), v=new DataView(state);
  v.setUint8(11,extended?2:0);
  v.setUint16(extended?15:12,cp,true);
  v.setFloat32(extended?41:38,1,true);
  return state;
}

test("stops use the next checkpoint and strict deadline even for the extended record", () => {
  for(const extended of [false,true]) {
    const car={frames:42,state:stub(1,extended)};
    assert.deepEqual(readStop(car,[12,42]),{cp:1,at:42,cutoff:42,late:false});
    assert.deepEqual(readStop(car,[12,41]),{cp:1,at:42,cutoff:41,late:true});
    assert.deepEqual(readStop(car,[12]),{cp:1,at:42,cutoff:null,late:false});
  }
});

test("removing a cutoff rescues a first pool in a constructed example, keeping the finish cap", () => {
  function simulate(sweep,cutoffs,finish) {
    const state=stub(0), car={frames:0,hasFinished:false,state};
    const sim=meter({
      createCar: ()=>car, deleteCar() {},
      step(c) {
        c.frames++;
        c.hasFinished=c.frames===finish;
        return c.state;
      },
      snapshot: c=>({...c}),
      restore: (snapshot,c)=>Object.assign(c,snapshot)
    });
    const n=700, ref={frames:n,keys:new Uint8Array(2048).fill(1),crossings:[],
      pos:new Float64Array(3*n),heading:new Float64Array(n),speed:new Float64Array(n)};
    const opts={...config(ref),cpLimits:cutoffs};
    const reset=sim.restore, stops=[];
    let j=0;
    sim.restore=(value,c)=>{
      if(j++) stops.push(readStop(c,cutoffs));
      reset(value,c);
    };
    const path=sweep(sim,car,ref,ref.keys.slice(),opts,rng(17),()=>0);
    return {path,stops,finished:car.hasFinished,t:car.frames};
  }
  const blocked=simulate(original,[21],700);
  assert.equal(blocked.stops.length,129);
  assert(blocked.stops.every(q=>q.late && q.at===22 && q.cp===0));
  assert.equal(blocked.path[0].steps,129*22);
  assert.equal(blocked.path[0].index,-1);
  assert.equal(blocked.t,0);
  assert.deepEqual(simulate(relaxed,[21],700),blocked);
  const successful=simulate(relaxed,[],700);
  assert(successful.finished && successful.t===700);
  assert.deepEqual(successful,simulate(original,[],700));
  const missed=simulate(relaxed,[],1001);
  assert(!missed.finished && missed.t===1000);
  assert(missed.stops.every(q=>q.at===1000 && !q.late));
});

import { summarizeOffers } from "../tools/polysim/acg_first_offers.mjs";

test("offered controls exclude duplicates, shadow controls, and truncated scores from viability", () => {
  const data={
    base:pool([1],[2],[3],[3],[4],[5]),
    clock:pool([1],[2],[7],[3],[3],[4]),
    partner:pool([1],[2],[6],[6],[7],[8])
  };
  const a=summarizeOffers(data,[4,2,3,3,1,Infinity],4);
  assert.deepEqual(a,{
    slots:3,distinct:2,finite:1,beatsAligned:1,
    sharedMinimum:false,exclusiveMinimum:false,chosenExclusive:false,alignedSurvived:true,totalFinite:5
  });
  const b=summarizeOffers(data,[2,1,1,1,2,2],1);
  assert(b.sharedMinimum && !b.exclusiveMinimum && !b.chosenExclusive);
  const c=summarizeOffers(data,[3,2,1,1,1,2],2);
  assert(c.sharedMinimum && !c.exclusiveMinimum && c.chosenExclusive);
  const d=summarizeOffers(data,[Infinity,3,1,1,2,4],2);
  assert(!d.sharedMinimum && d.exclusiveMinimum && d.chosenExclusive && d.beatsAligned===2);
  assert.throws(()=>summarizeOffers(data,[4,2,3,4,1,Infinity],4));
  assert.throws(()=>summarizeOffers(data,[2,1,1,1,2,2],2));
});

test("an exclusively available proposal pool can have no finite exclusive action", () => {
  const pools={base:pool([0],[1],[2]),clock:pool([0],[1],[3]),partner:pool([0],[1],[4])};
  const m=summarizeOffers(pools,[1,1,Infinity],0);
  assert.equal(m.distinct,1);
  assert.equal(m.finite,0);
  assert(!m.sharedMinimum && !m.exclusiveMinimum && !m.chosenExclusive);
  const n=summarizeOffers({...pools,partner:pools.clock},[0,1,0],0);
  assert.equal(n.distinct,0);
  assert.equal(n.finite,0);
});
