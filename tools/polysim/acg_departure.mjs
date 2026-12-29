// Offline, one forced departure at the previously logged first disagreement.
// Private output contains a recording. The coordinator strips it from the export.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { rng } from "./edits.mjs";
import { check, config, environment, meter, same, values, winner } from "./acg_penalty.mjs";
import { referenceTrace } from "./repair.mjs";
import { SafeSet, SAFESET_PARAMS, safeSetScore } from "./safeset.mjs";
import { beamSweep, endScore, G1_PARAMS, selectBeam } from "./search_g1.mjs";

/** One representative per finite changed in-gate segment in original order. */
export function eligibleEdits(keys, scores) {
  return keys.flatMap((_, i) =>
    scores[i][4] && Number.isFinite(scores[i][0]) && i > 0 &&
    keys.findIndex((__, j) => same(keys, i, j)) === i ? [i] : []);
}

/** Independent check of which input wins the score used inside beamSweep. */
export function restrictedWinner(keys, scores, scheme, ordinal) {
  const eligible = eligibleEdits(keys, scores);
  assert(eligible.length > 0);
  const ranked = eligible.map(i => ({ index:i, keys:keys[i], parent:0, score:scores[i][0] }));
  const forced = selectBeam(ranked, 1)[0].index;
  assert(scheme === "forced" || scheme === "uniform");
  assert(Number.isInteger(ordinal) && ordinal >= 0 && ordinal < eligible.length);
  const index = scheme === "uniform" ? eligible[ordinal] : forced;
  return { eligible, forced, index };
}

async function rerun({once, measured, timing, prior, scheme, ordinal}) {
  const { track:name, seed, worker, stream, first_split:split } = once;
  assert.equal(once.scheme, "once");
  assert([0,1000].includes(split) && worker >= 0 && worker < 8);
  assert.equal(1000 * seed + worker, stream);
  for (const data of [measured, timing]) {
    assert.deepEqual([data.track, data.seed, data.worker], [name, seed, worker]);
    assert.equal(data.prefix_sha256, once.prefix_sha256);
  }
  const { sim, track, keys, frames } = await environment(name);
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
  let inputs = [], costs = [], active = [], alternatives = [];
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
    const i = costs.length;
    costs.push([...v, single]);
    hash.update(JSON.stringify([car.frames, car.hasFinished, end, v, single]));
    if (car.state) hash.update(new Uint8Array(car.state));
    let value = ordinary;
    if (s === split) {
      assert(!car.hasFinished && car.frames === end);
      assert.deepEqual(v.slice(0,2), measured.scores[i]);
      const unique = i > 0 && !inputs.slice(0,i).some((_, j) => same(inputs,i,j));
      value = Infinity;
      if (v[4] && Number.isFinite(ordinary) && unique) {
        if (scheme === "forced" || alternatives.length === ordinal) value = ordinary;
        alternatives.push(i);
      }
    }
    active.push([value]);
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
        const classes = inputs.map((_, i) => inputs.findIndex((__, j) => same(inputs, i, j)));
        assert.deepEqual(classes, timing.classes);
        const { eligible, forced, index } = restrictedWinner(inputs, costs, scheme, ordinal);
        assert.deepEqual(eligible, alternatives);
        assert.equal(eligible.length, prior.n);
        assert.equal(prior.forced, forced);
        assert.equal(prior.once, choices[1]);
        assert.equal(choices[0], 0);
        assert.equal(index, winner(active, 0));
        assert.equal(classes[index], index);
        selected = { index, forced, eligible, ordinal, gate:costs.map(v => v[4]) };
      } else {
        assert.equal(winner(active, 0), winners[0]);
      }
      s += 1000;
      inputs = [];
      costs = [];
      active = [];
      alternatives = [];
    }
    return value;
  }
  const result = beamSweep(counter, track, ref, () => {draws++; return random();},
    {...opts, propose, score, onTicks:n=>{ticks+=n;}});
  assert.equal(ticks, counter.ticks);
  assert(selected && prefix);
  assert.equal(inputs.length+costs.length+active.length+alternatives.length,0);
  const cost = process.cpuUsage(cpu);
  const row = {
    track:name, seed, worker, stream, scheme, base_ms:frames, first_split:split,
    prefix_sha256:prefix, path_sha256:hash.digest("hex"), decisions, selected,
    ticks, cpu_us:cost.user+cost.system, wall_ms:Math.round(performance.now()-start),
    finish_ms:null, input_sha256:null, verified:null, first_changed:null, n_changed:null,
  };
  if (result) {
    Object.assign(row,check(sim,track,result.keys,result.frames),
      {finish_ms:result.frames, verified:true, first_changed:-1, n_changed:0});
    for (let i=0; i<result.frames; i++) {
      if (keys[i] !== result.keys[i]) {
        if (row.first_changed < 0) row.first_changed=i;
        row.n_changed++;
      }
    }
    assert(row.first_changed>=split && row.first_changed<split+1000);
  }
  return row;
}

if (process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href)
  console.log(JSON.stringify(await rerun(JSON.parse(readFileSync(0,"utf8")))));
