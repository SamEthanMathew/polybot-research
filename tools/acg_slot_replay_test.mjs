// Synthetic checks only. No engine initialization, private inputs, or network.
import assert from "node:assert/strict";
import {test} from "node:test";
import {advance, choose, closest, metrics, observation, partition, poolData, rollout}
  from "./acg_slot_replay_core.mjs";
import {recordBody, recordHash} from "./acg_slot_replay_payload.mjs";
import {rng} from "./polysim/edits.mjs";
import {pulseWindow} from "./polysim/pulse.mjs";

function state(cp=0, speed=0) {
  const s = new ArrayBuffer(227), v = new DataView(s);
  v.setUint16(12,cp,true);
  v.setFloat32(7,speed,true);
  v.setFloat32(38,1,true);
  return s;
}

const point = x => ({x,y:0,z:0,heading:0,speed:0});
const car = () => ({state:state(),frames:1,hasFinished:false});
function synthetic(crossAt=Infinity) {
  return {
    ref: {reference:Uint8Array.from({length:12},(_,i)=>i), points:[point(0),point(2),point(4)],
      deadlines:[2],t:12},
    guard:true,
    step(c) {
      c.frames++;
      const pending = Number(c.frames >= crossAt);
      c.state=state(pending);
      return pending;
    },
  };
}

test("nearest reference ties, bounded search and signed lag", () => {
  assert.deepEqual(closest([point(-1),point(1)],point(0),0,1),{row:0,distance:1});
  assert.deepEqual(closest([point(-1),point(1)],point(0),1,0),{row:1,distance:1});
  const c = car();
  c.state = state(0,36);
  const result = metrics(c,{points:[point(2),{...point(0),speed:5,heading:359}]});
  assert.deepEqual(result,{lag:-1,heading:1,speed_deficit:-5,distance:0,value:4});
});

test("guard uses pending checkpoint after the step, including a late crossing", () => {
  const c=car(), normal=synthetic();
  advance(normal,c,7,()=>0,true);
  assert.deepEqual(observation(normal,c),{at:3,cp:0,cutoff:2,late:true});
  const bypass=synthetic(3), fresh=car();
  assert.deepEqual(advance(bypass,fresh,7,()=>0,true),[{cp:0,frame:3}]);
  assert.equal(fresh.frames,7);
  const disabled=car();
  advance(normal,disabled,7,()=>0,false);
  assert.equal(disabled.frames,7);
});

test("expiry exactly at endpoint still scores, earlier expiry rejects", () => {
  const job=synthetic();
  const exact=rollout(job,car(),0,3,3);
  assert(exact.slot.endpoint_expiry && Number.isFinite(exact.slot.score));
  const prior=rollout(job,car(),0,6,8);
  assert.equal(prior.slot.score,null);
  assert.equal(prior.slot.used,2);
  assert.deepEqual(prior.segment.subarray(2),job.ref.reference.subarray(3,6));
});

test("edited tail can change the planned segment without changing any simulated action", () => {
  const job=synthetic();
  job.edit = baseline => {
    const copy=baseline.slice();
    copy[copy.length-1]^=1;
    return copy;
  };
  const slots=[],segments=[];
  for (let index=0;index<129;index++) {
    const {slot,segment}=rollout(job,car(),index,6,8,segments[0]);
    slots.push(slot);
    segments.push(segment);
  }
  const summary=poolData(slots,segments);
  assert.equal(summary.tail_only,128);
  assert.equal(summary.planned_count,2);
  assert.equal(summary.executed_count,1);
  assert.equal(summary.winner,-1);
  assert.equal(summary.finite,0);
});

test("first finite minimum wins, exact duplicate segments share a label", () => {
  assert.equal(choose([{score:null,index:0},{score:-2,index:1},{score:-2,index:2}]),1);
  assert.deepEqual(partition([Buffer.alloc(1),Buffer.alloc(2),Buffer.alloc(1)]),[0,1,0]);
});

test("Pulse edits on isolated segments agree with absolute buffer coordinates", () => {
  for (const n of [1,13,65,127,412,1000]) {
    const full=Uint8Array.from({length:3100},(_,i)=>(i*7+3)%16);
    const before=full.slice(0,2000), after=full.slice(2000+n);
    const local=full.slice(2000,2000+n);
    const r=rng(315), s=rng(315);
    for (let j=0;j<128;j++) {
      pulseWindow(r,full,2000,2000+n);
      pulseWindow(s,local,0,n);
      assert.deepEqual(full.subarray(2000,2000+n),local);
    }
    assert.deepEqual(before,full.subarray(0,2000));
    assert.deepEqual(after,full.subarray(2000+n));
    assert.equal(r(),s());
  }
});

test("the decoder includes the final control byte but excludes identifier and trailing bytes", () => {
  for (let wheels=0;wheels<=4;wheels++) for (const finish of [0,1]) for (let impacts=0;impacts<=4;impacts++) {
    const c=car(), bytes=new Uint8Array(c.state);
    bytes[11]=((1 << wheels)-1)*8 + 2*finish;
    bytes[42+3*finish]=impacts;
    const end=112+3*finish+4*impacts+24*wheels;
    assert.equal(recordBody(c).length,end-4);
    const hash=recordHash(c);
    bytes[0]=123;
    bytes.fill(255,end);
    assert.equal(hash,recordHash(c));
    bytes[end-1]^=1;
    assert.notEqual(hash,recordHash(c));
  }
});
