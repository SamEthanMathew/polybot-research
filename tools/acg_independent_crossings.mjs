// Audit all actual checkpoint crossings against the nominal +2000 ms caps.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { loadMessage, loadSim } from "./polysim/polysim.mjs";
import { gameHashes } from "./polysim/provenance.mjs";
import { fromRecording, tracePositions } from "./polysim/transcript.mjs";

const read = p => JSON.parse(readFileSync(p, "utf8"));
const hash = x => createHash("sha256").update(x).digest("hex");
const digest = p => hash(readFileSync(p));
const name = process.argv[2];
assert(["desert-3", "winter-1"].includes(name));
const privatePath = `runs/research/acg-followup/independent/source-generation/${name}.json`;
const input = read(privatePath);
assert.equal(input.track, name);
const tasPath = `runs/tas/${name}.json`;
const tas = read(tasPath);
const metaPath = "results/research/acg-audit/replay.json";
const meta = read(metaPath);
assert.equal(process.version, meta.node);
const cache = ".cache/polytrack/" + meta.game;
const g = gameHashes(cache, name);
assert.deepEqual(g.game_files, meta.engine);
assert.equal(g.track.sha256, meta.tracks[name].sha256);
const sim = await loadSim(cache);
sim.init(loadMessage(join(cache, "init.json")));
const track = loadMessage(join(cache, "tracks", `${name}.json`));
const base = tas.entries[0];
const reference = fromRecording(sim, base.recording, base.frames, 0);
assert.equal(hash(reference), input.source_sha256);
const referenceTrace = tracePositions(sim, track, reference, base.frames);
assert(referenceTrace.finished);
let generated = null, violations = null;
if (input.finish_ms !== null) {
  const keys = fromRecording(sim, input.recording, input.finish_ms, 0);
  assert.equal(hash(keys), input.input_sha256);
  generated = tracePositions(sim, track, keys, input.finish_ms);
  assert(generated.finished);
  assert.equal(generated.crossings.length, referenceTrace.crossings.length);
  violations = generated.crossings.map((frame, i) => ({checkpoint:i, frame,
    limit:referenceTrace.crossings[i] + 2000})).filter(x => x.frame > x.limit);
}
const files = [privatePath, tasPath, metaPath, "tools/acg_independent_crossings.mjs",
  "docs/research/acg-followup/independent/crossing-audit-plan.md"];
const output = {track:name, reference_crossings:referenceTrace.crossings,
  candidate_crossings:generated?.crossings ?? null, strict_violations:violations,
  node:process.version, track_sha256:g.track.sha256,
  hashes:Object.fromEntries(files.map(p => [p, digest(p)]))};
writeFileSync(`results/research/acg-followup/independent/crossing-audit-${name}.json`,
  JSON.stringify(output, null, 2) + "\n", {flag:"wx"});
console.log(JSON.stringify({track:name, strict_violations:violations}));
