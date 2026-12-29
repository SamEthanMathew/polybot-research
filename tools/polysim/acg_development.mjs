// Audit the four historical Summer 5 controls discussed outside the main panel.
// No optimization. The 300-job comparison and its intervention set stay fixed.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync, writeFileSync} from "node:fs";
import {loadMessage, loadSim} from "./polysim.mjs";
import {gameHashes} from "./provenance.mjs";
import {fromRecording, verifyTranscript} from "./transcript.mjs";

const read = f => JSON.parse(readFileSync(f, "utf8"));
const digest = f => createHash("sha256").update(readFileSync(f)).digest("hex");
const evidence = "results/research/acg-audit/";
const source = "runs/research/summer-5/";
const meta = read(evidence + "replay.json");
const dir = ".cache/polytrack/" + meta.game;
const manifest = read("results/research/summer-5/paper/manifest.json");
const hashes = gameHashes(dir, "summer-5");
assert.equal(process.version, meta.node);
assert.deepEqual(hashes.game_files, meta.engine);
assert.deepEqual(hashes.game_files, manifest.game_files);
assert.equal(hashes.track.sha256, meta.tracks["summer-5"].sha256);
assert.equal(hashes.track.sha256, manifest.tracks["summer-5.json"]);
const sim = await loadSim(dir);
sim.init(loadMessage(dir + "/init.json"));
const track = loadMessage(dir + "/tracks/summer-5.json");
const rows = [];

function replay(seed, folder, stem, arm) {
  const filename = stem + "-seed" + seed + ".json";
  const file = source + folder + "/" + filename;
  const row = read(file);
  const reportHash = digest(file);
  assert.equal(row.arm, arm);
  assert.equal(row.seed, seed);
  assert.equal(row.threads, 16);
  assert.equal(row.budget_ticks, 3_000_000_000);
  assert(row.ticks >= row.budget_ticks);
  assert.equal(row.base_frames, 49_815);
  assert(row.final_verification.ok && row.final_verification.game_verify);
  assert.equal(row.final_verification.replay_frames, row.final_frames);
  let commit;
  if (row.provenance) {
    const p = row.provenance;
    assert.deepEqual(p.game_files, hashes.game_files);
    assert.deepEqual(p.track, hashes.track);
    assert.equal(p.dirty, false);
    assert.equal(p.node, meta.node);
    commit = p.commit;
  } else {
    const item = manifest.studies[source + folder].find(x => x.file === filename);
    assert.equal(item.sha256, reportHash);
    assert.equal(item.seed, seed);
    assert.equal(item.arm, arm);
    commit = item.commit;
  }
  if (stem === "m1-sigma") {
    assert.equal(digest(row.params.alloc), row.params.alloc_sha256);
    assert(row.params.alloc_profile_ticks > 0);
  }
  if (stem === "m1-pi") assert(row.params.pool === 512 && row.params.top === 64);
  if (stem === "e2-small") {
    assert.equal(row.params.shift_ms, 5);
    assert.deepEqual(row.params.flip_ms, [5, 20]);
    assert.equal(row.params.extra_edits_poisson_mean, 0.3);
  }
  const input = fromRecording(sim, row.final_recording, row.final_frames, 0);
  const result = verifyTranscript(sim, track, input, row.final_frames);
  assert(result.ok, file);
  rows.push({method: stem, seed, run: file.slice("runs/research/".length), sha256: reportHash,
    commit, provenance: row.provenance ? "inline" : "manifest", base_ms: row.base_frames,
    budget_ticks: row.budget_ticks, ticks: row.ticks, profile_ticks: row.params.alloc_profile_ticks ?? 0,
    wall_s: row.wall_s, final_ms: row.final_frames, replay_ms: result.replay_frames, game_verify: result.game_verify});
}

for (const seed of [2, 3, 4, 5, 6, 8, 9, 10, 11, 12]) {
  replay(seed, "m1sigma", "m1-sigma", "m1-c128-sigma");
  replay(seed, seed < 7 ? "component-b/seeds2-6" : "component-b/study", "m1-b", "m1-c128-b");
  if (seed < 7) replay(seed, "e2", "e2-small", "bf-uniform-small");
  else replay(seed, "phase4/p4b", "m1-pi", "m1-c128-pi-ranker_v1");
  console.log(rows.length + " of 30 secondary controls verified.");
}
writeFileSync(process.argv[2] ?? evidence + "development.json",
  JSON.stringify({game: meta.game, node: meta.node, track: hashes.track.sha256, rows}, null, 1) + "\n");
