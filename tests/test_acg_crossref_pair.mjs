import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import test from "node:test";
import {same, winner} from "../tools/acg_independent_pair.mjs";
import { observer } from "../tools/acg_crossref_pair_observer.mjs";
import { BOUND, CAP, canStart } from "../tools/acg_crossref_pair_core.mjs";
import {G1_PARAMS} from "../tools/polysim/search_g1.mjs";

test("reserves a complete worst-case decision before dispatch", () => {
  assert.equal(BOUND, 517000);
  assert.equal(canStart(CAP - BOUND), true);
  assert.equal(canStart(CAP - BOUND + 1), false);
  assert.throws(() => canStart(-1));
});

test("Once uses relaxed only through the first different decision", () => {
  function observe(scheme) {
    let draws = 0;
    const injected = {safe:{addLap() {}},
      pulse:(_random, scratch, start) => {draws++; scratch[start] = ((draws - 1) % 128) + 1;},
      values:car => car.index === 0 ? [1,1,1,1,false] : car.index === 1 ? [2,0,2,2,true] : [3,3,3,3,false],
      endScore:car => car.index === 0 ? 1 : car.index === 1 ? 2 : 3,
      safeScore:() => 0};
    const o = observer({}, scheme, () => draws, injected);
    for (let segment = 0; segment < 2; segment++) {
      const start = segment * 1000, scratch = new Uint8Array(2000);
      for (let i = 0; i < 129; i++) {
        if (i > 0) {scratch.fill(0); o.propose(()=>0, scratch, start, start + 1000);}
        const car = {index:i, frames:start+4000, hasFinished:false, state:null};
        const actual = o.score(car, start+4000, null);
        const expect = scheme === "once" && segment === 0 && i === 1 ? 0 : injected.endScore(car);
        assert.equal(actual, expect);
      }
    }
    return o.finish();
  }
  const standard = observe("standard"), once = observe("once");
  assert.equal(standard.first_split, 0);
  assert.equal(once.first_split, 0);
  assert.equal(standard.prefix_sha256, once.prefix_sha256);
  assert.deepEqual(standard.decisions.map(x=>x.selected), [0,0]);
  assert.deepEqual(once.decisions.map(x=>x.selected), [1,0]);
  assert.deepEqual(once.decisions.map(x=>x.draws), [128,256]);
});

test("observer reproduces the prior pair pilot on fixed synthetic pools", () => {
  const text = readFileSync(new URL("../tools/acg_independent_pair.mjs", import.meta.url), "utf8");
  const start = text.indexOf("function observer(ref, arm, drawCount) {");
  const stop = text.indexOf("\nexport function check(", start);
  assert(start >= 0 && stop > start);
  const previous = text.slice(start, stop);
  function exercise(scheme, old) {
    let draws = 0;
    class FakeSafe {addLap() {}}
    const pulse = (_random, scratch, start) => {draws++; scratch[start] = ((draws - 1) % 128) + 1;};
    const vals = car => car.index === 0 ? [1,1,1,1,false] : car.index === 1 ? [2,0,2,2,true] : [3,3,3,3,false];
    const score = car => car.index === 0 ? 1 : car.index === 1 ? 2 : 3;
    const safeScore = () => 0;
    const o = old ? new Function("assert", "createHash", "SafeSet", "SAFESET_PARAMS", "proposalFor", "g",
      "values", "endScore", "safeSetScore", "winner", "same", `${previous}\nreturn observer;`)(
        assert, createHash, FakeSafe, {}, () => pulse, G1_PARAMS, vals, score, safeScore, winner, same)(
        {}, scheme, () => draws)
      : observer({}, scheme, () => draws, {safe:new FakeSafe(), pulse, values:vals, endScore:score, safeScore});
    for (let segment = 0; segment < 2; segment++) {
      const s = segment * 1000, scratch = new Uint8Array(2000);
      for (let i = 0; i < 129; i++) {
        if (i) { scratch.fill(0); o.propose(()=>0, scratch, s, s+1000); }
        o.score({index:i, frames:s+4000, hasFinished:false, state:null}, s+4000, null);
      }
    }
    const result = o.finish();
    result.decisions = result.decisions.map(({selected, ...shared}) => shared);
    return result;
  }
  for (const arm of ["standard", "once"]) assert.deepEqual(exercise(arm, true), exercise(arm, false));
});
