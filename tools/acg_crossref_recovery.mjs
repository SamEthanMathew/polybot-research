// Prospective recovery on previously eligible derived-source pairs; private stdin/stdout.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { loadSource } from "./acg_crossref_pair_env.mjs";
import { CAP, sweep } from "./acg_crossref_recovery_core.mjs";
import { check, meter, sha } from "./acg_independent_pair.mjs";
import { skipDecisions, splicePrefix, expired } from "./acg_independent_recovery.mjs";
import { rng } from "./polysim/edits.mjs";
import { proposalFor } from "./polysim/mechanism.mjs";
import { drive, referenceTrace, stateCheckpoint } from "./polysim/repair.mjs";
import { fromRecording } from "./polysim/transcript.mjs";

const {pair, receiver, mode, h} = JSON.parse(readFileSync(0, "utf8"));
const streams = {"desert-3":750_000_000, "winter-1":750_001_000};
assert(Object.hasOwn(streams, pair.track));
assert(["standard", "once"].includes(receiver) && ["own", "exchange"].includes(mode));
assert([3000, 8000].includes(h) && [0, 1000].includes(pair.split));
const {sim, track, keys:source, frames:T} = await loadSource(pair.track);
const decoded = {};
for (const arm of ["standard", "once"]) {
  const row = pair[arm];
  assert(row.finish_ms > pair.split + 1000 + h && row.finish_ms <= T + 300);
  decoded[arm] = fromRecording(sim, row.recording, row.finish_ms, 0);
  assert.equal(sha(decoded[arm]), row.input_sha256);
}
const other = receiver === "standard" ? "once" : "standard";
const donor = mode === "own" ? receiver : other;
const b = pair.split + 1000, stop = b + h, limit = T + 300;
const inputs = splicePrefix(source, decoded[receiver], decoded[donor], b, h);
const cpu = process.cpuUsage(), start = performance.now(), meter0 = meter(sim);
const counter = {
  get ticks() {return meter0.ticks;}, createCar:meter0.createCar, deleteCar:meter0.deleteCar,
  snapshot:meter0.snapshot, restore:meter0.restore,
  step(car, controls) {
    if (meter0.ticks >= CAP) throw new Error("hard simulator-step cap exceeded");
    return meter0.step(car, controls);
  },
};
const ref = referenceTrace(counter, track, source, T), cpLimits = ref.crossings.map(x=>x+2000);
const applied = source.slice(), car = counter.createCar(track);
drive(counter, car, f=>inputs[f], applied, stop, cpLimits);
assert(!car.hasFinished);
const early = expired(car, cpLimits);
assert(early || car.frames === stop);
const prefixTicks = car.frames, handoffCheckpoint = stateCheckpoint(car.state);
const handoffStateSha = sha(new Uint8Array(car.state));
assert(prefixTicks >= b);
const generator = rng(streams[pair.track]), propose = proposalFor("pulse");
let draws = 0;
const random = () => {draws++; return generator();};
skipDecisions(propose, random, source, stop);
const atRelease = draws;
const result = early ? {decisions:[], censored:false} : sweep(counter, car, ref, applied, cpLimits, limit, random, ()=>draws);
const finish = car.hasFinished ? car.frames : null, endFrame = car.frames;
const terminal = early ? "deadline" : finish !== null ? "finish" : result.censored ? "budget" :
  result.decisions.at(-1)?.index === -1 ? "no_candidate" : "limit";
counter.deleteCar(car);
assert.equal(counter.ticks, T + prefixTicks + result.decisions.reduce((sum,x)=>sum+x.steps,0));
const cost = process.cpuUsage(cpu);
const row = {track:pair.track, receiver, mode, donor, h, b, stream:streams[pair.track], base_ms:T,
  terminal, finish_ms:finish, end_frame:endFrame, prefix_ticks:prefixTicks, cap:CAP, ticks:counter.ticks,
  draws_at_release:atRelease, path:result.decisions, playback_end_state_sha256:handoffStateSha,
  playback_end_checkpoint:handoffCheckpoint, prefix_sha256:sha(inputs.subarray(0,b)),
  lock_sha256:sha(inputs.subarray(b,stop)), cpu_us:cost.user+cost.system,
  wall_ms:Math.round(performance.now()-start), verified:null, input_sha256:null};
if (finish !== null) Object.assign(row, check(sim, track, applied, finish), {verified:true});
console.log(JSON.stringify(row));
