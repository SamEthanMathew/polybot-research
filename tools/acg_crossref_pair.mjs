// Adaptive paired-continuation feasibility. Stdout includes private recordings.
import assert from "node:assert/strict";
import { loadSource } from "./acg_crossref_pair_env.mjs";
import { observer } from "./acg_crossref_pair_observer.mjs";
import { CAP, canStart } from "./acg_crossref_pair_core.mjs";
import { check, config, meter } from "./acg_independent_pair.mjs";
import { rng } from "./polysim/edits.mjs";
import { referenceTrace } from "./polysim/repair.mjs";
import { beamSweep } from "./polysim/search_g1.mjs";

const streams = {"desert-3":740_000_000, "winter-1":740_001_000};
const [name, arm] = process.argv.slice(2);
assert(Object.hasOwn(streams, name) && ["standard", "once"].includes(arm));

const env = await loadSource(name), {sim, track, keys, frames:T} = env;
const start = performance.now(), cpu = process.cpuUsage(), meter0 = meter(sim);
const counter = {
  get ticks() { return meter0.ticks; },
  createCar: meter0.createCar, deleteCar: meter0.deleteCar,
  snapshot: meter0.snapshot, restore: meter0.restore,
  step(car, controls) {
    if (meter0.ticks >= CAP) throw new Error("hard simulator-step cap exceeded");
    return meter0.step(car, controls);
  },
};
const ref = referenceTrace(counter, track, keys.slice(), T);
let ticks = T, draws = 0, censored = false;
const random0 = rng(streams[name]), random = () => {draws++; return random0();};
const obs = observer(ref, arm, () => draws);
const result = beamSweep(counter, track, ref, random, {...config(ref), propose:obs.propose, score:obs.score,
  shouldStop:() => {
    if (!canStart(counter.ticks)) {censored = true; return true;}
    return false;
  },
  onTicks:n => {ticks += n;},
});
assert.equal(ticks, counter.ticks);
const observed = obs.finish(), cost = process.cpuUsage(cpu);
const terminal = result ? "finish" : censored ? "budget" :
  observed.decisions.at(-1)?.selected === -1 ? "no_candidate" : "limit";
const row = {track:name, stream:streams[name], arm, base_ms:T, terminal, finish_ms:null,
  ticks, budget:CAP, cpu_us:cost.user+cost.system, wall_ms:Math.round(performance.now()-start),
  verified:null, input_sha256:null, first_changed:null, n_changed:null, ...observed};
if (result) {
  assert(result.frames <= T + 300);
  const output = check(sim, track, result.keys, result.frames);
  let firstChanged = -1, nChanged = 0;
  for (let i = 0; i < result.frames; i++) {
    if (keys[i] !== result.keys[i]) { if (firstChanged < 0) firstChanged = i; nChanged++; }
  }
  Object.assign(row, output, {verified:true, finish_ms:result.frames, first_changed:firstChanged, n_changed:nChanged});
}
console.log(JSON.stringify(row));
