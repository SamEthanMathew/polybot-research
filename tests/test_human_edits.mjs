// diffOps: deterministic fixtures for each operator and for the Phase 2 support limits.
import test from 'node:test';
import assert from 'node:assert/strict';
import {diffOps} from '../tools/polysim/human_edits.mjs';

function keys(presses, length = 1200, bit = 2) {
  const k = new Uint8Array(length);
  for (const [from, to] of presses) for (let f = from; f < to; f++) k[f] |= bit;
  return k;
}

test('identical segments give no edits', () => {
  assert.deepEqual(diffOps(keys([[100, 200]]), keys([[100, 200]]), 0, 1000), []);
});

test('a moved edge is a shift, in the sign convention of the operators', () => {
  assert.deepEqual(diffOps(keys([[100, 200]]), keys([[100, 216]]), 0, 1000), ['shift:2@200+16']);
  assert.deepEqual(diffOps(keys([[100, 200]]), keys([[84, 200]]), 0, 1000), ['shift:2@100-16']);
});

test('an edge moved beyond the shift limit is not a shift', () => {
  assert.deepEqual(diffOps(keys([[100, 200]]), keys([[100, 240]]), 0, 1000), ['flip:2@200+40']);
});

test('a missing press is a remove and an extra press is a flip', () => {
  assert.deepEqual(diffOps(keys([[100, 200], [400, 450]]), keys([[100, 200]]), 0, 1000), ['remove:2@400+50']);
  assert.deepEqual(diffOps(keys([[100, 200]]), keys([[100, 200], [400, 450]]), 0, 1000), ['flip:2@400+50']);
});

test('flips outside the Phase 2 lengths are dropped', () => {
  assert.deepEqual(diffOps(keys([]), keys([[400, 402]]), 0, 1000), []);
  assert.deepEqual(diffOps(keys([]), keys([[300, 600]]), 0, 1000), []);
});

test('differences outside the segment are ignored and each key is handled separately', () => {
  assert.deepEqual(diffOps(keys([[1100, 1150]]), keys([]), 0, 1000), []);
  const base = keys([[100, 200]]);
  const human = keys([[100, 210]]);
  for (let f = 500; f < 560; f++) human[f] |= 8;
  assert.deepEqual(diffOps(base, human, 0, 1000), ['shift:2@200+10', 'flip:8@500+60']);
});
