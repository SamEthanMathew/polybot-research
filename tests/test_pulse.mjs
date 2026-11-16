// S1 pulse-pattern operators (tools/polysim/pulse.mjs) on deterministic fixtures.
import assert from "node:assert/strict";
import { test } from "node:test";
import { rng } from "../tools/polysim/edits.mjs";
import { PULSE_PARAMS, duty, modulate, pulseWindow, setSteer, shiftPattern, steerValue } from "../tools/polysim/pulse.mjs";
import { DOWN, LEFT, RIGHT, UP } from "../tools/polysim/transcript.mjs";

test("modulate hits the requested duty with carried rounding", () => {
  const k = new Uint8Array(1000);
  modulate(k, LEFT, 100, 900, 0.37, 13);
  assert.ok(Math.abs(duty(k, LEFT, 100, 900) - 0.37) < 0.01);
  assert.equal(duty(k, LEFT, 0, 100), 0);
  assert.equal(duty(k, LEFT, 900, 1000), 0);
});

test("setSteer writes one steering key and releases the other; steerValue reads it back", () => {
  const k = new Uint8Array(400).fill(RIGHT | UP);
  setSteer(k, 0, 400, 0.5, 10);
  assert.equal(duty(k, RIGHT, 0, 400), 0);
  assert.ok(Math.abs(steerValue(k, 0, 400) - 0.5) < 0.01);
  assert.equal(duty(k, UP, 0, 400), 1);
  setSteer(k, 0, 400, -0.25, 8);
  assert.ok(Math.abs(steerValue(k, 0, 400) + 0.25) < 0.01);
});

test("shiftPattern moves only the chosen bits inside the window", () => {
  const k = new Uint8Array(20);
  k[5] = LEFT | DOWN;
  shiftPattern(k, LEFT | RIGHT, 0, 20, 3);
  assert.equal(k[8] & LEFT, LEFT);
  assert.equal(k[5] & LEFT, 0);
  assert.equal(k[5] & DOWN, DOWN);
});

test("pulseWindow is deterministic per seed and changes only frames inside the window", () => {
  const base = new Uint8Array(3000);
  for (let f = 0; f < 3000; f++) base[f] = UP | (f % 20 < 7 ? LEFT : 0);
  const a = base.slice(), b = base.slice();
  const opsA = pulseWindow(rng(5), a, 1000, 2000, PULSE_PARAMS);
  const opsB = pulseWindow(rng(5), b, 1000, 2000, PULSE_PARAMS);
  assert.deepEqual(opsA, opsB);
  assert.deepEqual(a, b);
  for (let f = 0; f < 3000; f++) if (f < 1000 || f >= 2000) assert.equal(a[f], base[f]);
});
