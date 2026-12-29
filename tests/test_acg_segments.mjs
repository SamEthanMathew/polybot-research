// Synthetic controls only. No imported game data or archived jobs.
import assert from "node:assert/strict";
import test from "node:test";
import {exposure, mix, run, validateInput} from "../tools/acg_segments.mjs";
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

function fake(b=1000, receiver="standard", order="BAAB", behavior="normal") {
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

import {readFileSync} from "node:fs";
import {mix as previous} from "../tools/acg_blocks.mjs";
const supplier={A:"standard",B:"once"};
const all=Array.from({length:16},(_,i)=>i.toString(2).padStart(4,"0").replaceAll("0","A").replaceAll("1","B"));
const extra=all.filter(v=>v[0]!==v[1]||v[2]!==v[3]);

test("the actual search routine remains byte-identical to the sealed coarse worker",()=>{
  const read=n=>readFileSync(new URL("../tools/acg_"+n+".mjs",import.meta.url),"utf8").split("export function run(")[1];
  const old=read("blocks");
  assert(old.length>2800);
  assert.equal(old,read("segments"));
});

test("accept all twelve new choices only",()=>{
  assert.equal(extra.length,12);
  const {task}=fake();
  for (const order of extra) validateInput({...task,order});
  for (const order of ["AAAA","AABB","BBAA","BBBB","BAA","ABCD","OOBO","AAAB\n",null,1,["ABBB"]])
    assert.throws(()=>validateInput({...task,order}));
  for (const args of [{guide:"standard"},{receiver:"source"},{b:1500},{finish_ms:32},{cap:10000000}])
    assert.throws(()=>validateInput({...task,...args}));
});

test("absolute assignments agree across recipients, reconstruct anchors and respect both endpoints",()=>{
  for (const b of [1000,2000,3000,4000]){
    const src=sources(b);
    src.once[b+1999]=1;
    src.once[b+2000]=2;
    src.once[b+5999]=3;
    src.once[b+6000]=4;
    const ob=previous(src,"standard","OB",b),bo=previous(src,"standard","BO",b);
    for (const order of extra){
      const a=mix(src,"standard",order,b), z=mix(src,"once",order,b);
      assert.deepEqual(a.assigned.subarray(b),z.assigned.subarray(b));
      assert.notEqual(a.info.prefix_sha256,z.info.prefix_sha256);
      assert.deepEqual(a.info.source_halves_sha256,ob.info.source_blocks_sha256);
      assert.equal(a.info.anchors_sha256.AABB,ob.info.lock_sha256);
      assert.equal(z.info.anchors_sha256.BBAA,bo.info.lock_sha256);
      assert.equal(a.info.planned_borrowed_ticks+z.info.planned_borrowed_ticks,8000);
      assert.equal(a.info.planned_changed_ticks+z.info.planned_changed_ticks,9);
      for (const [target,which] of [[a,"standard"],[z,"once"]]){
        assert.deepEqual(target.assigned.subarray(0,b),src[which].subarray(0,b));
        assert.deepEqual(target.assigned.subarray(b+8000),src.source.subarray(b+8000));
        for (let i=0;i<8000;i++)assert.equal(target.assigned[b+i],src[supplier[order[Math.floor(i/2000)]]][b+i]);
        for (const n of [0,1,1999,2000,2001,4000,4001,5999,6000,8000]){
          const r=exposure(src,target.assigned,which,order,b,b+n);
          let count=0,changed=0;
          for (let i=0;i<n;i++){
            if(supplier[order[Math.floor(i/2000)]]!==which) count++;
            if(target.assigned[b+i]!==src[which][b+i]) changed++;
          }
          assert.equal(r.actual_borrowed_ticks,count);
          assert.equal(r.actual_changed_ticks,changed);
        }
      }
    }
  }
});

test("identical two-second supplier slices leave all labels intact",()=>{
  const b=1000, src=sources(b);
  src.once.fill(0,b+4000,b+6000);
  const x=mix(src,"standard","AABA",b);
  assert.equal(x.info.lock_sha256,x.info.anchors_sha256.AAAA);
  assert.equal(x.info.planned_changed_ticks,0);
  assert.equal(x.info.planned_borrowed_ticks,2000);
  assert.equal(x.info.source_blocks_sha256.standard[2],x.info.source_blocks_sha256.once[2]);
});

test("both patterns use all three traces and the same recovery draws with Source guidance", () => {
  const rows=["ABAB","BAAB"].map(order=>{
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
    ["empty","no_candidate",8000,129*21,2000],
    ["limit","limit",8350,130*350,2000],
  ]) {
    const {task,env}=fake(1000,"standard","AABA",type);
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
