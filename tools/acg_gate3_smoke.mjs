// Offline reference-only engineering smoke; never emits raw controls or track data.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {environment} from './polysim/acg_penalty.mjs';
import {incumbentKeys,Ledger,verifyComplete} from './acg_gate3_sim.mjs';
import {onePass} from './acg_gate3_search.mjs';

const name='desert-1', meta=JSON.parse(readFileSync('results/research/acg-audit/replay.json'));
const {sim,track,keys,frames}=await environment(name);
const deadlines=meta.tracks[name].tas.at(-1).crossings.map(t=>t+2000), limit=frames+300;
const setup=new Ledger(frames,1);
const incumbent=verifyComplete(sim,track,keys,frames,deadlines,limit,setup);
const original=track.trackData;
track.trackData=original+'changed';
assert.throws(()=>incumbentKeys(incumbent,sim,track,deadlines,limit),/track contents changed/);
track.trackData=original;
const originalStep=sim.step;
sim.step=function(...args) {return originalStep.apply(this,args);};
assert.throws(()=>incumbentKeys(incumbent,sim,track,deadlines,limit),/simulator interface changed/);
delete sim.step;
assert.equal(sim.step,originalStep);
assert.equal(incumbentKeys(incumbent,sim,track,deadlines,limit).length,frames);
const ledger=new Ledger(frames+1000+6000+3000+13000+100,1);
const result=onePass({sim,track,trackId:name,incumbent,referenceKeys:keys,referenceFrames:frames,
  cutoff:1000,deadlines,limit,ledger,seed:19,mode:'immediate'});
assert.equal(result.incumbent,incumbent);
assert.match(result.reason,/reservation/);
assert(ledger.phases.every(phase=>phase.steps<=phase.reserved));
assert.equal(ledger.ticks,ledger.phases.reduce((sum,phase)=>sum+phase.steps,0));
console.log(JSON.stringify({kind:'engineering-smoke-only',track:name,verified_incumbent:true,
  changed_track_rejected:true,replaced_method_rejected:true,restored_context_accepted:true,
  setup_ticks:setup.ticks,setup_verifier_calls:setup.verifierCalls,
  search_ticks:ledger.ticks,search_reason:result.reason,returned_incumbent:true}));
