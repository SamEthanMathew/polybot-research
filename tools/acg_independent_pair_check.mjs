// Fresh offline replay of one arm and a strict checkpoint-deadline audit.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { check, environment, sha } from "./acg_independent_pair.mjs";
import { fromRecording, tracePositions } from "./polysim/transcript.mjs";

const name = process.argv[2];
const row = JSON.parse(readFileSync(0, "utf8"));
assert.equal(row.track, name);
assert(row.verified && row.finish_ms !== null);
const {sim, track, keys, frames} = await environment(name);
const reference = tracePositions(sim, track, keys, frames);
assert(reference.finished);
const input = fromRecording(sim, row.recording, row.finish_ms, 0);
assert.equal(sha(input), row.input_sha256);
assert.equal(check(sim, track, input, row.finish_ms).input_sha256, row.input_sha256);
const result = tracePositions(sim, track, input, row.finish_ms);
assert(result.finished && result.crossings.length === reference.crossings.length);
const violations = result.crossings.map((frame, i) => ({checkpoint:i, frame,
  limit:reference.crossings[i]+2000})).filter(x => x.frame > x.limit);
console.log(JSON.stringify({fresh_process_verified:true, reference_crossings:reference.crossings,
  candidate_crossings:result.crossings, strict_violations:violations}));
