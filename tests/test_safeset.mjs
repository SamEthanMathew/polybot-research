// S2 safe set (tools/polysim/safeset.mjs): deterministic fixtures, no game access.
import assert from "node:assert/strict";
import { test } from "node:test";
import { SAFESET_PARAMS, SafeSet, safeSetScore } from "../tools/polysim/safeset.mjs";

/** A straight lap along +x at `v` m/s, 1 ms per frame, heading `h` degrees. */
function lap(frames, { v = 30, y = 0, h = 90 } = {}) {
  const pos = new Float64Array(3 * frames), speed = new Float64Array(frames), heading = new Float64Array(frames);
  for (let i = 0; i < frames; i++) { pos[3 * i] = (i + 1) * v / 1000; pos[3 * i + 1] = y; speed[i] = v; heading[i] = h; }
  return { frames, pos, speed, heading, keys: new Uint8Array(frames) };
}

test("time-to-go of trace index i is frames - (i + 1)", () => {
  const s = new SafeSet({ radius: 2, headingTolDeg: 20 });
  s.addLap(lap(1000));
  assert.equal(s.size, 1000);
  assert.equal(s.ttg[0], 999);
  assert.equal(s.ttg[999], 0);
  const hit = s.nearest(Float64Array.of(15, 0, 0), 90); // x = 15 m is index 499 at 30 m/s
  assert.equal(hit.row, 499);
  assert.equal(hit.ttg, 500);
  assert.ok(hit.dist < 1e-9);
});

test("nearest row: closest by distance across laps, ties to the smaller time-to-go", () => {
  const s = new SafeSet({ radius: 2, headingTolDeg: 20 });
  s.addLap(lap(1000, { y: 0 }));
  s.addLap(lap(900, { y: 1 })); // a faster lap 1 m to the side
  assert.equal(s.nearest(Float64Array.of(15, 0.2, 0), 90).ttg, 500); // nearer the first lap
  assert.equal(s.nearest(Float64Array.of(15, 0.8, 0), 90).ttg, 400); // nearer the second lap (900 - 500)
  const t = new SafeSet({ radius: 2, headingTolDeg: 20 });
  t.addLap(lap(1000)); t.addLap(lap(950)); // same positions, equal distance
  assert.equal(t.nearest(Float64Array.of(15, 0, 0), 90).ttg, 450);
});

test("radius and heading tolerance gate the lookup (fallback cases)", () => {
  const s = new SafeSet({ radius: 2, headingTolDeg: 20 });
  s.addLap(lap(1000));
  assert.equal(s.nearest(Float64Array.of(15, 2.5, 0), 90), null); // beyond r
  assert.equal(s.nearest(Float64Array.of(15, 0, 0), 120), null); // heading off by 30 degrees
  assert.notEqual(s.nearest(Float64Array.of(15, 1.9, 0), 105), null);
  assert.notEqual(s.nearest(Float64Array.of(15, 0, 0), 90 + 360 - 1), null); // wraps around 360
  assert.equal(new SafeSet().nearest(Float64Array.of(0, 0, 0), 0), null); // empty set
});

test("safe-set update: a lap with the same id is added once", () => {
  const s = new SafeSet();
  assert.equal(s.addLap(lap(100), "a"), true);
  assert.equal(s.addLap(lap(100), "a"), false);
  assert.equal(s.addLap(lap(90), "b"), true);
  assert.equal(s.size, 190);
  assert.equal(s.laps.size, 2);
});

// safeSetScore with a fake car: statePosition / stateHeading / stateSpeed read the state record, so these tests stub
// a finished car and unfinished rollouts here; the hit and fallback branches on real states are in test_search_g1.mjs.
test("safeSetScore: finished and unfinished branches", () => {
  const s = new SafeSet();
  s.addLap(lap(1000));
  const ref = { frames: 1000 };
  const opts = { speedPenaltyMs: 20 };
  const p = new Float64Array(3);
  assert.equal(safeSetScore({ hasFinished: true, frames: 980 }, ref, 900, opts, p, s, () => 0), 980 - 1e6);
  assert.equal(safeSetScore({ hasFinished: false, state: null, frames: 950 }, ref, 900, opts, p, s, () => 0), Infinity);
  assert.equal(safeSetScore({ hasFinished: false, state: new ArrayBuffer(64), frames: 800 }, ref, 900, opts, p, s, () => 0), Infinity);
});

test("S2 knobs are frozen as declared (r 2 m, heading tol 30 deg)", () => {
  assert.deepEqual(SAFESET_PARAMS, { radius: 2, headingTolDeg: 30 });
});
