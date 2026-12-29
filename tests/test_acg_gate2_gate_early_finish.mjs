// Regression: a valid donor that finishes during the gate horizon should not
// be treated as an invalid/infinite-score rollout. The model is synthetic;
// this tests gate policy semantics rather than PolyTrack physics.
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { Ledger, verifyComplete } from '../tools/acg_gate2_sim.mjs';
import { onePass } from '../tools/acg_gate2_search.mjs';

class Recording { recordFrame() {} serialize() { return 'synthetic'; } }

function fakeSimulator(donorFinishFrame = 1001, checkpointFrame = 500) {
  return {
    api: { Recording },
    createCar() { return { frames: 0, hasFinished: false, state: null }; },
    deleteCar() {},
    verify() { return true; },
    step(car, controls) {
      car.frames++;
      car.hasFinished = car.frames === 5000 || (car.frames >= donorFinishFrame && controls.up);
      const state = new ArrayBuffer(227);
      const bytes = new Uint8Array(state);
      if (car.hasFinished) bytes[11] = 2;
      bytes[car.hasFinished ? 15 : 12] = car.frames >= checkpointFrame ? 1 : 0;
      new DataView(state).setFloat32(car.hasFinished ? 17 : 14, car.frames, true);
      car.state = state;
      return state;
    },
    snapshot(car) { return { ...car, state: car.state?.slice(0) }; },
    restore(saved, car) { Object.assign(car, saved, { state: saved.state?.slice(0) }); },
  };
}

test('the gate accepts a verified faster donor finish inside its rollout horizon', () => {
  const sim = fakeSimulator(), track = {}, keys = new Uint8Array(5300);
  const incumbent = verifyComplete(sim, track, keys, 5000, [2500], 5300, new Ledger(5000, 1));
  const donorKeys = keys.slice();
  donorKeys.fill(1, 1000);
  const donor = {
    keys: donorKeys,
    input_sha256: createHash('sha256').update(donorKeys).digest('hex'),
    track_id: 'synthetic', alignment: 'absolute', source_id: 'synthetic',
    provenance: 'deterministic synthetic simulator', independent: 'unknown',
    acquisition_ticks: null, verifier_calls: null,
  };
  function run(mode) {
    return onePass({
      sim, track, trackId: 'synthetic', incumbent, referenceKeys: keys, referenceFrames: 5000,
      cutoff: 1000, deadlines: [2500], limit: 5300, ledger: new Ledger(100000, 1), seed: 1, mode, donor,
    });
  }
  const direct = run('donor');
  assert.equal(direct.reason, 'improved');
  assert.equal(direct.incumbent.finish, 1001);
  const gated = run('gate');
  assert.equal(gated.accepted, true, 'the earlier successful finish must not be rejected as incomplete');
  assert.equal(gated.reason, 'improved');
  assert.equal(gated.incumbent.finish, 1001);
});

test('the gate accepts a verified donor finish exactly at its rollout horizon', () => {
  const sim = fakeSimulator(4000), track = {}, keys = new Uint8Array(5300);
  const incumbent = verifyComplete(sim, track, keys, 5000, [2500], 5300, new Ledger(5000, 1));
  const donorKeys = keys.slice();
  donorKeys.fill(1, 1000);
  const donor = {
    keys: donorKeys,
    input_sha256: createHash('sha256').update(donorKeys).digest('hex'),
    track_id: 'synthetic', alignment: 'absolute', source_id: 'synthetic',
    provenance: 'deterministic synthetic simulator', independent: 'unknown',
    acquisition_ticks: null, verifier_calls: null,
  };
  const gated = onePass({
    sim, track, trackId: 'synthetic', incumbent, referenceKeys: keys, referenceFrames: 5000,
    cutoff: 1000, deadlines: [2500], limit: 5300, ledger: new Ledger(100000, 1), seed: 1,
    mode: 'gate', donor,
  });
  assert.equal(gated.accepted, true);
  assert.equal(gated.reason, 'improved');
  assert.equal(gated.incumbent.finish, 4000);
});

test('the gate rejects an early finish that misses a required checkpoint', () => {
  const sim = fakeSimulator(1001, 2000), track = {}, keys = new Uint8Array(5300);
  const incumbent = verifyComplete(sim, track, keys, 5000, [4000], 5300, new Ledger(5000, 1));
  const donorKeys = keys.slice();
  donorKeys.fill(1, 1000);
  const donor = {
    keys: donorKeys,
    input_sha256: createHash('sha256').update(donorKeys).digest('hex'),
    track_id: 'synthetic', alignment: 'absolute', source_id: 'synthetic',
    provenance: 'deterministic synthetic simulator', independent: 'unknown',
    acquisition_ticks: null, verifier_calls: null,
  };
  const gated = onePass({
    sim, track, trackId: 'synthetic', incumbent, referenceKeys: keys, referenceFrames: 5000,
    cutoff: 1000, deadlines: [4000], limit: 5300, ledger: new Ledger(12010, 1), seed: 1,
    mode: 'gate', donor,
  });
  assert.equal(gated.accepted, false);
  assert.equal(gated.incumbent, incumbent);
});
