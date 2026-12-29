// One-commitment scoring. Stdout may contain a private verified recording.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {check, config, development, environment, meter, sha} from "./polysim/acg_penalty.mjs";
import {expired, skipDecisions, splicePrefix} from "./polysim/acg_release.mjs";
import {rng} from "./polysim/edits.mjs";
import {alignIndex, alignedReplay, drive, referenceTrace, stateCheckpoint,
  stateHeading, statePosition, stateSpeed} from "./polysim/repair.mjs";
import {endScore, G1_PARAMS, selectBeam} from "./polysim/search_g1.mjs";
import {fromRecording} from "./polysim/transcript.mjs";
import {canStart} from "./acg_pruning_contract.mjs";
import {checkpointLimits} from "./acg_pruning_factorial_contract.mjs";

const {pair, receiver, h, mode, cutoff, control} = JSON.parse(readFileSync(0, "utf8"));
const {track:name, seed, worker, split} = pair;
const b = split + 1000, stop = b + h, cap = 8_000_000;
const job = development.indexOf(name);
assert(job >= 0 && h === 8000 && !control && [0, 1000].includes(split));
assert(["standard", "once"].includes(receiver) && ["own", "exchange"].includes(mode));
const stream = 280000000 + 100000 * job + 1000 * seed + worker;
const {sim, track, keys, frames:T} = await environment(name);
const decoded = {};
for (const arm of ["standard", "once"]) {
  const src = pair[arm];
  assert(src.finish_ms > stop && src.finish_ms <= T + 300);
  decoded[arm] = fromRecording(sim, src.recording, src.finish_ms, 0);
  assert.equal(sha(decoded[arm]), src.input_sha256);
}
const start = performance.now(), cpu = process.cpuUsage();
const counter = meter(sim), ref = referenceTrace(counter, track, keys, T), opts = config(ref);
opts.cpLimits = checkpointLimits(cutoff, opts.cpLimits);
assert(T + stop + 130 * (opts.limit - stop) <= cap);
const donor = mode === "own" ? receiver : receiver === "once" ? "standard" : "once";
const inputs = splicePrefix(keys, decoded[receiver], decoded[donor], b, h);
const applied = keys.slice();
const car = counter.createCar(track);
drive(counter, car, i => inputs[i], applied, stop, opts.cpLimits);
const early = expired(car, opts.cpLimits);
assert(!car.hasFinished && (early || car.frames === stop));
assert.deepEqual(applied.subarray(0, car.frames), inputs.subarray(0, car.frames));
const prefixTicks = car.frames, stateAtStop = sha(new Uint8Array(car.state));
const cpAtStop = stateCheckpoint(car.state), crossings = [];
let nextCheckpoint = cpAtStop;
const commitment = {
  step(vehicle, controls) {
    const state = counter.step(vehicle, controls);
    const cp = stateCheckpoint(state);
    while (nextCheckpoint < cp) {
      crossings.push({cp:nextCheckpoint++, frame:vehicle.frames});
    }
    return state;
  },
};
function measure() {
  const t = car.frames - 1;
  const {j, dist} = alignIndex(ref, statePosition(car.state), t, 4000);
  const theta = Math.abs(((stateHeading(car.state) - ref.heading[j] + 540) % 360) - 180);
  return {distance:dist, heading:theta, lag:t-j, speed_deficit:ref.speed[j]-stateSpeed(car.state),
    value:endScore(car, ref, car.frames, G1_PARAMS, new Float64Array(3))};
}
const release = early ? null : measure();
const random0 = rng(stream);
let draws = 0;
const random = () => { draws++; return random0(); };
skipDecisions(opts.propose, random, keys, stop);
const drawsAtRelease = draws, path = [], scratch = ref.keys.slice(), p = new Float64Array(3);
let finalPool = null;
while (!early && car.frames < opts.limit && !car.hasFinished) {
  const a = car.frames, end = Math.min(opts.limit, a + 1000);
  assert(canStart(counter.ticks, cap, a, opts.limit, 0));
  const before = counter.ticks, save = sim.snapshot(car), pool = [], stops = [];
  let expiredAtHorizon = 0, finiteExpired = 0;
  for (let index = 0; index <= 128; index++) {
    sim.restore(save, car);
    scratch.set(applied);
    let segment;
    if (index === 0) {
      drive(counter, car, alignedReplay(ref), scratch, end, opts.cpLimits);
      segment = scratch.slice(a, end);
      applied.set(segment, a);
    } else {
      opts.propose(random, scratch, a, end);
      segment = scratch.slice(a, end);
      drive(counter, car, f => segment[f-a], scratch, end, opts.cpLimits);
    }
    const score = endScore(car, ref, end, G1_PARAMS, p);
    const cp = stateCheckpoint(car.state);
    const timedOut = !car.hasFinished && expired(car, opts.cpLimits);
    if (car.frames === end && timedOut) {
      expiredAtHorizon++;
      if (Number.isFinite(score)) finiteExpired++;
    }
    if (!Number.isFinite(score)) {
      assert(timedOut && car.frames < end);
      stops.push({index, frame:car.frames, cp, deadline:opts.cpLimits[cp]});
    }
    pool.push({parent:0, index, score, keys:segment});
  }
  const chosen = selectBeam(pool, 1)[0];
  sim.restore(save, car);
  if (chosen) drive(commitment, car, f => chosen.keys[f-a], applied, end);
  const finite = 129 - stops.length;
  assert.equal(Boolean(chosen), finite > 0);
  path.push({a, steps:counter.ticks-before, draws, index:chosen?.index ?? -1,
    finite, expired_at_horizon:expiredAtHorizon, finite_expired:finiteExpired});
  if (!chosen) { finalPool = stops; break; }
}
const finish = car.hasFinished ? car.frames : null, endFrame = car.frames;
const terminal = early ? "deadline" : finish !== null ? "finish" : finalPool ? "no_candidate" : "limit";
counter.deleteCar(car);
assert(counter.ticks <= cap && counter.ticks === T + prefixTicks + path.reduce((n,d) => n+d.steps, 0));
const cost = process.cpuUsage(cpu);
const row = {track:name, seed, worker, receiver, b, h, mode, control, cutoff, policy:"short", stream,
  base_ms:T, cap, terminal, end_frame:endFrame, prefix_ticks:prefixTicks, draws:drawsAtRelease, path, release,
  prefix_sha256:sha(applied.subarray(0, b)), lock_sha256:sha(inputs.subarray(b, stop)),
  playback_end_cp:cpAtStop, committed_crossings:crossings,
  playback_end_state_sha256:stateAtStop, final_pool:finalPool, ticks:counter.ticks,
  cpu_us:cost.user+cost.system, wall_ms:Math.round(performance.now()-start),
  finish_ms:finish, verified:null, input_sha256:null};
if (finish !== null) {
  assert.deepEqual(applied.subarray(0, stop), inputs.subarray(0, stop));
  Object.assign(row, check(sim, track, applied, finish), {verified:true});
}
console.log(JSON.stringify(row));
