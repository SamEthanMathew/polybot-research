// Independent offline inspection of completed transcripts. Input can contain
// private recordings; output contains only digests and checkpoint times.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {environment, sha} from './polysim/acg_penalty.mjs';
import {CONTROLS, fromRecording} from './polysim/transcript.mjs';

const input = JSON.parse(readFileSync(0, 'utf8'));
const {sim, track, keys, frames} = await environment(input.track);

// Parse the checkpoint index directly from each physics state, including the
// altered state layout on the finish frame. Avoid the study's pruning driver.
function crossings(tape, expected) {
  const car = sim.createCar(track), result = [];
  let next = 0;
  while (!car.hasFinished && car.frames < expected) {
    const state = sim.step(car, CONTROLS[tape[car.frames]]);
    const bytes = new Uint8Array(state);
    const offset = (bytes[11] & 2) ? 15 : 12;
    const cp = bytes[offset] | (bytes[offset + 1] << 8);
    assert(cp >= next, 'checkpoint index regressed');
    while (next < cp) { result.push(car.frames); next++; }
  }
  assert(car.hasFinished && car.frames === expected, 'recorded finish differs from replay');
  sim.deleteCar(car);
  return result;
}
const reference = crossings(keys, frames);
const rows = [];
for (const r of input.rows) {
  const tape = fromRecording(sim, r.recording, r.finish_ms, 0);
  assert.equal(sha(tape), r.input_sha256, 'recorded controls hash differs');
  const actual = crossings(tape, r.finish_ms);
  assert.equal(actual.length, reference.length, 'checkpoint count differs');
  rows.push({input_sha256:r.input_sha256, finish_ms:r.finish_ms,
    crossings:actual, lateness_ms:actual.map((t,i)=>t-reference[i]-2000)});
}
console.log(JSON.stringify({track:input.track, reference, rows}));
