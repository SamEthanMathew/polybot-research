// Synthetic recordings and simulator, without loading any track or private file.
import assert from "node:assert/strict";
import test from "node:test";
import {run as source} from "../tools/acg_blocks.mjs";
import {run,validateInput} from "../tools/acg_mixed_guides.mjs";
import {sha} from "../tools/polysim/acg_penalty.mjs";
import {CONTROLS} from "../tools/polysim/transcript.mjs";

function fixture(kind="finish", receiver="standard", order="OB", b=1000) {
  const stop=b+8000, T=stop+50, later=T+100;
  const input = new Uint8Array(60000), pair={};
  for (const arm of ["standard","once"]) {
    const length=arm==="once" ? later : T;
    const recording=input.slice(0,length);
    if (arm==="once") {
      recording[b-1]=8;
      recording[b+3999]=9;
      recording[b+4000]=9;
      recording.fill(1,stop);
    }
    pair[arm]={arm,track:"fixture",replicate:2,first_split:b-1000,base_ms:T,finish_ms:length,
      source_sha256:sha(input.subarray(0,T)),input_sha256:sha(recording),recording,verified:true};
  }
  const task={track:"fixture",replicate:2,receiver,order,b,pair,cap:20_000_000,stream:870_000_000};
  let created=0;
  const finish = kind==="locked" ? b+4040 : kind==="finish" ? T : null;
  const sim={
    api:{Recording:class {
      constructor(){this.data=[];}
      recordFrame(i,c){this.data[i]=+c.up + 2*c.right + 4*c.down + 8*c.left;}
      serialize(){return new Uint8Array(this.data);}
    }},
    recordingControls:tape=>({getControls:i=>CONTROLS[tape[i]]}),
    createCar:()=>({id:++created,frames:0,hasFinished:false,state:null}),
    deleteCar:()=>{},
    snapshot:car=>({...car}),
    restore:(saved,car)=>Object.assign(car,saved),
    verify:(_track,tape,n)=>finish===n && n===tape.length,
    step(car,c){
      const tick=++car.frames, reference=car.id<=3;
      car.hasFinished=tick===(reference ? (car.id===3 ? later : T) : finish);
      car.state=new ArrayBuffer(227);
      const state=new DataView(car.state);
      state.setFloat32(14,tick+(c.left ? 0.1 : 0),true);
      state.setFloat32(38,1,true);
      const cp=kind==="deadline" ? b+2030 : kind==="empty" ? b+6020 : 99999;
      if(reference && tick>=cp+(car.id===3 ? 100 : 0)) state.setUint16(12,1,true);
      return car.state;
    },
  };
  return {task,env:{sim,track:{},keys:input,frames:T}};
}

function trial(guide,...args) {
  const {task,env}=fixture(...args);
  return guide==="source" ? source(task,env) : run({...task,guide},env);
}

test("only fixed generated guides enter the new child",()=>{
  const {task}=fixture();
  validateInput({...task,guide:"standard"});
  validateInput({...task,guide:"once"});
  for(const wrong of [{guide:"source"},{guide:null},{mode:"mixed"},{order:"OO"},{h:8000},
                      {source_result:{}},{choice:"once"},{cap:21000000},{receiver:"source"}]) {
    assert.throws(()=>validateInput({...task,guide:"once",...wrong}));
  }
});

test("matching guide repeats the original history and complete search apart from timing",()=>{
  for(const [receiver,order,b] of [["standard","OB",4000],["once","BO",1000]]) {
    const first=trial("source","finish",receiver,order,b);
    const second=trial("standard","finish",receiver,order,b);
    for(const row of [first,second]) for(const k of ["guide","cpu_us","wall_ms"]) delete row[k];
    assert.deepEqual(second,first);
  }
});

test("a different guiding lap changes the unused controls only after release",()=>{
  const first=trial("source"), second=trial("once");
  assert.deepEqual(Object.keys(second).sort(),Object.keys(first).sort());
  assert.equal(second.guide_ms,first.guide_ms+100);
  assert.notEqual(second.guide_sha256,first.guide_sha256);
  assert.equal(second.reference_ticks,first.base_ms*3+100);
  for(const k of ["handoff","choice","source_blocks_sha256","lock_sha256","draws","checkpoint_limits"]) {
    assert.deepEqual(second[k],first[k]);
  }
  const release=second.b+8000;
  assert.deepEqual(second.recording.subarray(0,release),first.recording.subarray(0,release));
  assert.equal(second.path[0].index,0);
  assert.equal(second.path[0].draws,first.path[0].draws);
  assert.notEqual(second.input_sha256,first.input_sha256);
  assert.equal(second.finish_ms,first.finish_ms);
});

test("starting deadline and cap remain fixed even for a longer guide with a later checkpoint",()=>{
  for(const [kind,stage,end,steps] of [
    ["deadline","deadline",5031,0],["locked","finish",5040,0],
    ["empty","no_candidate",9000,129*21],["limit","limit",9350,130*350],
  ]) {
    const row=trial("once",kind), prior=trial("source",kind);
    assert.equal(row.terminal,stage);
    assert.equal(row.end_frame,end);
    assert.equal(row.limit_ms,9350);
    assert.deepEqual(row.handoff,prior.handoff);
    assert.deepEqual(row.checkpoint_limits,prior.checkpoint_limits);
    assert.equal(row.ticks,row.reference_ticks+row.handoff.frame+steps);
    assert.equal(row.actual_borrowed_ticks,prior.actual_borrowed_ticks);
    if (!steps) {
      assert.equal(row.prefix_through_handoff_matches_guide,null);
      assert.equal(row.choice,null);
      assert.equal(row.input_sha256,prior.input_sha256);
    }
    if (kind==="deadline") assert.equal(row.end_frame,row.checkpoint_limits[0]+1);
  }
});
