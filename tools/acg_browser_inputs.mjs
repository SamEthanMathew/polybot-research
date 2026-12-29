// Prepare only the two historical diagnostic inputs. Use private pipes for all recordings.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {environment} from "./polysim/acg_penalty.mjs";
import {fromRecording, toRecording, LEFT, RIGHT} from "./polysim/transcript.mjs";

const rows = JSON.parse(readFileSync(0, "utf8"));
assert.equal(rows.length, 2);
const {sim} = await environment("summer-5");
const changed = [];
let remapped;
for (const [index, {frames, recording}] of rows.entries()) {
  const keys = fromRecording(sim, recording, frames, 0);
  assert.equal(frames, [49815,49723][index]);
  let flips = 0;
  const both = LEFT | RIGHT;
  for (let i=0; i<keys.length; ++i) {
    if ((keys[i] & both) !== both) continue;
    keys[i] &= ~both;
    ++flips;
  }
  changed.push(flips);
  if (index===1) {
    remapped = toRecording(sim,keys,frames);
    assert.deepEqual(fromRecording(sim,remapped,frames,0), keys);
  }
}
assert.deepEqual(changed,[0,122]);
process.stdout.write(JSON.stringify({changed,remapped}));
