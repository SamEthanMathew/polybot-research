// Local subprocess only: stdout includes private WASM heap bytes encoded for the
// parent process. The coordinator must never log stdout or publish its raw data.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {environment,meter,sha} from './acg_independent_pair.mjs';
import {splicePrefix,expired} from './acg_independent_recovery.mjs';
import {drive,referenceTrace,stateCheckpoint} from './polysim/repair.mjs';
import {CONTROLS,fromRecording} from './polysim/transcript.mjs';

const {pair,receiver,mode}=JSON.parse(readFileSync(0,'utf8'));
assert.equal(pair.track,'winter-1');
assert(['standard','once'].includes(receiver) && ['own','exchange'].includes(mode));
const {sim,track,keys,frames:T}=await environment(pair.track), decoded={};
for(const arm of ['standard','once']) {
  const source=pair[arm];
  decoded[arm]=fromRecording(sim,source.recording,source.finish_ms,60000-source.finish_ms);
  assert.equal(sha(decoded[arm].subarray(0,source.finish_ms)),source.input_sha256);
}
const counter=meter(sim), ref=referenceTrace(counter,track,keys,T);
referenceTrace(counter,track,decoded.once,pair.once.finish_ms);
const limits=ref.crossings.map(t=>t+2000), other=receiver==='standard'?'once':'standard';
const donor=mode==='own'?receiver:other;
const inputs=splicePrefix(keys,decoded[receiver],decoded[donor],2000,3000);
const car=counter.createCar(track), applied=keys.slice();
try {
  drive(counter,car,f=>inputs[f],applied,5000,limits);
  assert(!car.hasFinished && car.frames===5000 && !expired(car,limits),'handoff did not reach fixed frame');
  const snapshot=counter.snapshot(car), result={
    frame:car.frames, checkpoint:stateCheckpoint(car.state),
    state_sha256:sha(new Uint8Array(car.state)), memory_sha256:sha(snapshot.memory),
    prefix_sha256:sha(inputs.subarray(0,2000)), lock_sha256:sha(inputs.subarray(2000,5000)),
    // Private binary data leave this subprocess only through the captured pipe.
    memory_base64:Buffer.from(snapshot.memory).toString('base64'), states:[],
  };
  for(let i=0;i<1000;i++) {
    if(car.hasFinished) throw Error('trajectory finished before the fixed follow-on ended');
    const state=counter.step(car,CONTROLS[keys[car.frames]]);
    result.states.push({frame:car.frames,finished:car.hasFinished,state_sha256:sha(new Uint8Array(state))});
  }
  process.stdout.write(JSON.stringify(result));
} finally {counter.deleteCar(car);}
