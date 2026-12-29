// Unit tests use synthetic state bytes only, no game files or pre-existing runs.
import assert from "node:assert/strict";
import { test } from "node:test";
import { meter, same, terms, transfer, values, winner } from "../tools/polysim/acg_penalty.mjs";
import { attempt, jobBudget, nextKeys, segmentBudget, streamLabel } from "../tools/polysim/acg_transfer.mjs";
import { endScore, G1_PARAMS, selectBeam } from "../tools/polysim/search_g1.mjs";

test("joint gate includes both boundaries and keeps lag and positive speed deficit", () => {
  assert.deepEqual(terms(-1, 2, 1, 30), [369, 19, 169, 219, true]);
  assert.deepEqual(terms(-1, 1, -1, 5), [124, -1, 24, 99, true]);
  for (const [d, a] of [[2.000001, 20], [0.1, 30.000001]]) {
    const [j, r, x, y, hit] = terms(-4, d, 3, a);
    assert.deepEqual([r, x, y, hit], [j, j, j, false]);
  }
});

function reference(frames) {
  return { frames, pos: new Float64Array(frames * 3), heading: new Float64Array(frames),
    speed: new Float64Array(frames), keys: new Uint8Array(60000), crossings: [] };
}
function state(x = 0) {
  const s = new ArrayBuffer(227), v = new DataView(s);
  v.setFloat32(14, x, true);
  v.setFloat32(38, 1, true);
  return s;
}

test("choose the nearest position before testing eligibility, with no rematch if heading fails", () => {
  const ref = reference(2);
  ref.pos[3] = 0.2;
  ref.heading[0] = 31;
  const car = { frames: 2, state: state(0.05), hasFinished: false };
  const scratch = new Float64Array(3);
  const j = endScore(car, ref, 2, G1_PARAMS, scratch);
  assert.deepEqual(values(car, ref, 2, scratch), [j, j, j, j, false]);
  ref.heading[0] = 1;
  assert.equal(values(car, ref, 2, scratch)[1], 1);
  ref.heading[0] = 359;
  assert.equal(values(car, ref, 2, scratch)[1], 1);
});

test("position lookup respects both the temporal window and stable ties", () => {
  const ref = reference(8100);
  const car = { frames: 4102, state: state(), hasFinished: false };
  // The first of many identical points inside the window is exactly four seconds behind.
  assert.deepEqual(values(car, ref, car.frames, new Float64Array(3)), [4000, 4000, 4000, 4000, true]);
});

test("a truncation and a finish keep their original priorities", () => {
  const ref = reference(2000), car = { frames: 1500, hasFinished: false, state: state() };
  const p = new Float64Array(3);
  assert.deepEqual(values(car, ref, 1600, p), [Infinity, Infinity, Infinity, Infinity, false]);
  car.hasFinished = true;
  assert.deepEqual(values(car, ref, 1600, p), [-1000500, -1000500, -1000500, -1000500, false]);
});

test("stable width-one ranking and equivalence of commitments", () => {
  const keys = [1, 2, 2, 3].map(v => Uint8Array.of(0, v));
  const scores = [[4, 5], [-1, 1], [-1, 0], [Infinity, 0]];
  for (const col of [0, 1]) {
    const pool = scores.map((s, i) => ({ parent: 0, keys: keys[i], score: s[col], index: i }));
    assert.equal(winner(scores, col), selectBeam(pool, 1)[0].index);
  }
  assert.equal(winner([[Infinity], [NaN]], 0), -1);
  assert(same(keys, -1, -1) && !same(keys, 1, -1));
  assert(same(keys, 1, 2) && !same(keys, 0, 2));
});

test("non-overlapping stream intervals and integer caps", () => {
  assert.equal(jobBudget(22035), 266000000);
  assert.equal(transfer.length, 11);
  let previous = 0;
  for (const track of transfer) for (let rep = 0; rep < 5; rep++) {
    const first = streamLabel(track, rep, 0);
    assert(first > previous);
    previous = streamLabel(track, rep, 999999);
    assert.equal(previous - first, 999999);
    assert.throws(() => streamLabel(track, rep, 1000000));
  }
  assert.equal(segmentBudget(30000, 0), 517000);
  assert.equal(segmentBudget(12527, 12000), 527 * 130);
});

test("incumbent padding retains post-finish bytes as in the historical coordinator", () => {
  const keys = nextKeys({ frames: 2, keys: Uint8Array.of(1, 2, 4, 8) });
  assert.equal(keys.length, 60000);
  assert.deepEqual([...keys.slice(0, 6)], [1, 2, 4, 8, 8, 8]);
  assert.equal(keys.at(-1), 8);
});

function synthetic(finish) {
  const s = state();
  return meter({
    createCar: () => ({ frames: 0, state: null, hasFinished: false }),
    step(car) {
      car.frames++;
      car.state = s;
      car.hasFinished = car.frames === finish;
      return s;
    },
    deleteCar() {},
    snapshot: car => ({ ...car }),
    restore: (snapshot, car) => Object.assign(car, snapshot),
  });
}

test("reject an unaffordable segment before spending a step, admit an exact fit", () => {
  const ref = reference(20), budget = segmentBudget(320, 0);
  for (const arm of ["standard", "relaxed"]) {
    const under = attempt(synthetic(4), {}, ref, budget-1, 77, arm);
    assert.deepEqual(under, { result: null, interrupted: true, steps: 0, segments: 0 });
    const fits = attempt(synthetic(4), {}, ref, budget, 77, arm);
    assert.equal(fits.result.frames, 4);
    assert.equal(fits.steps, 130 * 4);
    assert.equal(fits.interrupted, false);
    const failed = attempt(synthetic(Infinity), {}, ref, budget, 77, arm);
    assert.deepEqual(failed, { result: null, interrupted: false, steps: budget, segments: 1 });
  }
});

test("the second segment sees first-segment charges before the planner reports them", () => {
  const ref = reference(701);
  const first = segmentBudget(1001, 0);
  const interrupted = attempt(synthetic(Infinity), {}, ref, first + 129, 77, "relaxed");
  assert.deepEqual(interrupted, { result: null, interrupted: true, steps: first, segments: 1 });
  const admitted = attempt(synthetic(1001), {}, ref, first + 130, 77, "standard");
  assert.equal(admitted.interrupted, false);
  assert.equal(admitted.result.frames, 1001);
  assert.equal(admitted.steps, first + 130);
});


test("a changed ranking must promote an eligible endpoint by at most 350 ms", () => {
  const endpoints = [];
  for (const lag of [-4000, -351, -350, -1, 0, 1, 350, 351, 4000]) {
    for (const d of [0, 0.125, 1, 2, 2.125]) for (const theta of [0, 5, 30, 31]) {
      for (const speed of [-5, 0, 5]) endpoints.push(terms(lag, d, speed, theta));
    }
  }
  let changed = 0, bound = 0;
  for (const a of endpoints) for (const b of endpoints) {
    // Consider both candidate orders, including a tie on either criterion.
    if (winner([a, b], 0) === winner([a, b], 1)) continue;
    const [first, second] = a[0] <= b[0] ? [a,b] : [b,a];
    const difference = (second[0]-second[1])-(first[0]-first[1]);
    assert(second[4] && difference > 0 && second[0]-first[0] <= difference && difference <= 350);
    bound = Math.max(bound, second[0]-first[0]);
    changed++;
  }
  assert(changed > 0);
  assert.equal(bound, 350);
});


import { refinement } from "../tools/polysim/acg_time_check.mjs";

test("the timing correction interpolates only adjacent points and is bounded by half a tick", () => {
  const ref=reference(4);
  ref.pos.set([0,0,0, 2,0,0, 4,0,0, 4,0,5]);
  assert.equal(refinement(ref,[0,1,0],2),0);
  assert.equal(refinement(ref,[2.5,0,0],2),0.25);
  assert.equal(refinement(ref,[1.5,0,0],2),-0.25);
  assert.equal(refinement(ref,[1,0,0],2),.5);
  assert.equal(refinement(ref,[4,0,4],2),-.2);
  assert.equal(refinement(ref,[5,0,0],2),0);
  assert.equal(refinement(ref,[3.5,0,2],2),.4);
});

test("the timing check handles repeated reference points and the original temporal boundary", () => {
  const ref=reference(3);
  ref.pos.set([0,0,0, 0,0,0, 1,0,0]);
  assert.equal(refinement(ref,[.25,0,0],1),0);
  assert.equal(refinement(ref,[.25,0,0],4001),.25);
  assert.equal(refinement(ref,[.25,0,0],4002),0);
});
