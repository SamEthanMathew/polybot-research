// Sensitivity of Once to replacing the matched clock at the original split only.
// Stdout includes private inputs for validation by tools/acg_refined_runs.py.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { rng } from "./edits.mjs";
import { check, config, environment, meter, same, values, winner } from "./acg_penalty.mjs";
import { refinement } from "./acg_time_check.mjs";
import { referenceTrace, statePosition } from "./repair.mjs";
import { SafeSet, SAFESET_PARAMS, safeSetScore } from "./safeset.mjs";
import { beamSweep, endScore, G1_PARAMS, selectBeam } from "./search_g1.mjs";

export function refinedWinner(keys, costs, shifts) {
  assert.equal(keys.length, costs.length);
  assert.equal(keys.length, shifts.length);
  const pool = costs.map((v, index) => {
    const shift = shifts[index];
    assert(Number.isFinite(v[1]) && Number.isFinite(shift) && Math.abs(shift) <= 0.5+1e-9);
    return {parent: 0, index, score: v[1] - shift, keys: keys[index]};
  });
  const best = selectBeam(pool, 1)[0].index;
  assert.equal(best, winner(pool.map(x => [x.score]), 0));
  return best;
}

async function rerun({once, measured, timing}) {
  const {track: name, seed, worker, stream, first_split: split} = once;
  assert.equal(once.scheme, "once");
  assert([0,1000].includes(split) && worker >= 0 && worker < 8);
  assert.equal(1000 * seed + worker, stream);
  for (const data of [measured, timing]) {
    assert.deepEqual([data.track, data.seed, data.worker], [name, seed, worker]);
    assert.equal(data.prefix_sha256, once.prefix_sha256);
  }
  const {sim, track, keys, frames} = await environment(name);
  const start = performance.now(), cpu = process.cpuUsage();
  const counter = meter(sim);
  const ref = referenceTrace(counter, track, keys.slice(), frames);
  const safe = new SafeSet(SAFESET_PARAMS);
  assert(safe.addLap(ref, "initial"));
  const opts = config(ref);
  assert.equal(opts.beam, 1);
  const random = rng(stream);
  let ticks = frames, draws = 0, s = 0, selected = null, prefix = null;
  const hash = createHash("sha256"), decisions = [];
  let inputs = [], costs = [], shifts = [];
  function propose(prng, scratch, begin, end) {
    assert.equal(begin, s);
    if (inputs.length === 0) inputs.push(scratch.slice(begin, end));
    assert.equal(inputs.length, costs.length);
    opts.propose(prng, scratch, begin, end);
    inputs.push(scratch.slice(begin, end));
  }
  function score(car, end, p) {
    const v = values(car, ref, end, p);
    const ordinary = endScore(car, ref, end, G1_PARAMS, p);
    assert.equal(ordinary, v[0]);
    const single = safeSetScore(car, ref, end, G1_PARAMS, p, safe, () => ordinary);
    costs.push([...v, single]);
    // Hash the original alternatives and states in the same format as the
    // parent study. The refinement is separately checked for every candidate.
    hash.update(JSON.stringify([car.frames, car.hasFinished, end, v, single]));
    if (car.state) hash.update(new Uint8Array(car.state));
    let active = ordinary;
    if (s === split) {
      assert(!car.hasFinished && car.frames === end);
      const shift = refinement(ref, statePosition(car.state, p), car.frames - 1);
      assert.equal(shift, timing.shifts[shifts.length]);
      assert.deepEqual(v.slice(0, 2), measured.scores[shifts.length]);
      shifts.push(shift);
      active = v[1] - shift;
    }
    if (costs.length === 129) {
      assert.equal(inputs.length, 129);
      for (const entry of inputs) hash.update(entry);
      const winners = [0, 1, 5, 2, 3].map(i => winner(costs, i));
      const choices = winners.map(i => i < 0 ? -1 : inputs.findIndex((_, j) => same(inputs, i, j)));
      const decision = {s, draws, gated: costs.filter(v => v[4]).length, winners, choices};
      decisions.push(decision);
      hash.update(JSON.stringify(decision));
      if (s <= split) assert.deepEqual(decision, once.decisions[s / 1000]);
      if (s < split) assert.equal(choices[0], choices[1]);
      if (s === split) {
        prefix = hash.copy().digest("hex");
        assert.equal(prefix, once.prefix_sha256);
        const classes = inputs.map((_, i) => inputs.findIndex((_, j) => same(inputs, i, j)));
        assert.deepEqual(classes, timing.classes);
        const best = refinedWinner(inputs, costs, shifts);
        assert.equal(best, timing.refined_winners[1]);
        assert.notEqual(classes[best], choices[0]);
        selected = {index: best, choice: classes[best], changed: classes[best] !== choices[1]};
      }
      s += 1000;
      inputs = [];
      costs = [];
      shifts = [];
    }
    return active;
  }
  const result = beamSweep(counter, track, ref, () => {draws++; return random();},
    {...opts, propose, score, onTicks: n => {ticks += n;}});
  assert.equal(ticks, counter.ticks);
  assert(selected && prefix);
  assert.equal(inputs.length + costs.length + shifts.length, 0);
  const cost = process.cpuUsage(cpu);
  const row = {
    track: name, seed, worker, stream, scheme: "refined", base_ms: frames,
    first_split: split, prefix_sha256: prefix, path_sha256: hash.digest("hex"), decisions, selected,
    ticks, cpu_us: cost.user + cost.system, wall_ms: Math.round(performance.now() - start),
    finish_ms: null, input_sha256: null, verified: null, first_changed: null, n_changed: null,
  };
  if (result) {
    Object.assign(row, check(sim, track, result.keys, result.frames),
      {finish_ms:result.frames, verified:true, first_changed:-1, n_changed:0});
    for (let i = 0; i < result.frames; i++) {
      if (keys[i] !== result.keys[i]) {
        if (row.first_changed < 0) row.first_changed = i;
        row.n_changed++;
      }
    }
  }
  if (!selected.changed) {
    for (const [k, value] of Object.entries(once)) {
      if (!["scheme", "wall_ms", "cpu_us"].includes(k)) assert.deepEqual(row[k], value, k);
    }
  }
  return row;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href)
  console.log(JSON.stringify(await rerun(JSON.parse(readFileSync(0, "utf8")))));
