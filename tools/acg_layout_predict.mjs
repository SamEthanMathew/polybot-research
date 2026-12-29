// Standalone guide selection. Never import outcomes, call the planner, or return a control sequence.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {environment, meter, sha} from "./polysim/acg_penalty.mjs";
import {expired, splicePrefix} from "./polysim/acg_release.mjs";
import {drive, referenceTrace, stateCheckpoint, stateHeading, statePosition} from "./polysim/repair.mjs";
import {fromRecording} from "./polysim/transcript.mjs";
import {order, recommend} from "./acg_guide_choice.mjs";

const input = JSON.parse(readFileSync(0,"utf8"));
const {track:name,replicate,receiver,mode,h,b,pair,cap} = input;
assert.deepEqual(Object.keys(input).sort(),["b","cap","h","mode","pair","receiver","replicate","track"]);
assert(["standard","once"].includes(receiver) && ["own","exchange"].includes(mode));
assert([3000,8000].includes(h) && b>0 && b%1000===0 && cap===160000);
const donor = mode==="own" ? receiver : receiver==="once" ? "standard" : "once";
const {sim, track, keys:source, frames:T} = await environment(name);
const tapes = {source}, lengths = {source:T}, signatures = {source:sha(source.subarray(0,T))};
for (const arm of order.slice(1)) {
  const r = pair[arm];
  assert(r.track===name && r.replicate===replicate && r.arm===arm && r.base_ms===T);
  assert(r.first_split+1000===b && r.verified && r.finish_ms>b+8000 && r.finish_ms<=T+300);
  assert.equal(r.source_sha256,signatures.source);
  lengths[arm] = r.finish_ms;
  tapes[arm]=fromRecording(sim,r.recording,r.finish_ms,60000-r.finish_ms);
  signatures[arm]=sha(tapes[arm].subarray(0,r.finish_ms));
  assert.equal(signatures[arm],r.input_sha256);
}
const stop=b+h, count=meter(sim), refs={};
assert(stop+T+lengths.standard+lengths.once<=cap);
const start=performance.now(), cpu=process.cpuUsage();
for (const label of order) refs[label]=referenceTrace(count,track,tapes[label],lengths[label]);
const referenceTicks=count.ticks;
assert.equal(referenceTicks,T+lengths.standard+lengths.once);
const assigned=splicePrefix(source,tapes[receiver],tapes[donor],b,h);
const car=count.createCar(track), applied=source.slice();
const limits=refs.source.crossings.map(f=>f+2000);
drive(count,car,f=>assigned[f],applied,stop,limits);
const frame=car.frames, locked=car.hasFinished, early=!locked && expired(car,limits);
assert(frame>=b && frame<=stop && (locked||early||frame===stop));
assert.deepEqual(assigned.subarray(0,frame),applied.subarray(0,frame));
const handoff={frame,checkpoint:stateCheckpoint(car.state),early,finished_during_playback:locked,
  input_sha256:sha(applied.subarray(0,frame)),state_sha256:sha(new Uint8Array(car.state)),
  position_sha256:sha(new Uint8Array(statePosition(car.state).buffer)),heading_deg:stateHeading(car.state)};
const choice=recommend(car,refs,early||locked);
count.deleteCar(car);
const usage=process.cpuUsage(cpu);
assert(count.ticks===referenceTicks+frame && count.ticks<=cap);
console.log(JSON.stringify({track:name,replicate,receiver,mode,h,b,base_ms:T,donor,cap,
  guide_sha256:signatures,prefix_sha256:sha(assigned.subarray(0,b)),lock_sha256:sha(assigned.subarray(b,stop)),
  handoff,choice,ticks:count.ticks,reference_ticks:referenceTicks,cpu_us:usage.user+usage.system,
  wall_ms:Math.round(performance.now()-start)}));
