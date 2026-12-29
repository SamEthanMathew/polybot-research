// Minimal, synthetic check of the original next-unpassed polling semantics.
// This does not use game assets or change a sealed driver.
import assert from 'node:assert/strict';
import {drive} from './polysim/repair.mjs';

function run(crossAt) {
  const car = {frames:0, hasFinished:false, state:null};
  const sim = {step(c) {
    c.frames++;
    const state = new ArrayBuffer(227), bytes = new Uint8Array(state);
    bytes[12] = c.frames >= crossAt ? 1 : 0;
    c.state = state;
    return state;
  }};
  return drive(sim,car,()=>0,new Uint8Array(8),7,[5,100]).frames;
}
assert.equal(run(99),6, 'an unpassed checkpoint aborts just after its deadline');
assert.equal(run(6),7, 'a checkpoint crossed one tick late is no longer polled');
console.log('Passed: crossing at tick 6 escapes a tick 5 next-unpassed deadline.');
