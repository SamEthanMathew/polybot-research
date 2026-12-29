import assert from "node:assert/strict";
import test from "node:test";
import {refinedWinner} from "../tools/polysim/acg_refined.mjs";

const keys = [new Uint8Array([0]), new Uint8Array([1]), new Uint8Array([2])];
const scores = [[0, 0], [1, -0.2], [2, -0.15]];

test("Only refine the clock, then re-rank the whole pool in stable input order", () => {
  assert.equal(refinedWinner(keys, scores, [0, 0, 0]), 1);
  assert.equal(refinedWinner(keys, scores, [0, -0.4, 0.2]), 2);
  assert.equal(refinedWinner(keys, scores, [0, -0.2, -0.15]), 0);
});

test("Reject invalid shifts or unpaired records", () => {
  assert.throws(() => refinedWinner(keys, scores, [0, 0.50001, 0]));
  assert.throws(() => refinedWinner(keys, scores, [0, 0]));
  assert.throws(() => refinedWinner(keys, scores, [0, NaN, 0]));
});
