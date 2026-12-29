import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { validateDonor } from '../tools/acg_gate2_search.mjs';

const hash=x=>createHash('sha256').update(x).digest('hex');
function donor() {
  const keys=new Uint8Array(4000);
  return {keys,input_sha256:hash(keys),track_id:'t',alignment:'absolute',source_id:'s',
    provenance:'synthetic',independent:'unknown',acquisition_ticks:null,verifier_calls:null};
}
test('donor availability and a valid copy',()=>{
  assert.equal(validateDonor(null,'t',1000),null);
  const d=donor(), accepted=validateDonor(d,'t',1000);
  d.keys[1]=1; assert.equal(accepted.keys[1],0);
});
test('donor rejects inconsistent bytes, track, alignment, cost and length',()=>{
  for(const mutate of [d=>d.keys[0]=1, d=>d.track_id='wrong', d=>d.alignment='relative',
    d=>delete d.acquisition_ticks, d=>d.independent='yes definitely',d=>d.verifier_calls=-1,
    d=>d.keys=d.keys.slice(1)]) {
    const d=donor(); mutate(d); assert.throws(()=>validateDonor(d,'t',1000));
  }
});
