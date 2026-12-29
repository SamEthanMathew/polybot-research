// Score a commitment within the original rollout and use it only on an empty pool. Stdout may contain a private verified recording.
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
import {observeSegment, choose} from "./acg_fallback_policy.mjs";

const {pair, receiver, h, mode, control} = JSON.parse(readFileSync(0, "utf8"));
const {track:name, seed, worker, split} = pair;
const b = split + 1000, stop = b + h, cap = 24_000_000;
const job = development.indexOf(name);
assert(job >= 0 && [3000,8000].includes(h) && !control && [0, 1000].includes(split));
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
for (const deadline of opts.cpLimits) {
  assert((deadline + 1) % 1000 !== 0 && deadline + 1 !== opts.limit);
}
const donor = mode === "own" ? receiver : receiver === "once" ? "standard" : "once";
const inputs = splicePrefix(keys, decoded[receiver], decoded[donor], b, h);
const applied = keys.slice();
const car = counter.createCar(track);
const playbackCrossings = [];
const playback = {
  step(vehicle, controls) {
    const state = counter.step(vehicle, controls);
    const cp = stateCheckpoint(state);
    while (playbackCrossings.length < cp) playbackCrossings.push(vehicle.frames);
    return state;
  },
};
drive(playback, car, i => inputs[i], applied, stop, opts.cpLimits);
const early = expired(car, opts.cpLimits);
assert.deepEqual(applied.subarray(car.frames), keys.subarray(car.frames));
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
while (!early && car.frames < opts.limit && !car.hasFinished) {
  const a = car.frames, c = Math.min(opts.limit,a+1000), e = Math.min(opts.limit,c+3000);
  assert(canStart(counter.ticks, cap, a, opts.limit, 3000));
  const cpStart = stateCheckpoint(car.state), before = counter.ticks, save = sim.snapshot(car);
  const pool = [];
  for (let index=0; index<=128; index++) {
    sim.restore(save,car);
    scratch.set(applied);
    // Run the same alignedReplay closure through both parts of a baseline rollout.
    const follow = alignedReplay(ref);
    const observer = observeSegment(counter,c,
      at => endScore(at,ref,c,G1_PARAMS,p), at => expired(at,opts.cpLimits));
    let segment;
    if (index===0) {
      drive(observer,car,follow,scratch,e,opts.cpLimits);
      segment = scratch.slice(a,c);
      applied.set(segment,a);
    } else {
      opts.propose(random,scratch,a,c);
      segment = scratch.slice(a,c);
      drive(observer,car,(f,state)=>f<c ? segment[f-a] : follow(f,state),scratch,e,opts.cpLimits);
    }
    const score = endScore(car,ref,e,G1_PARAMS,p), short = observer.shortScore();
    const stopped = !car.hasFinished && expired(car,opts.cpLimits);
    assert(stopped === !Number.isFinite(score));
    assert((car.hasFinished || car.frames >= c) === Number.isFinite(short));
    assert(!stopped || car.frames < e);
    const cp = stateCheckpoint(car.state);
    pool.push({parent:0,index,score,short,keys:segment,frame:car.frames,cp,
      deadline:opts.cpLimits[cp] ?? null});
  }
  const poolSteps = counter.ticks - before;
  const {ordinary,short,index,longCount,shortCount} = choose(pool);
  assert.equal(ordinary,selectBeam(pool,1)[0]?.index ?? -1);
  const chosen = index < 0 ? null : pool[index];
  const representatives = new Map();
  const slots = ordinary < 0 ? pool.map(x => {
    assert(Number.isSafeInteger(x.deadline) && x.frame > x.deadline);
    const key = x.keys.join(",");
    if (!representatives.has(key)) representatives.set(key,x.index);
    return {index:x.index,representative:representatives.get(key),frame:x.frame,
      cp:x.cp,deadline:x.deadline,score_at_commitment:x.short};
  }) : null;
  const distinct = ordinary < 0 ? representatives.size : null;
  sim.restore(save,car);
  if (chosen) drive(commitment,car,f=>chosen.keys[f-a],applied,c);
  const steps = counter.ticks-before;
  assert(steps===poolSteps+(car.frames-a));
  path.push({a,steps,draws,index,ordinary_index:ordinary,short_index:short,
    long_count:longCount,short_count:shortCount,pool_steps:poolSteps,cp_start:cpStart,
    distinct_planned_segments:distinct,slots});
  if (!chosen) break;
}
const finish = car.hasFinished ? car.frames : null, endFrame = car.frames;
const terminal = early ? "deadline" : finish !== null ? "finish" : path.at(-1).index < 0 ? "no_candidate" : "limit";
counter.deleteCar(car);
assert(counter.ticks <= cap && counter.ticks === T + prefixTicks + path.reduce((n,d) => n+d.steps, 0));
const cost = process.cpuUsage(cpu);
const row = {track:name, seed, worker, receiver, b, h, mode, control, policy:"fallback", stream,
  base_ms:T, cap, terminal, end_frame:endFrame, prefix_ticks:prefixTicks, draws:drawsAtRelease, path, release,
  prefix_sha256:sha(applied.subarray(0, b)), lock_sha256:sha(inputs.subarray(b, stop)),
  playback_end_cp:cpAtStop, playback_crossings:playbackCrossings, committed_crossings:crossings, checkpoint_limits:opts.cpLimits,
  playback_end_state_sha256:stateAtStop,  ticks:counter.ticks,
  cpu_us:cost.user+cost.system, wall_ms:Math.round(performance.now()-start),
  finish_ms:finish, verified:null, input_sha256:null};
if (finish !== null) {
  assert.deepEqual(applied.subarray(0, stop), inputs.subarray(0, stop));
  Object.assign(row, check(sim, track, applied, finish), {verified:true});
}
console.log(JSON.stringify(row));
