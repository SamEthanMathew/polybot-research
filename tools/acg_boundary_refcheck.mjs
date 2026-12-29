// Compare the audit's reference-crossing parser with the study's separately
// implemented reference trace. Run only after full.json has been produced.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {environment} from './polysim/acg_penalty.mjs';
import {referenceTrace} from './polysim/repair.mjs';

const full = JSON.parse(readFileSync('results/research/acg-followup/boundary/full.json','utf8'));
for (const {track:name, reference} of full.tracks) {
  const {sim,track,keys,frames} = await environment(name);
  const ref = referenceTrace(sim,track,keys,frames);
  assert.deepEqual(reference,ref.crossings,`${name} reference crossings differ`);
  console.log(name,reference.length,'reference checkpoints agree');
}
