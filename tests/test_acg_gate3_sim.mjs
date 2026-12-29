import test from 'node:test';
import assert from 'node:assert/strict';
import { BudgetExceeded, InvalidTrajectory, Ledger, strictAdvance, tryImprove, verifyComplete } from '../tools/acg_gate3_sim.mjs';

class Recording { recordFrame() {} serialize() { return 'fake-recording'; } }
function fake() {
  return {api:{Recording}, createCar(){return {frames:0,hasFinished:false};}, deleteCar(){},
    step(car,controls) {
      car.frames++; car.hasFinished=controls.up || car.frames===2;
      const bytes=new Uint8Array(32); if(car.hasFinished) bytes[11]=2;
      bytes[car.hasFinished?15:12]=car.hasFinished?1:0;
      return bytes.buffer;
    }, verify(){return true;}};
}

test('strict boundary catches a late crossing even if checkpoint advanced',()=>{
  assert.deepEqual(strictAdvance({frame:1,crossed:0,finished:false},2,1,true,[2],2),{frame:2,crossed:1,finished:true});
  assert.throws(()=>strictAdvance({frame:2,crossed:0,finished:false},3,1,true,[2],3),InvalidTrajectory);
  assert.throws(()=>strictAdvance({frame:2,crossed:0,finished:false},3,2,true,[2,3],3),InvalidTrajectory);
  assert.throws(()=>strictAdvance({frame:1,crossed:0,finished:false},2,0,true,[2],2),InvalidTrajectory);
});

test('reservations precede steps and verifier costs are separate',()=>{
  const ledger=new Ledger(2,1), sim=fake(), car=sim.createCar();
  assert.throws(()=>ledger.step(sim,car,{}));
  assert.throws(()=>ledger.reserve('too much',3),BudgetExceeded);
  ledger.reserve('phase',1); ledger.step(sim,car,{});
  assert.throws(()=>ledger.step(sim,car,{}),BudgetExceeded); ledger.close('stop');
  ledger.reserveVerifier(); assert.equal(ledger.verify(sim,{},'r',2),true);
  assert.equal(ledger.ticks,1); assert.equal(ledger.verifierCalls,1);
  assert.throws(()=>ledger.reserveVerifier(),BudgetExceeded);
});

test('incumbent survives prefix mismatch, failed candidate, and budget exhaustion',()=>{
  const sim=fake(), track={}, l=new Ledger(2,1);
  const incumbent=verifyComplete(sim,track,new Uint8Array([0,0]),2,[2],2,l);
  assert.equal(Object.isFrozen(incumbent),true);
  assert.throws(()=>tryImprove(sim,track, {finish:2}, new Uint8Array([1]),1,0,[2],2,l));
  assert.throws(()=>tryImprove(sim,{},incumbent,new Uint8Array([1]),1,0,[2],2,l));
  let result=tryImprove(sim,track,incumbent,new Uint8Array([1]),1,1,[2],2,l);
  assert.equal(result.incumbent,incumbent); assert.equal(result.reason,'prefix_mismatch');
  result=tryImprove(sim,track,incumbent,new Uint8Array([1]),1,0,[2],2,l);
  assert.equal(result.incumbent,incumbent); assert.match(result.reason,/verifier call reservation/);
  const m=new Ledger(3,2), second=verifyComplete(sim,track,new Uint8Array([0,0]),2,[2],2,m);
  const failed=tryImprove(sim,track,second,new Uint8Array([0]),1,0,[2],2,m);
  assert.equal(failed.incumbent,second); assert.equal(failed.reason,'finish mismatch');
  assert.equal(m.ticks,3); assert.equal(m.verifierCalls,1); assert.equal(m.verifierReserved,false);
});

test('strictly faster replayed and game-verified candidate replaces incumbent',()=>{
  const sim=fake(), track={}, l=new Ledger(3,2);
  const incumbent=verifyComplete(sim,track,new Uint8Array([0,0]),2,[2],2,l);
  const result=tryImprove(sim,track,incumbent,new Uint8Array([1]),1,0,[2],2,l);
  assert.equal(result.reason,'improved'); assert.equal(result.incumbent.finish,1);
  assert.equal(l.ticks,3); assert.equal(l.verifierCalls,2);
});
