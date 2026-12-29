// Offline exploratory state reconstruction. Private controls arrive only on stdin.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { environment, sha } from "./polysim/acg_penalty.mjs";
import { decodeBasic } from "./polysim/polysim.mjs";
import { stateHeading, statePosition, stateSpeed } from "./polysim/repair.mjs";
import { CONTROLS, fromRecording } from "./polysim/transcript.mjs";

const { name, pairs } = JSON.parse(readFileSync(0, "utf8"));
assert(Array.isArray(pairs) && pairs.length > 0);
const { sim, track } = await environment(name);
const rows = [];
let ticks = 0;
const distance = (a, b) => Math.hypot(...a.map((v, i) => v - b[i]));
for (const item of pairs) {
  const { pair, expected } = item;
  const { track: trackName, seed, worker, split } = pair;
  assert.equal(trackName, name);
  const b = split + 1000;
  const finish = b + 3000;
  assert(finish > 10);
  const paths = {};
  for (const arm of ["standard", "once"]) {
    const saved = pair[arm];
    assert(saved.finish_ms > finish);
    paths[arm] = fromRecording(sim, saved.recording, saved.finish_ms, 0);
    assert.equal(sha(paths[arm]), saved.input_sha256);
  }
  for (const donor of ["standard", "once"]) {
    const cars = [sim.createCar(track), sim.createCar(track)];
    const previous = [null, null];
    for (let f = 0; f < finish; f++) {
      for (const [i, prefix] of ["standard", "once"].entries()) {
        const car = cars[i];
        const bits = f < b ? paths[prefix][f] : paths[donor][f];
        assert.notEqual(bits, undefined);
        sim.step(car, CONTROLS[bits]);
        ticks++;
        assert(!car.hasFinished);
        if (f + 1 === finish - 10) previous[i] = Array.from(statePosition(car.state));
      }
    }
    const features = cars.map((car, i) => {
      assert.equal(car.frames, finish);
      assert(previous[i] !== null);
      const state = decodeBasic(car.state);
      const position = Array.from(statePosition(car.state));
      const scalarSpeed = stateSpeed(car.state);
      assert.deepEqual(state.position, position);
      assert.equal(state.speedKmh / 3.6, scalarSpeed);
      assert(state.wheelContacts.length === 4 && state.wheelContacts.every(v => typeof v === "boolean"));
      const velocity10ms = position.map((v, j) => (v - previous[i][j]) / .010);
      return { position, scalarSpeed, velocity10ms, contacts: state.wheelContacts, checkpoint: state.nextCheckpointIndex,
        heading: stateHeading(car.state) };
    });
    const [a, c] = features;
    const d = distance(a.position, c.position);
    const angle = Math.abs(((a.heading - c.heading + 540) % 360) - 180);
    assert(Math.abs(d - expected[donor].separation_m) < 1e-9);
    assert(Math.abs(angle - expected[donor].heading_deg) < 1e-9);
    rows.push({track:name, seed, worker, donor, b, seconds:3, separation_m:d, heading_deg:angle,
      speed_standard_mps:a.scalarSpeed, speed_once_mps:c.scalarSpeed,
      speed_gap_mps:Math.abs(a.scalarSpeed-c.scalarSpeed), velocity_gap_10ms_mps:distance(a.velocity10ms,c.velocity10ms),
      contacts_standard:a.contacts.map(Number).join(""), contacts_once:c.contacts.map(Number).join(""),
      same_contacts:Number(a.contacts.every((v,i)=>v===c.contacts[i])),
      checkpoint_standard:a.checkpoint, checkpoint_once:c.checkpoint,
      same_checkpoint:Number(a.checkpoint===c.checkpoint)});
    for (const car of cars) sim.deleteCar(car);
  }
}
console.log(JSON.stringify({track:name, rows, ticks}));
