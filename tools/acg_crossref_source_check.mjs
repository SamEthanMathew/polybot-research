// Post-acquisition source audit, same game engine. Private recordings are read from stdin.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { check, sha } from "./polysim/acg_penalty.mjs";
import { loadMessage, loadSim } from "./polysim/polysim.mjs";
import { gameHashes } from "./polysim/provenance.mjs";
import { fromRecording } from "./polysim/transcript.mjs";

const row = JSON.parse(readFileSync(0, "utf8")), name = row.track;
assert(["desert-3", "winter-1"].includes(name));
const read = p => JSON.parse(readFileSync(p, "utf8"));
const meta = read("results/research/acg-audit/replay.json"), cache = `.cache/polytrack/${meta.game}`;
assert.equal(process.version, meta.node);
const hashes = gameHashes(cache, name);
assert.deepEqual(hashes.game_files, meta.engine);
assert.equal(hashes.track.sha256, meta.tracks[name].sha256);
const tas = read(`runs/tas/${name}.json`);
assert.equal(tas.source_commit, meta.tas_commit);
const sim = await loadSim(cache);
sim.init(loadMessage(join(cache, "init.json")));
const track = loadMessage(join(cache, "tracks", `${name}.json`));
const entries = tas.entries.map(e => ({frames:e.frames,
  keys:fromRecording(sim, e.recording, e.frames, 60_000 - e.frames)}));
const source = entries[0], forced = source.keys.slice();
for (let f = 500; f < 520; f++) forced[f] ^= 1;
assert.equal(sha(forced.subarray(0, 1000)), row.forced_prefix_sha256);
assert.equal(sha(source.keys.subarray(0, source.frames)), row.source_sha256);
let output = {forced_prefix_reproduced:true, fresh_process_verified:false,
  forced_first_1000_verified:null, prefix_sha256:null, equal_source_prefixes:null};
if (row.finish_ms !== null) {
  const keys = fromRecording(sim, row.recording, row.finish_ms, 0);
  assert(row.finish_ms > 3000 && row.finish_ms <= source.frames + 2000);
  assert.equal(sha(keys.subarray(0, 1000)), row.forced_prefix_sha256);
  for (let f = 0; f < 1000; f++) assert.equal(keys[f] ^ source.keys[f], f >= 500 && f < 520 ? 1 : 0);
  assert.equal(check(sim, track, keys, row.finish_ms).input_sha256, row.input_sha256);
  const same = entries.map(e => sha(keys.subarray(0, 3000)) === sha(e.keys.subarray(0, 3000)));
  assert.equal(sha(keys.subarray(0, 3000)), row.prefix_sha256);
  assert.deepEqual(same, row.equal_source_prefixes);
  output = {...output, fresh_process_verified:true, forced_first_1000_verified:true,
    input_sha256:row.input_sha256, prefix_sha256:row.prefix_sha256, equal_source_prefixes:same};
}
console.log(JSON.stringify(output));
