// Load a verified forced-prefix source. All files and game assets remain local.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { sha } from "./acg_independent_pair.mjs";
import { loadMessage, loadSim } from "./polysim/polysim.mjs";
import { gameHashes } from "./polysim/provenance.mjs";
import { fromRecording } from "./polysim/transcript.mjs";

const read = p => JSON.parse(readFileSync(p, "utf8"));

export async function loadSource(name) {
  assert(["desert-3", "winter-1"].includes(name));
  const meta = read("results/research/acg-audit/replay.json"), cache = `.cache/polytrack/${meta.game}`;
  assert.equal(meta.game, "0.6.3");
  assert.equal(meta.node, process.version);
  const hashes = gameHashes(cache, name);
  assert.deepEqual(hashes.game_files, meta.engine);
  assert.equal(hashes.track.sha256, meta.tracks[name].sha256);
  const ledger = read("results/research/acg-followup/crossref/source.json");
  const audited = read("results/research/acg-followup/crossref/source-audit.json");
  assert(ledger.completed && audited.attempts === 2);
  const prior = ledger.jobs.find(x => x.track === name), checked = audited.jobs.find(x => x.track === name);
  assert(prior && checked && prior.status === "completed" && prior.qualifying_distinct_prefix);
  assert(prior.verified && prior.fresh_process_verified && checked.independent_replay.fresh_process_verified);
  const raw = read(`runs/research/acg-followup/crossref/source/${name}.json`);
  assert.equal(raw.finish_ms, prior.finish_ms);
  assert.equal(raw.input_sha256, prior.input_sha256);
  assert.equal(raw.prefix_sha256, prior.prefix_sha256);
  const sim = await loadSim(cache);
  sim.init(loadMessage(join(cache, "init.json")));
  const track = loadMessage(join(cache, "tracks", `${name}.json`));
  const keys = fromRecording(sim, raw.recording, raw.finish_ms, 60_000 - raw.finish_ms);
  assert.equal(sha(keys.subarray(0, raw.finish_ms)), raw.input_sha256);
  assert.equal(sha(keys.subarray(0, 3000)), raw.prefix_sha256);
  return {name, sim, track, keys, frames:raw.finish_ms};
}
