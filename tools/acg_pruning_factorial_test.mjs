import assert from 'node:assert/strict';
import {test} from 'node:test';
import {checkpointLimits} from './acg_pruning_factorial_contract.mjs';
import {canStart,decisionBound} from './acg_pruning_contract.mjs';
test('cutoff treatment retains or removes limits without mutating the reference',()=>{
  const limits=[100,200];
  assert.deepEqual(checkpointLimits('legacy',limits),[100,200]);
  assert.deepEqual(checkpointLimits('disabled',limits),[]);
  assert.deepEqual(limits,[100,200]);
  assert.throws(()=>checkpointLimits('other',limits));
});
test('same cap reserves full work for each policy and shortened tail',()=>{
  for (const h of [0,3000]) for (const frame of [0,9500]) {
    const n=decisionBound(frame,10000,h);
    assert(canStart(100,100+n,frame,10000,h));
    assert(!canStart(101,100+n,frame,10000,h));
  }
});
