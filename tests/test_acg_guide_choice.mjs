import assert from "node:assert/strict";
import test from "node:test";
import {order, rank, recommend} from "../tools/acg_guide_choice.mjs";

function stateAt(tick=5, speed=10, cp=1) {
  const state=new ArrayBuffer(227), view=new DataView(state);
  view.setFloat32(7,speed*3.6,true);
  view.setUint16(12,cp,true);
  view.setFloat32(38,1,true);
  return {frames:tick,state,hasFinished:false};
}

function guide({frames=10, best=[4], displacement=0, angle=0, speed=10, checkpoint=5}={}) {
  const pos = new Float64Array(3*frames).fill(5);
  for (const i of best) pos.set([displacement,0,0],3*i);
  return {frames,pos,heading:new Float64Array(frames).fill(angle),speed:new Float64Array(frames).fill(speed),
    crossings:[checkpoint]};
}
function all(g) { return Object.fromEntries(order.map(name=>[name,g])); }

test("exact ties follow the fixed role-independent priority",()=>{
  const shared=recommend(stateAt(),all(guide()),false);
  assert.deepEqual(shared.by_score,{guide:"source",ties:3});
  assert.deepEqual(shared.by_time,{guide:"source",ties:3});
  assert.equal(shared.scores.standard.value,0);
  const entries={once:{x:1},standard:{x:1},source:{x:2}};
  assert.deepEqual(rank(entries,"x"),{guide:"standard",ties:2});
});

test("duration can disagree with the estimated finish and checkpoint disagreement is only recorded",()=>{
  const shared=recommend(stateAt(),{source:guide({displacement:1}),standard:guide({frames:12,checkpoint:6}),
    once:guide({frames:11,angle:2})},false);
  assert.deepEqual(shared.by_score,{guide:"standard",ties:1});
  assert.deepEqual(shared.by_time,{guide:"source",ties:1});
  assert.equal(shared.scores.standard.same_checkpoint,false);
  assert.equal(shared.scores.once.same_checkpoint,true);
  assert.equal(shared.scores.source.estimate,110);
  assert.equal(shared.scores.standard.estimate,12);
  assert.equal(shared.scores.once.estimate,21);
});

test("earliest matching row, lag, heading wrapping, signed speed and progress at that row",()=>{
  const equal=all(guide({best:[1,4], displacement:.25, angle:359, speed:12,checkpoint:2}));
  const score=recommend(stateAt(),equal,false).scores.source;
  assert.deepEqual(score,{duration:10,matched_tick:2,lag:3,checkpoint:1,same_checkpoint:true,distance_m:.25,
    heading_deg:1,signed_deficit_mps:2,value:73,estimate:83});
  assert.equal(recommend(stateAt(5,13),equal,false).scores.source.value,33);
});

test("exclude out-of-window rows, include exact boundary, leave state unchanged",()=>{
  const ref=guide({frames:9000,best:[0,1,8001]});
  const car=stateAt(4002), previous=structuredClone(car);
  const first=recommend(car,all(ref),false);
  assert.equal(first.scores.source.matched_tick,2);
  assert.deepEqual(car,previous);
  assert.deepEqual(first,recommend(car,all(ref),false));
});

test("early exits and finishes never use the terminal sentinel as a guide recommendation",()=>{
  assert.equal(recommend(stateAt(),{},true),null);
  const car={...stateAt(),hasFinished:true};
  assert.equal(recommend(car,{},true),null);
  assert.throws(()=>recommend(car,all(guide()),false));
  assert.throws(()=>rank(all({x:NaN}),"x"));
});
