// Fixed, offline snapshot diagnostic. No recording or state bytes leave the process.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {environment} from './polysim/acg_penalty.mjs';
import {CONTROLS} from './polysim/transcript.mjs';

const name=process.argv[2];
assert(['desert-1','summer-5','summer-7','winter-3','winter-5'].includes(name));
const {sim,track,keys,frames}=await environment(name), cases=[];

for(const cut of [1000,5000,10000]) {
  assert(cut+1000<frames, 'reference is too short for the fixed schedule');
  const car=sim.createCar(track);
  try {
    while(car.frames<cut) {
      sim.step(car,CONTROLS[keys[car.frames]]);
      assert(!car.hasFinished,'reference finished before the snapshot');
    }
    const save=sim.snapshot(car), expected=[], hash=createHash('sha256');
    for(let i=0;i<1000;i++) {
      const state=Buffer.from(sim.step(car,CONTROLS[keys[car.frames]]));
      assert(!car.hasFinished,'reference finished during the fixed check');
      const copy=Buffer.from(state); expected.push(copy); hash.update(copy);
    }
    const trace=hash.digest('hex');
    function compare(phase) {
      for(let i=0;i<1000;i++) {
        const state=Buffer.from(sim.step(car,CONTROLS[keys[car.frames]]));
        if(car.frames!==cut+i+1 || car.hasFinished || !state.equals(expected[i]))
          throw new Error(`${name} cut ${cut}: ${phase} mismatch at offset ${i+1}`);
      }
    }
    sim.restore(save,car); assert.equal(car.frames,cut); compare('restore');
    sim.restore(save,car); assert.equal(car.frames,cut);
    let changed=0;
    for(let i=0;i<100;i++) {
      const state=Buffer.from(sim.step(car,CONTROLS[keys[car.frames]^8]));
      if(car.hasFinished) throw new Error(`${name} cut ${cut}: perturbed branch finished unexpectedly`);
      if(!state.equals(expected[i])) changed++;
    }
    sim.restore(save,car); assert.equal(car.frames,cut); compare('restore after perturbation');
    cases.push({track:name,cut_ms:cut,horizon_ms:1000,perturb_ticks:100,
      differing_perturb_states:changed,compared_ticks:2000,trace_sha256:trace,matched:true});
  } finally {sim.deleteCar(car);}
}
console.log(JSON.stringify({track:name,cases}));
