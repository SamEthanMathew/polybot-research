// Reference-only engineering smoke; donor is the same existing reference tape.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { loadMessage, loadSim } from './polysim/polysim.mjs';
import { fromRecording } from './polysim/transcript.mjs';
import { gameHashes } from './polysim/provenance.mjs';
import { Ledger, verifyComplete } from './acg_gate2_sim.mjs';
import { onePass } from './acg_gate2_search.mjs';

const name='desert-1', meta=JSON.parse(readFileSync('results/research/acg-audit/replay.json'));
const cache=join('.cache/polytrack',meta.game), hashes=gameHashes(cache,name);
assert.deepEqual(hashes.game_files,meta.engine); assert.equal(hashes.track.sha256,meta.tracks[name].sha256);
assert.equal(process.version,meta.node);
const tas=JSON.parse(readFileSync(`runs/tas/${name}.json`)); assert.equal(tas.source_commit,meta.tas_commit);
const lap=tas.entries.at(-1), historical=meta.tracks[name].tas.at(-1);
assert.equal(lap.frames,historical.frames);
const sim=await loadSim(cache); sim.init(loadMessage(join(cache,'init.json')));
const track=loadMessage(join(cache,'tracks',`${name}.json`)), keys=fromRecording(sim,lap.recording,lap.frames,5000);
const deadlines=historical.crossings.map(t=>t+2000), limit=lap.frames+300, cutoff=1000;
const setup=new Ledger(lap.frames,1);
const incumbent=verifyComplete(sim,track,keys,lap.frames,deadlines,limit,setup);
const donor={keys:keys.slice(), input_sha256:createHash('sha256').update(keys).digest('hex'),track_id:name,
  alignment:'absolute',source_id:'same-reference-smoke',provenance:'existing reference lap, engineering test only',
  independent:'no',acquisition_ticks:null,verifier_calls:null};
const badKeys=keys.slice(); badKeys.fill(0,cutoff,cutoff+3000);
const poorDonor={...donor,keys:badKeys,input_sha256:createHash('sha256').update(badKeys).digest('hex'),
  source_id:'artificial-inactive-controls-smoke'};
const arms=[];
for(const label of ['immediate','donor','gate','missing_donor','gate_reject','immediate_full']) {
  const mode=label==='immediate_full'?'immediate':label==='missing_donor'?'donor':label==='gate_reject'?'gate':label;
  const tape=label==='missing_donor'?null:label==='gate_reject'?poorDonor:donor;
  // Force only a short bounded search: setup verification is separately accounted.
  const cap=label==='immediate_full'?20*lap.frames+50000:lap.frames+cutoff+6000+3000+13000+100;
  const ledger=new Ledger(cap,1);
  const outcome=onePass({sim,track,trackId:name,incumbent,referenceKeys:keys,referenceFrames:lap.frames,
    cutoff,deadlines,limit,ledger,seed:19,mode,donor:tape});
  if(label==='immediate_full') {
    assert(!/reservation/.test(outcome.reason));
    if(outcome.incumbent!==incumbent) {
      assert.equal(outcome.reason,'improved'); assert(outcome.incumbent.finish<incumbent.finish);
      assert.equal(ledger.verifierCalls,1);
    }
  } else {
    assert.equal(outcome.incumbent,incumbent);
    assert.match(outcome.reason,/reservation/);
    assert.equal(ledger.verifierCalls,0);
  }
  assert(outcome.decisions>=1);
  assert.equal(ledger.ticks,ledger.phases.reduce((sum,p)=>sum+p.steps,0));
  assert(ledger.phases.every(p=>p.steps<=p.reserved));
  assert(ledger.ticks<=ledger.tickCap);
  if(label==='gate') assert.equal(outcome.accepted,true);
  if(label==='gate_reject') assert.equal(outcome.accepted,false);
  if(label==='missing_donor') assert.equal(outcome.donor_available,false);
  arms.push({mode:label,accepted:outcome.accepted,reason:outcome.reason,decisions:outcome.decisions,
    output_digest:outcome.incumbent.input_sha256,ticks:ledger.ticks,phase_names:ledger.phases.map(x=>x.name)});
}
console.log(JSON.stringify({kind:'search-engineering-smoke-only',setup_strictly_verified:true,
  donor_is_reference_not_acquired:true,setup_ticks:setup.ticks,setup_verifier_calls:setup.verifierCalls,arms}));
