import assert from "node:assert/strict";
import test from "node:test";
import {CAP, canStart, decisionBound, sweep} from "../tools/acg_crossref_recovery_core.mjs";
import {sweepFrom} from "../tools/acg_independent_recovery.mjs";
import {rng} from "../tools/polysim/edits.mjs";
import {proposalFor} from "../tools/polysim/mechanism.mjs";
import {G1_PARAMS} from "../tools/polysim/search_g1.mjs";

test("fixed-recovery budget reserves each full candidate pool and commit", () => {
  const bound = 129 * 4000 + 1000;
  assert.equal(decisionBound(4000, 18000), bound);
  assert.equal(decisionBound(17700, 18000), 130 * 300);
  assert.equal(canStart(CAP - bound, 4000, 18000), true);
  assert.equal(canStart(CAP - bound + 1, 4000, 18000), false);
  assert.throws(() => decisionBound(18000, 18000));
});

test("bounded sweep matches original decisions when the cap is not binding", () => {
  function run(original) {
    const car = {frames:1000, hasFinished:false, state:null};
    const sim = {ticks:0,
      snapshot(c) {return {...c};},
      restore(saved,c) {Object.assign(c,saved);},
      step(c) {this.ticks++; c.frames++; c.hasFinished = c.frames >= 1001; c.state = new ArrayBuffer(227); return c.state;}};
    const ref = {keys:new Uint8Array(60000), frames:20000}, applied = ref.keys.slice(), rand = rng(1);
    let draws = 0;
    const random = () => {draws++; return rand();};
    const path = original ? sweepFrom(sim,car,ref,applied,{beam:1,segment:1000,horizon:3000,candidates:128,
      limit:20000,cpLimits:null,propose:proposalFor("pulse"),opts:G1_PARAMS},random,()=>draws)
      : sweep(sim,car,ref,applied,null,20000,random,()=>draws).decisions;
    return {path,ticks:sim.ticks,frames:car.frames,finished:car.hasFinished,draws};
  }
  assert.deepEqual(run(false), run(true));
});

test("bounded sweep matches the original all-candidates-rejected path", () => {
  function run(original) {
    const car = {frames:1000, hasFinished:false, state:null};
    const sim = {ticks:0,
      snapshot(c) {return {...c};},
      restore(saved,c) {Object.assign(c,saved);},
      step(c) {this.ticks++; c.frames++; c.state = new ArrayBuffer(227); return c.state;}};
    const ref = {keys:new Uint8Array(60000), frames:20000}, applied = ref.keys.slice(), rand = rng(1);
    let draws = 0;
    const random = () => {draws++; return rand();};
    const path = original ? sweepFrom(sim,car,ref,applied,{beam:1,segment:1000,horizon:3000,candidates:128,
      limit:20000,cpLimits:[1000],propose:proposalFor("pulse"),opts:G1_PARAMS},random,()=>draws)
      : sweep(sim,car,ref,applied,[1000],20000,random,()=>draws).decisions;
    return {path,ticks:sim.ticks,frames:car.frames,finished:car.hasFinished,draws};
  }
  const result = run(false);
  assert.deepEqual(result, run(true));
  assert.equal(result.path[0].index, -1);
  assert.equal(result.ticks, 129);
});
