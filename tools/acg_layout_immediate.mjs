// One extra Source-guided Standard pass per qualified receiver at the split.
// No policy choices or crossed-recovery outcomes enter the worker. Successes
// return private recordings over stdout to acg_layout_immediate.py only.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {pathToFileURL} from "node:url";
import {check, config, environment, meter, sha} from "./polysim/acg_penalty.mjs";
import {expired, skipDecisions, splicePrefix, sweepFrom} from "./polysim/acg_release.mjs";
import {rng} from "./polysim/edits.mjs";
import {drive, referenceTrace, stateCheckpoint, stateHeading, statePosition} from "./polysim/repair.mjs";
import {fromRecording} from "./polysim/transcript.mjs";
import {order, recommend} from "./acg_guide_choice.mjs";

export function validateInput(task) {
  assert.deepEqual(Object.keys(task).sort(), ["b", "cap", "guide", "h", "mode", "pair", "receiver",
    "replicate", "stream", "track"]);
  assert.equal(task.mode, "immediate");
  assert.equal(task.guide, "source");
  assert.equal(task.h, 0);
  assert.equal(task.cap, 20_000_000);
  assert(Number.isSafeInteger(task.b) && task.b > 0 && task.b % 1000 === 0);
  assert(Number.isSafeInteger(task.replicate) && task.replicate >= 0 && task.replicate < 8);
  assert(Number.isSafeInteger(task.stream) && task.stream >= 870_000_000 && task.stream < 880_000_000);
  assert.deepEqual(Object.keys(task.pair).sort(), ["once", "standard"]);
  assert(order.slice(1).includes(task.receiver));
}

export function immediate(task, env) {
  validateInput(task);
  const {track:name, replicate, receiver, mode, h, guide, stream, cap, pair, b} = task;
  const {sim, track, keys:source, frames:T} = env;
  const final = T + 300, tapes = {source}, lengths = {source:T};
  const sourceHash = sha(source.subarray(0,T));
  for (const arm of order.slice(1)) {
    const r = pair[arm];
    assert(r.track === name && r.replicate === replicate && r.arm === arm);
    assert(r.base_ms === T && r.first_split !== null && r.first_split + 1000 === b);
    assert(r.verified && r.finish_ms > b + 8000 && r.finish_ms <= final);
    assert.equal(r.source_sha256, sourceHash);
    lengths[arm] = r.finish_ms;
    tapes[arm] = fromRecording(sim, r.recording, r.finish_ms, 60000 - r.finish_ms);
    assert.equal(sha(tapes[arm].subarray(0, r.finish_ms)), r.input_sha256);
  }
  assert.notEqual(sha(tapes.standard.subarray(0, b)), sha(tapes.once.subarray(0, b)));
  const keys = splicePrefix(source, tapes[receiver], tapes[receiver], b, h);
  const start = performance.now(), cpu = process.cpuUsage(), base = meter(sim);
  const counter = {
    get ticks() {return base.ticks;},
    createCar:base.createCar, deleteCar:base.deleteCar, snapshot:base.snapshot, restore:base.restore,
    step(car, controls) {
      if (base.ticks >= cap) throw Error("Immediate step cap exceeded");
      return base.step(car, controls);
    },
  };
  const refs = {};
  for (const label of order) {
    assert(tapes[label] instanceof Uint8Array && !Buffer.isBuffer(tapes[label]));
    refs[label] = referenceTrace(counter, track, tapes[label], lengths[label]);
  }
  const referenceTicks = counter.ticks;
  assert.equal(referenceTicks, T + lengths.standard + lengths.once);
  const opts = config(refs.source);
  assert.equal(opts.limit, final);
  assert.deepEqual(opts.cpLimits, refs.source.crossings.map(ms => ms + 2000));
  const reserve = referenceTicks + b + Math.ceil((final - b)/1000)*517000;
  assert(reserve + T + 3*final <= cap);

  const applied = source.slice(), car = counter.createCar(track);
  drive(counter, car, i => keys[i], applied, b, opts.cpLimits);
  // Qualification already requires a timely verified solution extending past b+8s.
  assert(car.frames === b && !car.hasFinished && !expired(car, opts.cpLimits));
  assert.deepEqual(applied, keys);
  const prefix = sha(tapes[receiver].subarray(0,b));
  const handoff = {
    frame:b, checkpoint:stateCheckpoint(car.state), early:false, finished_during_playback:false,
    input_sha256:sha(applied.subarray(0,b)), state_sha256:sha(new Uint8Array(car.state)),
    position_sha256:sha(new Uint8Array(statePosition(car.state).buffer)), heading_deg:stateHeading(car.state),
  };
  assert.equal(handoff.input_sha256, prefix);
  const choice = recommend(car, refs, false); // diagnostic only, always search with Source
  const next = rng(stream);
  let draws = 0;
  const random = () => {++draws; return next();};
  skipDecisions(opts.propose, random, source, b);
  const initial = draws;
  const path = sweepFrom(counter, car, refs.source, applied, opts, random, () => draws);
  assert(initial > 0 && initial < draws && draws < 100000 && path[0].a === b);
  const endFrame = car.frames, finish = car.hasFinished ? endFrame : null;
  const terminal = finish !== null ? "finish" : path.at(-1).index < 0 ? "no_candidate" : "limit";
  counter.deleteCar(car);
  assert.deepEqual(applied.subarray(0,b), tapes[receiver].subarray(0,b));
  assert.equal(counter.ticks, referenceTicks + b + path.reduce((n,d) => n + d.steps, 0));
  assert(counter.ticks <= reserve);
  const elapsed = process.cpuUsage(cpu);
  const row = {
    track:name, replicate, b, h, receiver, mode, donor:receiver, guide, stream, base_ms:T, reference_ticks:referenceTicks,
    guide_ms:T, guide_sha256:sourceHash, limit_ms:final, guide_window_covers_final:true,
    checkpoint_limits:opts.cpLimits, prefix_sha256:prefix, lock_sha256:sha(keys.subarray(b,b)), handoff, choice,
    lock_matches_guide:true, prefix_through_handoff_matches_guide:prefix === sha(source.subarray(0,b)),
    draws:initial, path, terminal, cap, ticks:counter.ticks, end_frame:endFrame, cpu_us:elapsed.user+elapsed.system,
    wall_ms:Math.round(performance.now()-start), finish_ms:finish, input_sha256:null, verified:null,
  };
  if (finish !== null) Object.assign(row, check(sim, track, applied, finish), {verified:true});
  return row;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const task = JSON.parse(readFileSync(0, "utf8"));
  validateInput(task);
  console.log(JSON.stringify(immediate(task, await environment(task.track))));
}
