// Synthetic controls only. No imported game data or archived jobs.
import assert from "node:assert/strict";
import test from "node:test";
import {exposure, mix, run, validateInput} from "../tools/acg_blocks.mjs";
import {sha} from "../tools/polysim/acg_penalty.mjs";
import {CONTROLS} from "../tools/polysim/transcript.mjs";

function sources(b) {
  const source = new Uint8Array(60000);
  const standard = source.slice(), once = source.slice();
  once[b-1] = 8;
  for (const i of [0,3999,4000,4049,7999]) once[b+i] = 9;
  standard[b+8000] = 8; // the first tick after the window must never be copied
  return {source,standard,once};
}

function fake(b=1000, receiver="standard", order="BO", behavior="normal") {
  const tapes = sources(b);
  const T=b+8050, pair={};
  for (const arm of ["standard","once"]) {
    const recording=tapes[arm].slice(0,T);
    pair[arm]={arm,track:"test",first_split:b-1000,replicate:0,base_ms:T,finish_ms:T,verified:true,
      source_sha256:sha(tapes.source.subarray(0,T)),input_sha256:sha(recording),recording};
  }
  const task={pair,track:"test",replicate:0,receiver,order,b,cap:20_000_000,stream:870000000};
  let count=0;
  const terminal = behavior==="locked" ? b+4040 : T;
  const sim={
    api:{Recording:class {
      constructor() {this.inputs=[];}
      recordFrame(t,c) {this.inputs[t]=+c.up + 2*c.right + 4*c.down + 8*c.left;}
      serialize() {return new Uint8Array(this.inputs);}
    }},
    recordingControls:tape=>({getControls:i=>CONTROLS[tape[i]]}),
    createCar:()=>({index:++count,frames:0,hasFinished:false,state:null}),
    deleteCar:()=>{},
    snapshot:c=>({...c}), restore:(old,c)=>Object.assign(c,old),
    verify:(_track,tape,n)=>n===terminal && tape.length===n,
    step(c,controls) {
      ++c.frames;
      const reference = c.index<=3;
      c.hasFinished=reference ? c.frames === T : !["empty","limit","early"].includes(behavior) && c.frames===terminal;
      c.state=new ArrayBuffer(227);
      const view=new DataView(c.state);
      view.setFloat32(14,c.frames+(controls.left ? 0.1 : 0),true);
      view.setFloat32(38,1,true);
      const cp = behavior==="early" ? b+2030 : behavior==="empty" ? b+6020 : 99999;
      if (reference && c.frames>=cp) view.setUint16(12,1,true);
      return c.state;
    },
  };
  return {task,env:{sim,track:{},keys:tapes.source,frames:T},tapes};
}

test("reject pure orders, alternate guides, leaked outcomes and invalid caps", () => {
  const {task}=fake();
  validateInput(task);
  for (const edit of [{order:"BB"}, {order:"OO"}, {guide:"once"}, {receiver:"source"}, {finish_ms:1},
                      {b:1010}, {replicate:8}, {stream:820000000}, {cap:19999999}]) {
    assert.throws(()=>validateInput({...task,...edit}));
  }
});

test("same mixture on opposite prefixes and no donor tick after release at all four cuts", () => {
  for (const b of [1000,2000,3000,4000]) {
    const src=sources(b);
    for (const r of ["standard","once"]) {
      const other = r==="standard" ? "once" : "standard";
      const ob=mix(src,r,"OB",b), bo=mix(src,other,"BO",b);
      assert.notEqual(ob.info.prefix_sha256,bo.info.prefix_sha256);
      assert.equal(ob.info.lock_sha256,bo.info.lock_sha256);
      assert.deepEqual(ob.info.block_sha256,bo.info.block_sha256);
      assert.deepEqual(ob.assigned.subarray(0,b+4000),src[r].subarray(0,b+4000));
      assert.deepEqual(ob.assigned.subarray(b+4000,b+8000),src[other].subarray(b+4000,b+8000));
      assert.deepEqual(ob.assigned.subarray(b+8000),src.source.subarray(b+8000));
      assert.deepEqual(ob.info.between_tape_changes,[2,3]);
      assert.equal(ob.info.planned_changed_ticks,3);
      assert.equal(bo.info.planned_changed_ticks,2);
    }
  }
});

test("an identical block is retained, and partial exposure excludes the next tick", () => {
  const b=1000, src=sources(b);
  src.once.fill(0,b,b+4000);
  const {assigned,info}=mix(src,"standard","OB",b);
  assert.equal(info.lock_sha256,info.windows_sha256.once);
  for (const [elapsed,borrowed,changed] of [[0,0,0],[4000,0,0],[4001,1,1],[4049,49,1],[4050,50,2],[8000,4000,3]]) {
    const current=exposure(src,assigned,"standard","OB",b,b+elapsed);
    assert.equal(current.actual_borrowed_ticks,borrowed);
    assert.equal(current.actual_changed_ticks,changed);
  }
});

test("both orders use all three traces and the same recovery draws with Source guidance", () => {
  const rows=["OB","BO"].map(order=>{
    const {task,env}=fake(4000,"once",order);
    return run(task,env);
  });
  for (const r of rows) {
    assert.equal(r.reference_ticks,3*r.base_ms);
    assert.equal(r.actual_borrowed_ticks,4000);
    assert.equal(r.handoff.frame,12000);
    assert.equal(r.finish_ms,12050);
    assert.equal(r.path.length,1);
    assert.equal(r.path[0].steps,130*50);
    assert.equal(r.path[0].index,0);
    assert.equal(r.ticks,r.reference_ticks+12000+130*50);
    assert.equal(r.guide,"source");
    assert(r.verified && r.recording);
  }
  assert.equal(rows[0].draws,rows[1].draws);
  assert.equal(rows[0].path[0].draws,rows[1].path[0].draws);
});

test("playback exits, empty candidate pools, and limit failures retain distinct charges", () => {
  for (const [type,stage,delta,steps,borrowed] of [
    ["early","deadline",4031,0,31],
    ["locked","finish",4040,0,40],
    ["empty","no_candidate",8000,129*21,4000],
    ["limit","limit",8350,130*350,4000],
  ]) {
    const {task,env}=fake(1000,"standard","OB",type);
    const r=run(task,env);
    assert.equal(r.terminal,stage);
    assert.equal(r.end_frame,1000+delta);
    assert.equal(r.actual_borrowed_ticks,borrowed);
    assert.equal(r.ticks,r.reference_ticks+r.handoff.frame+steps);
    assert.equal(r.path.length,steps ? 1 : 0);
    assert.equal(r.choice===null,!steps);
    assert.equal("recording" in r,type==="locked");
    if (type==="empty") assert.equal(r.path[0].index,-1);
    if (type==="early") assert.equal(r.handoff.frame,r.checkpoint_limits[0]+1);
  }
});
