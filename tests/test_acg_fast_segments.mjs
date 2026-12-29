// In-memory synthetic examples only. No runtime or private recordings.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import test from "node:test";
import {run, validateInput} from "../tools/acg_fast_segments.mjs";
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
    pair[arm]={arm,stream:882000000,cap:27_000_000,prefix_sha256:sha(tapes.source.subarray(0,b-1000)),track:"summer-5",first_split:b-1000,replicate:0,base_ms:T,finish_ms:T,verified:true,
      source_sha256:sha(tapes.source.subarray(0,T)),input_sha256:sha(recording),recording};
  }
  const task={pair,track:"summer-5",replicate:0,receiver,order,b,cap:27_000_000,stream:883000000};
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


const all=Array.from({length:16},(_,i)=>i.toString(2).padStart(4,"0").replaceAll("0","A").replaceAll("1","B"));
const extra=all.filter(v=>v[0]!==v[1]||v[2]!==v[3]);

test("reuse both the fastest reference loader and the sealed four-position search",()=>{
  const body=(name,start,end)=>{
    const t=readFileSync(new URL("../tools/acg_"+name+".mjs",import.meta.url),"utf8");
    assert(t.includes(start) && t.includes(end));
    return t.slice(t.indexOf(start),t.indexOf(end)).trim();
  };
  const search = n=>body(n,"export function run(","if (process.argv[1]");
  const guide = (n,end)=>body(n,"async function environment(name)",end);
  assert(search("segments").length>2800);
  assert.equal(search("segments"), search("fast_segments"));
  assert.equal(guide("fast_reference","function checkSourceCrossings"),guide("fast_segments","export function run("));
});

test("reject the four old windows and the earlier study parameters",()=>{
  const {task}=fake();
  for (const order of all) {
    if (extra.includes(order)) validateInput({...task,order});
    else assert.throws(()=>validateInput({...task,order}));
  }
  for (const r of [{stream:870000000},{b:1001},{cap:20_000_000},{replicate:8},{track:"desert-3"},
    {event:"play"},{order:"AABA\n"},{order:"OB"},{receiver:"B"}]) {
    assert.throws(()=>validateInput({...task,...r}));
  }
  for (const r of [{cap:999},{stream:882000001},{prefix_sha256:"test"}]) {
    assert.throws(()=>validateInput({...task,pair:{...task.pair,once:{...task.pair.once,...r}}}));
  }
});

test("reciprocal conditions differ only at the assigned slots before search",()=>{
  for (const f of ["AA","BB"]) {
    const results=[];
    for (const receiver of ["standard","once"]) {
      for (const order of ["AB"+f,"BA"+f]) {
        const {task,env}=fake(2000,receiver,order);
        const r=run(task,env);
        assert.equal(r.planned_borrowed_ticks,r.actual_borrowed_ticks);
        assert.equal(r.planned_changed_ticks,r.actual_changed_ticks);
        results.push(r);
      }
    }
    for (const k of ["draws","guide_sha256","reference_ticks","finish_ms"]) {
      assert.equal(new Set(results.map(r=>r[k])).size,1);
    }
    for (let i=0;i<2;i++) {
      assert.equal(results[i].lock_sha256,results[i+2].lock_sha256);
      assert.notEqual(results[i].prefix_sha256,results[i+2].prefix_sha256);
    }
  }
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
