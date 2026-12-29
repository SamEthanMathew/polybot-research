// Run one Standard/Once arm. Private inputs and outputs never leave the local job.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {observer} from "./acg_crossref_pair_observer.mjs";
import {check, config, environment, meter, sha, transfer} from "./polysim/acg_penalty.mjs";
import {rng} from "./polysim/edits.mjs";
import {referenceTrace} from "./polysim/repair.mjs";
import {beamSweep} from "./polysim/search_g1.mjs";

const {track:name, replicate, stream, arm, cap} = JSON.parse(readFileSync(0, "utf8"));
assert(transfer.includes(name) && !["desert-3", "winter-1"].includes(name));
assert(Number.isInteger(replicate) && replicate >= 0 && replicate < 8);
assert(["standard", "once"].includes(arm));
assert((stream >>> 0) === stream && stream >= 820000000 && stream < 830000000);
assert.equal(cap, 20_000_000);
const {sim, track, keys, frames:T} = await environment(name);
assert(T <= 36965 && keys instanceof Uint8Array && !Buffer.isBuffer(keys));
const cpu = process.cpuUsage(), start = performance.now(), base = meter(sim);
const counter = {
  get ticks() {return base.ticks;},
  createCar:base.createCar, deleteCar:base.deleteCar, snapshot:base.snapshot, restore:base.restore,
  step(car, controls) {
    if (base.ticks >= cap) throw Error("generation step cap exceeded");
    return base.step(car, controls);
  },
};
const ref = referenceTrace(counter, track, keys.slice(), T);
assert.equal(counter.ticks, T);
const options = config(ref);
assert.equal(options.limit, T + 300);
assert(T + Math.ceil(options.limit / 1000) * 517000 < cap);
const next = rng(stream);
let draws = 0, charged = T;
const random = () => {draws++; return next();};
const obs = observer(ref, arm, () => draws);
const output = beamSweep(counter, track, ref, random, {...options, propose:obs.propose, score:obs.score,
  onTicks:n => {charged += n;}});
assert.equal(charged, counter.ticks);
const history = obs.finish(), duration = process.cpuUsage(cpu);
assert(draws < 100000 && draws === history.decisions.at(-1).draws);
const terminal = output ? "finish" : history.decisions.at(-1).selected < 0 ? "no_candidate" : "limit";
const row = {track:name, replicate, arm, stream, base_ms:T, cap, terminal, finish_ms:null, verified:null,
  input_sha256:null, source_sha256:sha(keys.subarray(0,T)), ticks:counter.ticks, draws,
  cpu_us:duration.user+duration.system, wall_ms:Math.round(performance.now()-start), ...history};
if (output) {
  assert(output.frames <= options.limit);
  const verified = check(sim, track, output.keys, output.frames);
  Object.assign(row, verified, {finish_ms:output.frames, verified:true});
}
console.log(JSON.stringify(row));
