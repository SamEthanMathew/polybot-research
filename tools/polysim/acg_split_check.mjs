// Reconstruct only the already observed prefix through the first different commitment.
// Read the original decision log from stdin. Do not emit controls or absolute positions.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { config, development, environment, meter, values } from "./acg_penalty.mjs";
import { rng } from "./edits.mjs";
import { alignIndex, referenceTrace, stateHeading, statePosition, stateSpeed } from "./repair.mjs";
import { SafeSet, SAFESET_PARAMS, safeSetScore } from "./safeset.mjs";
import { beamSweep, endScore, G1_PARAMS, selectBeam } from "./search_g1.mjs";
import { CONTROLS } from "./transcript.mjs";

const record = JSON.parse(readFileSync(0, "utf8"));
const { track: name, seed, worker, first_split: split, stream, decisions } = record;
assert(development.includes(name) && record.scheme === "relaxed");
assert.equal(1000*seed+worker, stream);
assert(split === 0 || split === 1000);
const start = performance.now(), cpu = process.cpuUsage();
const env = await environment(name);
const { sim, track, keys, frames } = env;
const counter = meter(sim);
const ref = referenceTrace(counter, track, keys.slice(), frames);
const safe = new SafeSet(SAFESET_PARAMS);
safe.addLap(ref, "initial");
const options = config(ref);
const pulse = options.propose;
const odds = rng(stream);
const hash = createHash("sha256");
let draws = 0, segment = 0, charges = ref.frames;
let inputs = [], costs = [], components = [];
let selected, columns, report;

function propose(random, scratch, a, b) {
  assert.equal(a, segment);
  if (!inputs.length) inputs.push(scratch.slice(a,b));
  pulse(random, scratch, a, b);
  inputs.push(scratch.slice(a,b));
}

function measure(car, end, p) {
  if (car.hasFinished || car.frames < end || !car.state) return null;
  const { j, dist } = alignIndex(ref, statePosition(car.state, p), car.frames-1, 4000);
  return {
    elapsed_ms: car.frames, matched_ms: j+1, distance_m: dist,
    speed_deficit_mps: ref.speed[j]-stateSpeed(car.state),
    heading_deg: Math.abs(((stateHeading(car.state)-ref.heading[j]+540)%360)-180),
  };
}

function score(car, end, p) {
  const v = values(car, ref, end, p);
  const j = endScore(car, ref, end, G1_PARAMS, p);
  assert.equal(v[0], j);
  const single = safeSetScore(car, ref, end, G1_PARAMS, p, safe, () => j);
  costs.push([...v, single]);
  components.push(measure(car, end, p));
  hash.update(JSON.stringify([car.frames, car.hasFinished, end, v, single]));
  if (car.state) hash.update(new Uint8Array(car.state));
  if (costs.length === 129) {
    assert.equal(inputs.length,129);
    for (const k of inputs) hash.update(k);
    const winners = [0,1,5,2,3].map(i => {
      const pool = inputs.map((k,q) => ({parent:0, keys:k, index:q, score:costs[q][i]}));
      return selectBeam(pool, 1)[0]?.index ?? -1;
    });
    assert(winners.every(k => k >= 0));
    const choices = winners.map(i => inputs.findIndex(k => Buffer.compare(k, inputs[i]) === 0));
    const d = {s: segment, draws, gated: costs.filter(r => r[4]).length, winners, choices};
    assert.deepEqual(d, decisions[segment/1000]);
    hash.update(JSON.stringify(d));
    if (segment === split) {
      const [a,b] = winners;
      assert(choices[0] !== choices[1]);
      selected = [inputs[a],inputs[b]];
      columns = costs.map(r => [r[0],r[1]]);
      report = [0,a,b].map(index => {
        assert(components[index]);
        return {index, ...components[index]};
      });
    } else {
      assert(segment < split && choices[0] === 0 && choices[1] === 0);
      assert.equal(Buffer.compare(inputs[0], keys.subarray(segment, segment+1000)), 0);
    }
    inputs = [];
    costs = [];
    components = [];
    segment += 1000;
  }
  return v[1];
}
const result = beamSweep(counter, track, ref, () => { draws++; return odds(); }, {
  ...options, propose, score, shouldStop: () => segment > split, onTicks: n => { charges += n; },
});
assert.equal(result, null);
assert.equal(counter.ticks, charges);
assert.equal(segment, split+1000);
assert.equal(hash.digest("hex"),record.prefix_sha256);

function stateAtCommit(k) {
  const car = counter.createCar(track);
  for (let j=0; j<segment; j++) {
    const ctl = j < split ? keys[j] : k[j-split];
    counter.step(car,CONTROLS[ctl]);
    assert(!car.hasFinished);
  }
  const state = car.state.slice(0);
  counter.deleteCar(car);
  return state;
}
const [a,b] = selected.map(stateAtCommit);
const posA = statePosition(a), posB = statePosition(b);
const commit = {
  position_gap_m: Math.hypot(...posA.map((x,i) => x-posB[i])),
  speed_gap_mps: Math.abs(stateSpeed(a)-stateSpeed(b)),
  heading_gap_deg: Math.abs(((stateHeading(a)-stateHeading(b)+540)%360)-180),
  changed_ticks: selected[0].reduce((sum,x,i) => sum+Number(x !== selected[1][i]),0),
};
assert(commit.changed_ticks > 0);
assert.equal(counter.ticks,charges+2*segment);
const timing = process.cpuUsage(cpu);
console.log(JSON.stringify({
  track: name, seed, worker, first_ms: split, prefix_sha256: record.prefix_sha256, commit,
  scores: columns, endpoints: report, ticks: counter.ticks,
  wall_ms: Math.round(performance.now()-start), cpu_us: timing.system+timing.user,
}));
