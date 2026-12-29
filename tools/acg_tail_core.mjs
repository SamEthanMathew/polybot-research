// Reconstruct archived commitments, then extend only after the original cap.
import assert from "node:assert/strict";
import { sha } from "./polysim/acg_penalty.mjs";
import { skipDecisions } from "./polysim/acg_deadline.mjs";
import { rng } from "./polysim/edits.mjs";
import { proposalFor } from "./polysim/mechanism.mjs";
import { alignedReplay, alignIndex, drive, stateCheckpoint, stateHeading, statePosition, stateSpeed } from "./polysim/repair.mjs";
import { endScore, G1_PARAMS, selectBeam } from "./polysim/search_g1.mjs";

export const OLD = 300, LATE = 2000, WINDOW = LATE-OLD;
export const SEARCH_BOUND = 129 * (WINDOW + WINDOW - 1000) + WINDOW;

export function point(car) {
  return {frame:car.frames, finished:car.hasFinished, checkpoint:stateCheckpoint(car.state),
    state_sha256:sha(new Uint8Array(car.state))};
}

export function releaseMeasurement(car, ref) {
  const t = car.frames-1, {j,dist} = alignIndex(ref,statePosition(car.state),t,4000);
  const angle = Math.abs(((stateHeading(car.state)-ref.heading[j]+540)%360)-180);
  return {distance:dist, heading:angle, lag:t-j, speed_deficit:ref.speed[j]-stateSpeed(car.state),
    value:endScore(car,ref,car.frames,G1_PARAMS,new Float64Array(3))};
}

export function stream(seed, skip=0) {
  assert(Number.isSafeInteger(seed) && seed === (seed >>> 0));
  assert(Number.isSafeInteger(skip) && skip >= 0);
  const next = rng(seed);
  let draws = 0;
  const random = () => { ++draws; return next(); };
  while (draws < skip) random();
  return {random,get draws() {return draws;}};
}

// Log indices determine the action. Reconstruct each unedited segment by
// simulating only its commitment, since lookahead cannot change earlier keys.
// Direct byte comparisons with the saved finishes check this shortcut.
export function reconstruct(sim, car, ref, applied, prior) {
  const limit = ref.frames+OLD;
  assert.equal(car.frames,prior.prefix_ticks);
  assert.equal(limit,prior.base_ms+OLD);
  const gen = stream(prior.stream), propose = proposalFor("pulse");
  skipDecisions(propose,gen.random,ref.keys,car.frames);
  assert.equal(gen.draws,prior.draws);
  const scratch = ref.keys.slice();
  assert(scratch instanceof Uint8Array && !Buffer.isBuffer(scratch));
  let baseSteps = 0, commits = 0;
  for (const d of prior.path) {
    assert(!car.hasFinished && car.frames < limit);
    assert.equal(car.frames,d.a);
    const a = d.a, b = Math.min(limit,a+1000), save = sim.snapshot(car);
    scratch.set(applied);
    baseSteps += drive(sim,car,alignedReplay(ref),scratch,b,[]).ticks;
    const base = scratch.slice(a,b);
    let chosen = d.index === 0 ? base : null;
    // Pulse reads and edits only [a,b). Restore the unedited bytes each time.
    for (let i=1; i<=128; ++i) {
      scratch.set(base,a);
      propose(gen.random,scratch,a,b);
      if (d.index === i) chosen = scratch.slice(a,b);
    }
    assert.equal(gen.draws,d.draws);
    assert(chosen && chosen.length === b-a);
    sim.restore(save,car);
    commits += drive(sim,car,f=>chosen[f-a],applied,b,[]).ticks;
  }
  assert.equal(car.frames,prior.end_frame);
  assert.equal(car.hasFinished,prior.terminal === "finish");
  assert.equal(car.frames,prior.finish_ms ?? limit);
  assert.equal(commits,car.frames-prior.prefix_ticks);
  return {base_steps:baseSteps,commit_steps:commits,decisions:prior.path.length,
    end_draws:gen.draws,decision_sha256:sha(JSON.stringify(prior.path.map(d=>[d.a,d.index,d.draws,d.steps])))};
}

export function endpoint(car, applied) {
  return {...point(car), input_sha256:sha(applied.subarray(0,car.frames))};
}

// Standard sweep restarts at the old final frame rather than at the next
// whole second of the original recording. No earlier controls are editable.
export function standardTail(sim, car, ref, applied, seed, drawsAtLimit, aligned) {
  const cap = ref.frames+LATE, start = sim.ticks;
  assert(!car.hasFinished && car.frames === ref.frames+OLD);
  const scratch = ref.keys.slice(), p = new Float64Array(3), propose = proposalFor("pulse");
  const gen = stream(seed,drawsAtLimit), path = [];
  let firstUnedited;
  while (car.frames < cap && !car.hasFinished) {
    const a = car.frames, b = Math.min(a+1000,cap), end = Math.min(b+3000,cap);
    const before = sim.ticks, saved = sim.snapshot(car), pool = [];
    assert.equal(end,cap);
    for (let index=0; index<=128; ++index) {
      sim.restore(saved,car);
      scratch.set(applied);
      const follow = alignedReplay(ref);
      let keys;
      if (index === 0) {
        drive(sim,car,follow,scratch,end,[]);
        if (path.length === 0) {
          firstUnedited = endpoint(car,scratch);
          assert.deepEqual(firstUnedited,aligned);
        }
        keys = scratch.slice(a,b);
        applied.set(keys,a);
      } else {
        propose(gen.random,scratch,a,b);
        keys = scratch.slice(a,b);
        drive(sim,car,(f,s)=>f<b ? keys[f-a] : follow(f,s),scratch,end,[]);
      }
      const score = endScore(car,ref,end,G1_PARAMS,p);
      assert(Number.isFinite(score));
      pool.push({parent:0, index, keys, score});
    }
    const choice = selectBeam(pool,1)[0];
    assert(choice);
    const rollout = sim.ticks-before;
    sim.restore(saved,car);
    const commit = drive(sim,car,f=>choice.keys[f-a],applied,b,[]).ticks;
    assert(rollout <= 129 * (cap-a) && commit <= b-a);
    path.push({a, rollout, commit, index:choice.index, draws:gen.draws});
  }
  assert(path.length >= 1 && path.length <= 2);
  assert(sim.ticks-start <= SEARCH_BOUND);
  return {path, first_unedited:firstUnedited};
}
