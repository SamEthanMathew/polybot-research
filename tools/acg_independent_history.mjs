// Descriptive 3-second prefix comparison with earlier final selected laps only.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { loadMessage, loadSim } from "./polysim/polysim.mjs";
import { gameHashes } from "./polysim/provenance.mjs";
import { fromRecording } from "./polysim/transcript.mjs";

const read = p => JSON.parse(readFileSync(p, "utf8"));
const hash = b => createHash("sha256").update(b).digest("hex");
const digest = p => hash(readFileSync(p));
const path = "results/research/acg-followup/independent/source-generation.json";
const pilot = read(path);
assert(pilot.completed && pilot.rows.length === 2 && pilot.rows.every(r => r.status === "completed"));
const meta = read("results/research/acg-audit/replay.json");
assert.equal(process.version, meta.node);
const transferPath = "results/research/acg-extension/transfer.json";
const transfer = read(transferPath).rows;
const cache = ".cache/polytrack/" + meta.game;
const sim = await loadSim(cache);
sim.init(loadMessage(join(cache, "init.json")));
const files = [path, transferPath, "results/research/acg-audit/replay.json",
  "tools/acg_independent_history.mjs", "docs/research/acg-followup/independent/history-overlap-plan.md"];
const rows = [];
for (const current of pilot.rows) {
  const name = current.track;
  const game = gameHashes(cache, name);
  assert.deepEqual(game.game_files, meta.engine);
  assert.equal(game.track.sha256, meta.tracks[name].sha256);
  const candidatePath = `runs/research/acg-followup/independent/source-generation/${name}.json`;
  files.push(candidatePath);
  const candidate = read(candidatePath);
  assert.equal(candidate.finish_ms, current.finish_ms);
  let candidatePrefix = null;
  if (candidate.finish_ms !== null) {
    const keys = fromRecording(sim, candidate.recording, candidate.finish_ms, 0);
    assert.equal(hash(keys), candidate.input_sha256);
    candidatePrefix = hash(keys.subarray(0, 3000));
    assert.equal(candidatePrefix, current.prefix_sha256);
  }
  const prefixes = [];
  for (let rep = 0; rep < 5; rep++) for (const scheme of ["standard", "relaxed"]) {
    const oldPath = `runs/research/acg-extension/transfer/${name}-${rep}-${scheme}.json`;
    files.push(oldPath);
    const old = read(oldPath).row;
    const matches = transfer.filter(r => r.track === name && r.rep === rep && r.scheme === scheme);
    assert.equal(matches.length, 1);
    for (const field of ["track", "rep", "scheme", "finish_ms", "input_sha256", "verified"])
      assert.deepEqual(old[field], matches[0][field]);
    assert(old.verified && old.finish_ms > 3000);
    const keys = fromRecording(sim, old.recording, old.finish_ms, 0);
    assert.equal(hash(keys), old.input_sha256);
    prefixes.push(hash(keys.subarray(0, 3000)));
  }
  rows.push({track:name, candidate_available:candidatePrefix !== null, prior_jobs:prefixes.length,
    distinct_prior_prefixes:new Set(prefixes).size,
    matching_prior_jobs:candidatePrefix === null ? null : prefixes.filter(x => x === candidatePrefix).length,
    distinct_matching_prefixes:candidatePrefix === null ? null : Number(prefixes.includes(candidatePrefix))});
}
const output = {protocol:"historical-final-prefix-audit", rows,
  hashes:Object.fromEntries(files.map(p => [p, digest(p)])), node:process.version};
writeFileSync("results/research/acg-followup/independent/history-overlap.json",
  JSON.stringify(output, null, 2) + "\n", {flag:"wx"});
console.log(JSON.stringify(rows));
