import assert from "node:assert/strict";
import test from "node:test";
import {choose, observeSegment} from "../tools/acg_fallback_policy.mjs";
import {drive} from "../tools/polysim/repair.mjs";
import {selectBeam} from "../tools/polysim/search_g1.mjs";

test("an ordinary winner always takes precedence, including ties", () => {
  const data = [
    {score:Infinity,short:-200},
    {score:11,short:20},
    {score:11,short:10},
    {score:14,short:0},
  ];
  assert.deepEqual(choose(data),{ordinary:1,short:0,index:1,longCount:3,shortCount:4});
  for (const x of data) x.score = Infinity;
  assert.deepEqual(choose(data),{ordinary:-1,short:0,index:0,longCount:0,shortCount:4});
  data[0].short = null;
  data[1].short = 0;
  assert.equal(choose(data).index,1);
  for (const x of data) x.short = null;
  assert.equal(choose(data).index,-1);
});

test("the width-one ordinary index matches search_g1 even with duplicate actions", () => {
  for (let k = 0; k < 130; k++) {
    const variants = Array.from({length:129}, (_,i) => ({index:i, parent:0, keys:[i%7],
      score:i<k ? Infinity : (i*7+k)%12, short:(i*37)%15}));
    assert.equal(choose(variants).ordinary,selectBeam(variants,1)[0]?.index ?? -1);
  }
});

test("collect the commitment score while preserving an uninterrupted drive", () => {
  let ticks = 0, calls = 0;
  const car = {frames:0,hasFinished:false,state:null};
  const sim = {step(c) {
    c.frames++;
    ticks++;
    c.state = new Uint8Array(227);
    return c.state;
  }};
  const meter = observeSegment(sim,4,c => { calls++; return c.frames+2; },() => false);
  const applied = new Uint8Array(10);
  let turn = 0;
  drive(meter,car,()=>(turn++%8),applied,10);
  assert.deepEqual([ticks,calls,meter.shortScore(),turn],[10,1,6,10]);
  assert.deepEqual([...applied],[0,1,2,3,4,5,6,7,0,1]);
});

test("no commitment score before the endpoint except a finish", () => {
  const car={frames:0,hasFinished:false};
  const sim={step(c) { c.frames++; return 10; }};
  const meter=observeSegment(sim,4,()=>42,()=>false);
  meter.step(car,0);
  assert.equal(meter.shortScore(),null);
  car.hasFinished=true;
  meter.step(car,0);
  assert.equal(meter.shortScore(),42);
  car.hasFinished=false;
  const unexpected=observeSegment(sim,3,()=>0,()=>true);
  assert.throws(()=>unexpected.step(car,0));
});
