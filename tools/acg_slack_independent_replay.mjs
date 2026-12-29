// Offline recheck of successful pilot outputs and historical own references.
// Recordings enter only via stdin; stdout contains identities and derived data.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {environment, sha} from './polysim/acg_penalty.mjs';
import {CONTROLS, fromRecording} from './polysim/transcript.mjs';
const {name, rows}=JSON.parse(readFileSync(0,'utf8'));
const {sim,track}=await environment(name);
const results=[];
for (const row of rows) {
  const keys=fromRecording(sim,row.recording,row.finish_ms,0);
  assert.equal(sha(keys),row.input_sha256);
  const car=sim.createCar(track);
  while (!car.hasFinished && car.frames<row.finish_ms)
    sim.step(car,CONTROLS[keys[car.frames]]);
  assert(car.hasFinished && car.frames===row.finish_ms);
  const state=new Uint8Array(car.state), offset=(state[11]&2)?15:12;
  const checkpoint=state[offset]|state[offset+1]<<8;
  if (row.end_checkpoint!==undefined) assert.equal(checkpoint,row.end_checkpoint);
  sim.deleteCar(car);
  assert.equal(sim.verify(track,row.recording,row.finish_ms),true);
  results.push({id:row.id,finish_ms:row.finish_ms,input_sha256:row.input_sha256,checkpoint});
}
console.log(JSON.stringify(results));
