import assert from "node:assert/strict";
import test from "node:test";
import { CAP, canStart, decisionBound } from "../tools/acg_crossref_run.mjs";

test("reserves all 129 rollouts and the committed segment", () => {
  assert.equal(decisionBound(5000, 17277), 129 * 4000 + 1000);
  assert.equal(decisionBound(17000, 17277), 130 * 277);
});

test("budget admits an exact boundary and censors one tick above it", () => {
  const bound = decisionBound(5000, 17277);
  assert.equal(canStart(CAP - bound, 5000, 17277), true);
  assert.equal(canStart(CAP - bound + 1, 5000, 17277), false);
  assert.throws(() => decisionBound(17277, 17277));
});
