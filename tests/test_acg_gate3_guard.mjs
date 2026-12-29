import test from 'node:test';
import assert from 'node:assert/strict';
import {trackDigest} from '../tools/acg_gate3_guard.mjs';
import {incumbentKeys, Ledger, tryImprove, verifyComplete} from '../tools/acg_gate3_sim.mjs';
import {onePass} from '../tools/acg_gate3_search.mjs';

class Recording {recordFrame() {} serialize() {return 'synthetic';}}
function fakeSimulator(finish=2) {
  return {
    api:{Recording,mod:{ccall(){}}}, mutateDuringStep:false, mutateDuringVerify:false,
    createCar(track) {return {frames:0,hasFinished:false,state:null,track};},
    deleteCar() {},
    verify(track) {if(this.mutateDuringVerify) track.config.offset++; return true;},
    step(car,controls) {
      car.frames++;
      if(this.mutateDuringStep) {car.track.config.offset++; this.mutateDuringStep=false;}
      car.hasFinished=controls.up || car.frames===finish;
      const state=new ArrayBuffer(227), bytes=new Uint8Array(state);
      if(car.hasFinished) bytes[11]=2;
      bytes[car.hasFinished?15:12]=car.hasFinished?1:0;
      new DataView(state).setFloat32(car.hasFinished?17:14,car.frames,true);
      car.state=state; return state;
    },
    snapshot(car) {return {...car,state:car.state?.slice(0)};},
    restore(saved,car) {Object.assign(car,saved,{state:saved.state?.slice(0)});},
  };
}
function setup() {
  const sim=fakeSimulator(), track={config:{offset:0,geometry:new Float32Array([1,2,3])}};
  const ledger=new Ledger(10,2), incumbent=verifyComplete(sim,track,new Uint8Array([0,0]),2,[2],2,ledger);
  return {sim,track,ledger,incumbent};
}

test('nested track fields and typed-array bytes are checked after incumbent verification',()=>{
  let {sim,track,incumbent}=setup();
  assert.deepEqual([...incumbentKeys(incumbent,sim,track,[2],2)],[0,0]);
  track.config.offset=3;
  assert.throws(()=>incumbentKeys(incumbent,sim,track,[2],2),/track contents changed/);
  ({sim,track,incumbent}=setup());
  track.config.geometry[1]=7;
  assert.throws(()=>incumbentKeys(incumbent,sim,track,[2],2),/track contents changed/);
});

test('replacement simulator methods are rejected rather than trusting object identity',()=>{
  const {sim,track,incumbent}=setup();
  sim.step=()=>new ArrayBuffer(227);
  assert.throws(()=>incumbentKeys(incumbent,sim,track,[2],2),/simulator interface changed/);
});

test('replacement of the nested engine ccall method is rejected',()=>{
  const {sim,track,incumbent}=setup();
  sim.api.mod.ccall=()=>{};
  assert.throws(()=>incumbentKeys(incumbent,sim,track,[2],2),/simulator interface changed/);
});

test('mutations during replay or verification do not issue a verified handle',()=>{
  let sim=fakeSimulator(), track={config:{offset:0}}, ledger=new Ledger(2,1);
  sim.mutateDuringStep=true;
  assert.throws(()=>verifyComplete(sim,track,new Uint8Array([0,0]),2,[2],2,ledger),/track contents changed/);
  assert.equal(ledger.verifierReserved,false); assert.equal(ledger.verifierCalls,0);
  sim=fakeSimulator(); track={config:{offset:0}}; ledger=new Ledger(2,1); sim.mutateDuringVerify=true;
  assert.throws(()=>verifyComplete(sim,track,new Uint8Array([0,0]),2,[2],2,ledger),/track contents changed/);
  assert.equal(ledger.verifierCalls,1);
});

test('unsupported hidden, accessor and shared track values fail closed',()=>{
  const hidden={}; Object.defineProperty(hidden,'x',{value:1});
  assert.throws(()=>trackDigest(hidden),/hidden properties/);
  assert.throws(()=>trackDigest({get x(){return 1;}}),/accessors/);
  assert.throws(()=>trackDigest({x:()=>0}),/unsupported track value/);
  assert.throws(()=>trackDigest(new Map()),/prototype/);
  assert.throws(()=>trackDigest({x:new Uint8Array(new SharedArrayBuffer(4))}),/shared track memory/);
});

test('unchanged track permits a strictly verified faster candidate',()=>{
  const {sim,track,ledger,incumbent}=setup();
  const result=tryImprove(sim,track,incumbent,new Uint8Array([1]),1,0,[2],2,ledger);
  assert.equal(result.reason,'improved'); assert.equal(result.incumbent.finish,1);
});

test('documented limitation: hidden mutable simulator state is not authenticated',()=>{
  const {sim,track,incumbent}=setup();
  sim.hiddenRuntimeState={changed:true};
  // This intentionally demonstrates why the guard is not sufficient for a study.
  assert.deepEqual([...incumbentKeys(incumbent,sim,track,[2],2)],[0,0]);
});

test('a search that mutates track contents cannot return the old incumbent as verified',()=>{
  const sim=fakeSimulator(5000), track={config:{offset:0}}, keys=new Uint8Array(5300);
  const incumbent=verifyComplete(sim,track,keys,5000,[7000],5300,new Ledger(5000,1));
  sim.mutateDuringStep=true;
  assert.throws(()=>onePass({sim,track,trackId:'synthetic',incumbent,referenceKeys:keys,referenceFrames:5000,
    cutoff:1000,deadlines:[7000],limit:5300,ledger:new Ledger(12010,1),seed:1,mode:'immediate'}),
  /track contents changed/);
});
