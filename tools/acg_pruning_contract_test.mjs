import assert from 'node:assert/strict';
import { test } from 'node:test';
import { canStart,decisionBound } from './acg_pruning_contract.mjs';
test('bounds cover complete and truncated original and short decisions',()=>{
  assert.equal(decisionBound(0,10000,3000),129*4000+1000);
  assert.equal(decisionBound(0,10000,0),130000);
  assert.equal(decisionBound(9800,10000,3000),130*200);
  assert.equal(decisionBound(9800,10000,0),130*200);
});
test('reservation is inclusive and rejects work over the cap',()=>{
  assert(canStart(100,130100,0,10000,0));
  assert(!canStart(101,130100,0,10000,0));
  assert.throws(()=>decisionBound(10000,10000,0));
  assert.throws(()=>canStart(5,4,0,10000,0));
});
