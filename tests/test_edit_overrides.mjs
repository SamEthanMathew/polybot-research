// Named edit distributions used by bruteforce --edit-params.
import test from "node:test";
import assert from "node:assert/strict";
import { EDIT_PARAMS, SMALL_EDIT_PARAMS, editOverrides } from "../tools/polysim/edits.mjs";

test("the default changes nothing", () => {
  assert.deepEqual(editOverrides("phase2"), {});
});

test("small replaces the operator distribution and keeps the window range", () => {
  const params = { ...EDIT_PARAMS, candidates_per_window: 300, checkpoint_slack_ms: 200 };
  Object.assign(params, editOverrides("small"));
  assert.equal(params.shift_ms, SMALL_EDIT_PARAMS.shift_ms);
  assert.deepEqual(params.flip_ms, [5, 20]);
  assert.equal(params.extra_edits_poisson_mean, 0.3);
  assert.deepEqual(params.window_ms, EDIT_PARAMS.window_ms);
  assert.equal(params.candidates_per_window, 300);
  assert.equal(params.checkpoint_slack_ms, 200);
});

test("an unknown name is refused", () => {
  assert.throws(() => editOverrides("tiny"), /unknown edit params/);
});
