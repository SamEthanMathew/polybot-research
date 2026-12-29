// One trajectory per process. Construct all guidance traces in the same order.
// The search receives only the assigned guidance and applied prefix.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {check, config, environment, meter, sha} from "./polysim/acg_penalty.mjs";
import {skipDecisions, splicePrefix, expired, sweepFrom} from "./polysim/acg_release.mjs";
import {rng} from "./polysim/edits.mjs";
import {drive, referenceTrace, stateCheckpoint, stateHeading, statePosition} from "./polysim/repair.mjs";
import {recommend} from "./acg_guide_choice.mjs";
import {fieldDigest} from "./acg_finish_record.mjs";
import {fromRecording, toRecording} from "./polysim/transcript.mjs";

const input = JSON.parse(readFileSync(0,"utf8"));
const {track:name, replicate, receiver, mode, h, guide, stream, cap, pair, b} = input;
const names = ["standard", "once"], guides = ["source", ...names];
assert(names.includes(receiver) && ["own", "exchange"].includes(mode));
assert(guides.includes(guide) && [3000,8000].includes(h));
assert(Number.isSafeInteger(b) && b > 0 && b % 1000 === 0);
assert((stream >>> 0) === stream && stream >= 870000000 && stream < 880000000);
assert.equal(cap, 20_000_000);
const {sim, track, keys:source, frames:T} = await environment(name);
const stop = b+h, final = T+300;
const tapes = {source}, lengths = {source:T};
for (const arm of names) {
  const record = pair[arm];
  assert.equal(record.track, name);
  assert.equal(record.replicate, replicate);
  assert.equal(record.arm, arm);
  assert.equal(record.base_ms, T);
  assert.equal(record.first_split+1000, b);
  assert(record.verified && record.finish_ms > b+8000 && record.finish_ms <= final);
  lengths[arm] = record.finish_ms;
  tapes[arm] = fromRecording(sim, record.recording, record.finish_ms, 60000-record.finish_ms);
  assert.equal(sha(tapes[arm].subarray(0,record.finish_ms)),record.input_sha256);
  assert.equal(record.source_sha256,sha(source.subarray(0,T)));
}
const donor = mode === "own" ? receiver : receiver === "once" ? "standard" : "once";
const keys = splicePrefix(source, tapes[receiver], tapes[donor], b, h);
const start = performance.now(), cpu = process.cpuUsage(), base = meter(sim);
const counter = {
  get ticks() {return base.ticks;},
  createCar:base.createCar, deleteCar:base.deleteCar, snapshot:base.snapshot, restore:base.restore,
  step(car, controls) {
    if (base.ticks >= cap) throw Error("recovery step cap exceeded");
    return base.step(car, controls);
  },
};
const refs = {};
for (const label of guides) {
  assert(tapes[label] instanceof Uint8Array && !Buffer.isBuffer(tapes[label]));
  refs[label] = referenceTrace(counter,track,tapes[label],lengths[label]);
}
const referenceTicks = counter.ticks;
assert.equal(referenceTicks,T+lengths.standard+lengths.once);
const chosen = refs[guide];
const opts = config(chosen);
opts.limit = final;
opts.cpLimits = refs.source.crossings.map(ms=>ms+2000);
assert(referenceTicks + stop + Math.ceil((final-stop)/1000)*517000 < cap);
const applied = chosen.keys.slice(), car = counter.createCar(track);
drive(counter,car,i=>keys[i],applied,stop,opts.cpLimits);
const lockedFinish = car.hasFinished, frame = car.frames;
const early = !lockedFinish && expired(car,opts.cpLimits);
const noSearch = early || lockedFinish;
assert(frame >= b && (noSearch || frame === stop));
assert.deepEqual(applied.subarray(0,frame),keys.subarray(0,frame));
assert.deepEqual(applied.subarray(frame),chosen.keys.subarray(frame));
const handoff = {frame, checkpoint:stateCheckpoint(car.state), early, finished_during_playback:lockedFinish,
  input_sha256:sha(applied.subarray(0,frame)), state_sha256:sha(new Uint8Array(car.state)),
  position_sha256:sha(new Uint8Array(statePosition(car.state).buffer)), heading_deg:stateHeading(car.state)};
const choice = recommend(car,refs,noSearch);
const fields = !noSearch && guide === "source" ? fieldDigest(car) : null;
const lockHash = sha(keys.subarray(b,stop));
const lockMatch = lockHash === sha(chosen.keys.subarray(b,stop));
const prefixMatch = noSearch ? null : handoff.input_sha256 === sha(chosen.keys.subarray(0,stop));
const next = rng(stream);
let draws = 0;
const random = () => {draws++; return next();};
skipDecisions(opts.propose,random,source,stop);
const initial = draws;
const path = noSearch ? [] : sweepFrom(counter,car,chosen,applied,opts,random,()=>draws);
assert(draws < 100000);
const finish = car.hasFinished ? car.frames : null, endFrame = car.frames;
const terminal = early ? "deadline" : finish !== null ? "finish" : path.at(-1).index < 0 ? "no_candidate" : "limit";
// In this subset, keep the original limit state and inputs for a separate
// experiment. Nothing after this point can affect the search or its choices.
const cutoff = guide === "source" && terminal === "limit" ? {
  frame:endFrame, finished:false, checkpoint:stateCheckpoint(car.state),
  handoff_fields_sha256:fields, fields_sha256:fieldDigest(car),
  input_sha256:sha(applied.subarray(0,endFrame)), state_sha256:sha(new Uint8Array(car.state))
} : null;
counter.deleteCar(car);
assert.equal(counter.ticks, referenceTicks + frame + path.reduce((n,d)=>n+d.steps,0));
assert.deepEqual(applied.subarray(0,frame),keys.subarray(0,frame));
const elapsed = process.cpuUsage(cpu);
const row = {track:name, replicate, b, h, receiver, mode, donor, guide, stream, base_ms:T, reference_ticks:referenceTicks,
  guide_ms:lengths[guide], guide_sha256:sha(chosen.keys.subarray(0,chosen.frames)), limit_ms:final,
  guide_window_covers_final:final <= chosen.frames + 4000,
  checkpoint_limits:opts.cpLimits, prefix_sha256:sha(applied.subarray(0,b)), lock_sha256:lockHash, handoff, choice,
  lock_matches_guide:lockMatch, prefix_through_handoff_matches_guide:prefixMatch, draws:initial, path, terminal,
  cap, ticks:counter.ticks, end_frame:endFrame, cpu_us:elapsed.user+elapsed.system,
  wall_ms:Math.round(performance.now()-start), finish_ms:finish, input_sha256:null, verified:null};
if (finish !== null) Object.assign(row,check(sim,track,applied,finish),{verified:true});
if (cutoff) {
  assert.equal(endFrame,final);
  row.cutoff = cutoff;
  row.cutoff_recording = toRecording(sim,applied,final);
  assert.equal(sha(fromRecording(sim,row.cutoff_recording,final,0)),cutoff.input_sha256);
}
console.log(JSON.stringify(row));
