// A1 sensitivity profile: pure helpers on deterministic fixtures, plus a small end-to-end run (skipped without the game cache)
// checking that the output does not depend on the thread count and that the rows are well formed.
import test from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {existsSync, mkdtempSync, readFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {FLIP_KEYS, applyFlip, changedRange, distanceToTrace, gridTimes} from '../tools/polysim/sensitivity.mjs';
import {DOWN, LEFT, RIGHT, UP} from '../tools/polysim/transcript.mjs';

test('grid leaves room for a full window and the end margin', () => {
  assert.deepEqual(gridTimes(1500, 100, 1000, 50), [0, 100, 200, 300, 400]);
  assert.deepEqual(gridTimes(1049, 100, 1000, 50), []);
  assert.deepEqual(gridTimes(1050, 100, 1000, 50), [0]);
});

test('one-tick flips cycle through the four keys, then move one frame later', () => {
  assert.deepEqual(FLIP_KEYS, [LEFT, RIGHT, DOWN, UP]);
  const keys = new Uint8Array(20);
  assert.deepEqual(applyFlip(keys, 10, 0), [10, LEFT]);
  assert.deepEqual(applyFlip(keys, 10, 3), [10, UP]);
  assert.deepEqual(applyFlip(keys, 10, 5), [11, RIGHT]);
  assert.equal(keys[10], LEFT | UP);
  assert.equal(keys[11], RIGHT);
  applyFlip(keys, 10, 0); // a flip is its own inverse
  assert.equal(keys[10], UP);
});

test('changed range spans the first to the last differing frame', () => {
  const a = new Uint8Array(30);
  const b = a.slice();
  assert.equal(changedRange(a, b, 0, 30), null);
  b[12] = 1; b[17] = 4;
  assert.deepEqual(changedRange(a, b, 0, 30), [12, 18]);
  assert.equal(changedRange(a, b, 18, 30), null);
});

test('distance is measured against the trace row of the same frame', () => {
  const pos = Float64Array.from([0, 0, 0, 1, 0, 0, 2, 0, 0]);
  assert.equal(distanceToTrace(pos, 3, 2, [1, 3, 4]), 5);
  assert.equal(distanceToTrace(pos, 3, 4, [0, 0, 0]), null);
  assert.equal(distanceToTrace(pos, 3, 0, [0, 0, 0]), null);
});

const cache = new URL('../.cache/polytrack/0.6.3/', import.meta.url).pathname;
const exportPath = new URL('../runs/leaderboard/summer-5-top50.json', import.meta.url).pathname;
const available = existsSync(`${cache}/tracks/summer-5.json`) && existsSync(exportPath);

test('a small profile is identical with 1 and 2 threads and has well-formed rows', {skip: !available && 'game cache not present', timeout: 300000}, () => {
  const dir = mkdtempSync(join(tmpdir(), 'sens-'));
  const run = (threads) => {
    const out = join(dir, `t${threads}.json`);
    execFileSync(process.execPath, ['tools/polysim/sensitivity.mjs', '--from', '45000', '--to', '45300', '--edits', '4', '--flips', '4',
      '--threads', String(threads), '--out', out], {cwd: new URL('..', import.meta.url).pathname, stdio: 'ignore'});
    return JSON.parse(readFileSync(out, 'utf8'));
  };
  const one = run(1);
  const two = run(2);
  assert.deepEqual(one.points, two.points);
  assert.deepEqual(one.points.map((p) => p.t), [45000, 45100, 45200]);
  for (const p of one.points) {
    assert.equal(p.rows.length, (4 + 4) * 2);
    for (const r of p.rows) {
      assert.equal(r.length, one.columns.length);
      assert.ok(['edit', 'flip'].includes(r[0]) && ['open', 'aligned'].includes(r[1]));
      assert.ok(r[3] > p.t && r[3] <= p.t + 1000);
      if (r[4] === 1) assert.equal(typeof r[5], 'number');
    }
  }
  // One-tick flips always change the transcript.
  assert.ok(one.points.every((p) => p.rows.filter((r) => r[0] === 'flip').every((r) => r[2] === 1)));
});
