// Engineering smoke only: replay an existing reference; no generated controls or study sample.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { loadMessage, loadSim } from './polysim/polysim.mjs';
import { fromRecording } from './polysim/transcript.mjs';
import { gameHashes } from './polysim/provenance.mjs';
import { Ledger, tryImprove, verifyComplete } from './acg_gate2_sim.mjs';

const name='desert-1';
const meta=JSON.parse(readFileSync('results/research/acg-audit/replay.json'));
const cache=join('.cache/polytrack',meta.game), hashes=gameHashes(cache,name);
assert.deepEqual(hashes.game_files,meta.engine);
assert.equal(hashes.track.sha256,meta.tracks[name].sha256);
assert.equal(process.version,meta.node);
const tas=JSON.parse(readFileSync(`runs/tas/${name}.json`));
assert.equal(tas.source_commit,meta.tas_commit);
const lap=tas.entries.at(-1), record=meta.tracks[name].tas.at(-1);
assert.equal(lap.frames,record.frames);
const sim=await loadSim(cache); sim.init(loadMessage(join(cache,'init.json')));
const track=loadMessage(join(cache,'tracks',`${name}.json`));
const keys=fromRecording(sim,lap.recording,lap.frames,0);
const deadlines=record.crossings.map(t=>t+2000), ledger=new Ledger(2*lap.frames,2);
const incumbent=verifyComplete(sim,track,keys,lap.frames,deadlines,lap.frames+300,ledger);
const result=tryImprove(sim,track,incumbent,keys,lap.frames-1,1000,deadlines,lap.frames+300,ledger);
assert.equal(result.incumbent,incumbent); assert.equal(result.reason,'finish mismatch');
assert.equal(ledger.ticks,lap.frames*2-1); assert.equal(ledger.verifierCalls,1);
assert.equal(ledger.verifierReserved,false); assert.equal(ledger.phase,null);
assert.deepEqual(incumbent.crossings,record.crossings);
console.log(JSON.stringify({kind:'engineering-smoke',strict_replay:true,opaque_game_verify:true,
  fresh_process_input_digest:incumbent.input_sha256,strict_crossings_match:true,
  failed_candidate_preserved_incumbent:true,measured_ticks:ledger.ticks,
  verifier_calls:ledger.verifierCalls,verifier_timing:ledger.verifications}));
