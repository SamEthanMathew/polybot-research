// Post-acquisition independent handoff replay. Stdin contains private recordings;
// stdout contains reduced hashes only. Uses the same game engine, not independent physics.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { environment, meter, sha } from "./acg_independent_pair.mjs";
import { splicePrefix, expired } from "./acg_independent_recovery.mjs";
import { drive, referenceTrace, stateCheckpoint } from "./polysim/repair.mjs";
import { fromRecording } from "./polysim/transcript.mjs";

const {pair, receiver, mode} = JSON.parse(readFileSync(0, "utf8"));
assert.equal(pair.track, "winter-1");
assert(["standard", "once"].includes(receiver) && ["own", "exchange"].includes(mode));
const {sim, track, keys, frames:T} = await environment(pair.track);
const decoded = {};
for (const name of ["standard", "once"]) {
  const source = pair[name];
  decoded[name] = fromRecording(sim, source.recording, source.finish_ms, 60_000 - source.finish_ms);
  assert.equal(sha(decoded[name].subarray(0, source.finish_ms)), source.input_sha256);
}
const counter = meter(sim);
const sourceRef = referenceTrace(counter, track, keys, T);
referenceTrace(counter, track, decoded.once, pair.once.finish_ms);
const limits = sourceRef.crossings.map(t => t + 2_000);
const other = receiver === "standard" ? "once" : "standard";
const donor = mode === "own" ? receiver : other;
const inputs = splicePrefix(keys, decoded[receiver], decoded[donor], 2000, 3000);
const car = counter.createCar(track), applied = keys.slice();
drive(counter, car, f => inputs[f], applied, 5000, limits);
assert(!car.hasFinished && (car.frames === 5000 || expired(car, limits)));
const snap = counter.snapshot(car);
const result = {frame:car.frames, checkpoint:stateCheckpoint(car.state),
  state_sha256:sha(new Uint8Array(car.state)), memory_sha256:sha(snap.memory),
  prefix_sha256:sha(inputs.subarray(0, 2000)), lock_sha256:sha(inputs.subarray(2000, 5000))};
counter.deleteCar(car);
console.log(JSON.stringify(result));
