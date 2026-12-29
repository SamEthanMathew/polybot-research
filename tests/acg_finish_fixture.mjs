// Private integration fixture using already studied histories on the original tracks.
// Build three traces, so the car identifier at L is different from the one-trace check.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {fieldDigest} from "../tools/acg_finish_record.mjs";
import {environment,sha} from "../tools/polysim/acg_penalty.mjs";
import {drive,referenceTrace} from "../tools/polysim/repair.mjs";
import {fromRecording} from "../tools/polysim/transcript.mjs";
import {endpoint} from "../tools/acg_tail_core.mjs";

const {job, b, prefix_ticks:s, stream, end_draws, endpoint:archive} = JSON.parse(readFileSync(0,"utf8"));
const trackName = job[0], {sim,track,keys,frames:T} = await environment(trackName);
const L=T+300, recording=archive.recording;
const old=fromRecording(sim,recording,L,0);
let trace;
for (let i=0;i<3;i++) trace=referenceTrace(sim,track,keys.slice(),T);
const car=sim.createCar(track), applied=keys.slice();
drive(sim,car,f=>old[f],applied,s,[]);
const handoff=endpoint(car,applied);
const hf=fieldDigest(car);
drive(sim,car,f=>old[f],applied,L,[]);
const end=endpoint(car,applied);
assert.equal(end.input_sha256,archive.input_sha256);
assert.equal(end.frame,archive.frame);
const cutoff={...end,recording_sha256:sha(recording),fields_sha256:fieldDigest(car),handoff_fields_sha256:hf};
sim.deleteCar(car);
const prior={track:trackName,b,h:s-b,stream,path:[{draws:end_draws}],guide:"source",terminal:"limit",
  cutoff,handoff,base_ms:T,limit_ms:L,end_frame:L,guide_sha256:sha(keys.subarray(0,T)),
  checkpoint_limits:trace.crossings.map(t=>t+2000),prefix_sha256:sha(old.subarray(0,b)),
  lock_sha256:sha(old.subarray(b,s))};
console.log(JSON.stringify({prior,recording}));
