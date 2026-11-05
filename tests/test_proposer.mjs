// Phase 4 proposer: deterministic fixtures only (no game files). The edit-descriptor fixture is shared with
// tests/test_phase4_ranker.py, so the Node and Python encodings cannot drift apart.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {FEATURE_SIZE, FEATURE_VERSION} from '../tools/polysim/controller.mjs';
import {rng} from '../tools/polysim/edits.mjs';
import {INPUT_SIZE, editDescriptor, loadRanker, makeProposer} from '../tools/polysim/proposer.mjs';

const fixture = JSON.parse(readFileSync(new URL('./fixtures/phase4-edit-descriptor.json', import.meta.url)));
const DESC = INPUT_SIZE - FEATURE_SIZE - 1;

function linearRanker(weights, {stateFree = false} = {}) {
  return {schema: 'polybot.phase4-ranker.v1', feature_version: FEATURE_VERSION, state_free: stateFree,
    input_mean: new Array(INPUT_SIZE).fill(0), input_std: new Array(INPUT_SIZE).fill(1),
    layers: [{w: [weights], b: [0]}]};
}

function fakeRef(frames = 3000) {
  const keys = new Uint8Array(frames);
  for (let f = 0; f < frames; f++) keys[f] = Math.floor(f / 50) % 2 ? 1 : 3;
  return {frames, keys, pos: new Float64Array(3 * frames), heading: new Float64Array(frames),
    speed: new Float64Array(frames)};
}

test('editDescriptor matches the Python encoding, including the cap at three edits', () => {
  const out = new Float32Array(DESC + 2).fill(9);
  editDescriptor(fixture.ops, fixture.s0, out, 1);
  assert.equal(out[0], 9, 'must not write before the offset');
  assert.equal(out[DESC + 1], 9, 'must not write past the descriptor');
  fixture.expected.forEach((v, i) => assert.ok(Math.abs(out[1 + i] - v) < 1e-6, `index ${i}`));
});

test('editDescriptor rejects text it cannot parse', () => {
  assert.throws(() => editDescriptor(['insert:1@5+3'], 0, new Float32Array(DESC), 0), /unparsed edit/);
});

test('loadRanker applies normalisation, ReLU on hidden layers and the linear output', () => {
  const r = linearRanker(new Array(INPUT_SIZE).fill(0));
  r.input_mean[0] = 1; r.input_std[0] = 2;
  r.layers = [{w: [[1, ...new Array(INPUT_SIZE - 1).fill(0)], [-1, ...new Array(INPUT_SIZE - 1).fill(0)]], b: [0, 0]},
    {w: [[3, 5]], b: [1]}];
  const raw = new Float32Array(INPUT_SIZE);
  raw[0] = 5; // normalised to 2: hidden = [2, max(0, -2)] = [2, 0]; output = 3 * 2 + 1
  assert.equal(loadRanker(r)(raw), 7);
});

test('a state-free ranker ignores the state and progress inputs', () => {
  const weights = new Array(INPUT_SIZE).fill(1);
  const rank = loadRanker(linearRanker(weights, {stateFree: true}));
  const raw = new Float32Array(INPUT_SIZE);
  raw[0] = 100; raw[FEATURE_SIZE] = 100; raw[FEATURE_SIZE + 1] = 2;
  assert.equal(rank(raw), 2);
});

test('loadRanker refuses another schema or input size', () => {
  assert.throws(() => loadRanker({...linearRanker([]), schema: 'x'}), /mismatch/);
  assert.throws(() => loadRanker({...linearRanker([]), input_mean: [0]}), /input size/);
});

test('makeProposer returns null without a start state', () => {
  const propose = makeProposer(() => 0);
  assert.equal(propose({s0: 0, s1: 1000, base: new Uint8Array(3000), state: null, ref: fakeRef(), random: rng(1), count: 128}),
    null);
});

test('makeProposer keeps the top-ranked edits, then a random mixture, at the same candidate count', () => {
  const stats = {proposer_ms: 0, proposer_segments: 0};
  // Rank by edit count (input FEATURE_SIZE + 1): fewer edits are predicted better.
  const weights = new Array(INPUT_SIZE).fill(0);
  weights[FEATURE_SIZE + 1] = 1;
  const propose = makeProposer(loadRanker(linearRanker(weights)), {pool: 32, top: 4, stats});
  const ref = fakeRef();
  const args = {s0: 1000, s1: 2000, base: ref.keys.slice(), state: new ArrayBuffer(400), ref, random: rng(5), count: 8};
  const chosen = propose(args);
  assert.equal(chosen.length, 8);
  assert.equal(new Set(chosen).size, 8, 'no candidate is chosen twice');
  chosen.forEach((c) => assert.equal(c.keys.length, 1000));
  const counts = chosen.map((c) => c.ops.length);
  assert.ok(Math.max(...counts.slice(0, 4)) <= Math.min(...counts.slice(4)), `top four rank first: ${counts}`);
  assert.equal(stats.proposer_segments, 1);
  const repeat = makeProposer(loadRanker(linearRanker(weights)), {pool: 32, top: 4})({...args, random: rng(5)});
  assert.deepEqual(repeat.map((c) => c.ops), chosen.map((c) => c.ops), 'deterministic for a seed');
});
