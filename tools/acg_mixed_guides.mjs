// Two extra fixed guiding laps at the existing mixed-block handoffs.
// Only the generating records enter this child. The Python coordinator
// compares its results with the corresponding Source-guided outcomes.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {pathToFileURL} from "node:url";
import {check, config, environment, meter, sha} from "./polysim/acg_penalty.mjs";
import {expired, skipDecisions, sweepFrom} from "./polysim/acg_release.mjs";
import {rng} from "./polysim/edits.mjs";
import {drive, referenceTrace, stateCheckpoint, stateHeading, statePosition} from "./polysim/repair.mjs";
import {fromRecording} from "./polysim/transcript.mjs";
import {order as guides, recommend} from "./acg_guide_choice.mjs";

import {exposure, mix, validateInput as validateBlocks} from "./acg_blocks.mjs";

const arms = guides.slice(1);
const h = 8000;

export function validateInput(task) {
  const {guide, ...fixed} = task;
  assert(arms.includes(guide));
  validateBlocks(fixed);
}

export function run(task, env) {
  validateInput(task);
  const {track:name, replicate, b, receiver, order, guide, pair, stream, cap} = task;
  const {sim, track, keys:source, frames:T} = env;
  const stop = b+h, limit = T+300, lengths = {source:T}, tapes = {source};
  const sourceHash = sha(source.subarray(0,T));
  for (const label of arms) {
    const r = pair[label];
    assert(r.track === name && r.replicate === replicate && r.arm === label);
    assert(r.base_ms === T && r.first_split !== null && r.first_split + 1000 === b);
    assert(r.verified && r.finish_ms > stop && r.finish_ms <= limit);
    assert.equal(r.source_sha256,sourceHash);
    lengths[label] = r.finish_ms;
    tapes[label] = fromRecording(sim,r.recording,r.finish_ms,60000-r.finish_ms);
    assert.equal(sha(tapes[label].subarray(0,r.finish_ms)), r.input_sha256);
  }
  assert.notEqual(sha(tapes.standard.subarray(0,b)),sha(tapes.once.subarray(0,b)));
  const {assigned, info} = mix(tapes,receiver,order,b);
  const start = performance.now(), cpu = process.cpuUsage(), base = meter(sim);
  const counter = {
    get ticks() {return base.ticks;},
    createCar:base.createCar, deleteCar:base.deleteCar, snapshot:base.snapshot, restore:base.restore,
    step(car, controls) {
      if (base.ticks >= cap) throw Error("mixed playback step cap exceeded");
      return base.step(car, controls);
    },
  };
  const refs = {};
  for (const label of guides) refs[label] = referenceTrace(counter,track,tapes[label],lengths[label]);
  const referenceTicks = counter.ticks;
  assert.equal(referenceTicks,T+lengths.standard+lengths.once);
  // The guide changes the template, alignment and scoring reference only.
  const chosen = refs[guide], opts = config(chosen);
  opts.limit = limit;
  opts.cpLimits = refs.source.crossings.map(t=>t+2000);
  const reserve = referenceTicks + stop + Math.ceil((limit-stop)/1000)*517000;
  assert(reserve+T+3*limit <= cap);
  const applied = chosen.keys.slice(), car = counter.createCar(track);
  drive(counter,car,f=>assigned[f],applied,stop,opts.cpLimits);
  const frame = car.frames, locked = car.hasFinished;
  const early = !locked && expired(car,opts.cpLimits), noSearch = early || locked;
  assert(frame >= b && frame <= stop && (noSearch || frame === stop));
  assert.deepEqual(applied.subarray(0,frame),assigned.subarray(0,frame));
  assert.deepEqual(applied.subarray(frame),chosen.keys.subarray(frame));
  const handoff = {frame, checkpoint:stateCheckpoint(car.state), early, finished_during_playback:locked,
    input_sha256:sha(applied.subarray(0,frame)), state_sha256:sha(new Uint8Array(car.state)),
    position_sha256:sha(new Uint8Array(statePosition(car.state).buffer)), heading_deg:stateHeading(car.state)};
  const choice = recommend(car,refs,noSearch); // diagnostic only, no guide selection
  const actual = exposure(tapes,assigned,receiver,order,b,frame);
  const next = rng(stream);
  let draws = 0;
  const random = () => {++draws; return next();};
  skipDecisions(opts.propose,random,source,stop);
  const initial = draws;
  const path = noSearch ? [] : sweepFrom(counter,car,chosen,applied,opts,random,()=>draws);
  assert(initial > 0 && draws < 100000);
  const endFrame = car.frames, finish = car.hasFinished ? endFrame : null;
  const terminal = early ? "deadline" : finish !== null ? "finish" : path.at(-1).index < 0 ? "no_candidate" : "limit";
  counter.deleteCar(car);
  assert.equal(counter.ticks,referenceTicks+frame+path.reduce((n,d)=>n+d.steps,0));
  assert(counter.ticks <= reserve);
  assert.deepEqual(applied.subarray(0,frame),assigned.subarray(0,frame));
  const elapsed = process.cpuUsage(cpu);
  const row = {track:name, replicate, b, h, receiver, order, mode:"mixed", guide, stream,
    base_ms:T, reference_ticks:referenceTicks, guide_ms:chosen.frames,
    guide_sha256:sha(chosen.keys.subarray(0,chosen.frames)), limit_ms:limit,
    guide_window_covers_final:limit<=chosen.frames+4000, checkpoint_limits:opts.cpLimits, ...info, ...actual, handoff, choice,
    lock_matches_guide:info.lock_sha256 === info.windows_sha256[guide],
    prefix_through_handoff_matches_guide:noSearch ? null : handoff.input_sha256 === sha(chosen.keys.subarray(0,stop)),
    draws:initial, path, terminal, cap, ticks:counter.ticks, end_frame:endFrame, cpu_us:elapsed.user+elapsed.system,
    wall_ms:Math.round(performance.now()-start), finish_ms:finish, verified:null, input_sha256:null};
  if (finish !== null) Object.assign(row,check(sim,track,applied,finish),{verified:true});
  return row;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const task = JSON.parse(readFileSync(0,"utf8"));
  validateInput(task);
  console.log(JSON.stringify(run(task,await environment(task.track))));
}
