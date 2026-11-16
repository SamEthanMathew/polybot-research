// S0 tracker helpers (tools/polysim/tracker.mjs) on synthetic fixtures.
import assert from "node:assert/strict";
import { test } from "node:test";
import { LEFT, RIGHT } from "../tools/polysim/transcript.mjs";
import { headingError, lateralOffset, steerFor } from "../tools/polysim/tracker.mjs";

// Reference travelling along +x at z = 0.
const pos = new Float64Array([0, 0, 0, 1, 0, 0, 2, 0, 0]);

test("lateral offset sign: right of +x travel is positive (+z by the measured convention)", () => {
  assert.equal(lateralOffset(pos, 3, 1, 1, 0), 0);
  assert.ok(lateralOffset(pos, 3, 1, 1, 2) > 0);
  assert.equal(lateralOffset(pos, 3, 1, 1, 2), 2);
  assert.equal(lateralOffset(pos, 3, 1, 1, -1.5), -1.5);
});

test("heading error wraps to (-180, 180]", () => {
  assert.equal(headingError(170, -170), -20);
  assert.equal(headingError(-170, 170), 20);
  assert.equal(headingError(10, 10), 0);
});

test("steering: right of the line or heading right -> LEFT; inside the deadband -> keep reference", () => {
  const p = { headingGain: 0.1, deadband: 0.2 };
  assert.equal(steerFor(0.5, 0, p), LEFT);
  assert.equal(steerFor(-0.5, 0, p), RIGHT);
  assert.equal(steerFor(0, -5, p), LEFT);
  assert.equal(steerFor(0.1, 0, p), null);
});
