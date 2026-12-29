// Fresh-process replay and pair eligibility; private recordings are read from stdin.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { loadSource } from "./acg_crossref_pair_env.mjs";
import { check, sha } from "./acg_independent_pair.mjs";
import { drive, stateCheckpoint, stateHeading, statePosition } from "./polysim/repair.mjs";
import { fromRecording, tracePositions } from "./polysim/transcript.mjs";

const [mode, name] = process.argv.slice(2), input = JSON.parse(readFileSync(0, "utf8"));
assert(["verify", "assess"].includes(mode) && ["desert-3", "winter-1"].includes(name));
const {sim, track, keys:source, frames:T} = await loadSource(name);

function decode(row) {
  assert.equal(row.track, name);
  assert(row.verified && row.finish_ms !== null && row.finish_ms <= T + 300);
  const keys = fromRecording(sim, row.recording, row.finish_ms, 0);
  assert.equal(sha(keys), row.input_sha256);
  return keys;
}

if (mode === "verify") {
  const keys = decode(input);
  const reference = tracePositions(sim, track, source, T);
  const replay = tracePositions(sim, track, keys, input.finish_ms);
  assert(reference.finished && replay.finished && reference.crossings.length === replay.crossings.length);
  assert.equal(check(sim, track, keys, input.finish_ms).input_sha256, input.input_sha256);
  const violations = replay.crossings.map((frame, i) => ({checkpoint:i, frame, limit:reference.crossings[i]+2000}))
    .filter(x => x.frame > x.limit);
  console.log(JSON.stringify({fresh_process_verified:true, input_sha256:input.input_sha256,
    reference_crossings:reference.crossings, candidate_crossings:replay.crossings, strict_violations:violations}));
} else {
  assert(Array.isArray(input) && input.length === 2);
  const [standard, once] = input;
  assert.equal(standard.arm, "standard");
  assert.equal(once.arm, "once");
  const reasons = [];
  for (const row of input) if (row.finish_ms === null) reasons.push(`${row.arm}_no_finish`);
  const out = {track:name, base_ms:T, eligible:false, exclusion_reasons:reasons, pair:null};
  if (!reasons.length) {
    const A = decode(standard), B = decode(once);
    const split = standard.first_split;
    assert.equal(split, once.first_split);
    assert.equal(standard.prefix_sha256, once.prefix_sha256);
    if (split === null) reasons.push("no_first_disagreement");
    else {
      assert.equal(split % 1000, 0);
      const shared = row => row.decisions.filter(x => x.s <= split).map(({selected, ...rest}) => rest);
      assert.deepEqual(shared(standard), shared(once));
      const b = split + 1000;
      assert.equal(sha(A.subarray(0, split)), sha(B.subarray(0, split)));
      assert.notEqual(sha(A.subarray(0, b)), sha(B.subarray(0, b)));
      if (![0,1000].includes(split)) reasons.push("split_outside_supported_cut");
      const longEnough = A.length > b+8000 && B.length > b+8000;
      if (!longEnough) reasons.push("insufficient_8s_future");
      const future3Different = A.length > b+3000 && B.length > b+3000 &&
        sha(A.subarray(b,b+3000)) !== sha(B.subarray(b,b+3000));
      const future8Different = longEnough && sha(A.subarray(b,b+8000)) !== sha(B.subarray(b,b+8000));
      if (!future3Different) reasons.push("future_3s_identical_or_short");
      if (!future8Different) reasons.push("future_8s_identical_or_short");
      const states = [];
      for (const keys of [A,B]) {
        const car = sim.createCar(track), applied = source.slice();
        drive(sim, car, f=>keys[f], applied, b);
        assert.equal(car.frames, b);
        assert(!car.hasFinished);
        states.push({pos:statePosition(car.state), heading:stateHeading(car.state), checkpoint:stateCheckpoint(car.state)});
        sim.deleteCar(car);
      }
      const distance = Math.hypot(...states[0].pos.map((v,i)=>v-states[1].pos[i]));
      const heading = Math.abs(((states[0].heading-states[1].heading+540)%360)-180);
      if (!(distance <= 2 && heading <= 30)) reasons.push("outside_position_heading_gate");
      out.pair = {split, b, distance_m:distance, heading_deg:heading,
        standard_checkpoint:states[0].checkpoint, once_checkpoint:states[1].checkpoint,
        standard_prefix_sha256:sha(A.subarray(0,b)), once_prefix_sha256:sha(B.subarray(0,b)),
        future_3s_different:future3Different, future_8s_different:future8Different};
    }
  }
  out.eligible = reasons.length === 0;
  console.log(JSON.stringify(out));
}
