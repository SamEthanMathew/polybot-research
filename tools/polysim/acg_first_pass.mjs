// Reconstruct exactly two archived initial sweeps. No spawning search workers,
// submitting anything, writing inputs, tuning or updating an incumbent.
// Usage: node tools/polysim/acg_first_pass.mjs winter-5 7 0
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { rng } from "./edits.mjs";
import { proposalFor } from "./mechanism.mjs";
import { loadMessage, loadSim } from "./polysim.mjs";
import { gameHashes } from "./provenance.mjs";
import { referenceTrace } from "./repair.mjs";
import { SafeSet, SAFESET_PARAMS, safeSetScore } from "./safeset.mjs";
import { beamSweep, endScore, G1_PARAMS } from "./search_g1.mjs";
import { fromRecording, verifyTranscript } from "./transcript.mjs";

const read = f => JSON.parse(readFileSync(f, "utf8"));
const [name, runString, workerString] = process.argv.slice(2);
const seed = Number(runString), worker = Number(workerString);
const meta = read("results/research/acg-audit/replay.json");
assert(["winter-3", "winter-5", "summer-5", "summer-7", "desert-1"].includes(name));
assert(Number.isInteger(worker) && worker >= 0 && worker < 16);
assert(Number.isInteger(seed) && seed >= 7 && seed <= 11);
const cache = ".cache/polytrack/" + meta.game;
const hashes = gameHashes(cache, name);
assert.deepEqual(meta.engine, hashes.game_files);
assert.equal(meta.tracks[name].sha256, hashes.track.sha256);
assert.equal(meta.node, process.version);

const tas = read("runs/tas/" + name + ".json");
assert.equal(tas.source_commit, meta.tas_commit);
const lap = tas.entries.at(-1);
assert.equal(lap.frames, meta.tracks[name].tas.at(-1).frames);
const sim = await loadSim(cache);
sim.init(loadMessage(join(cache, "init.json")));
const track = loadMessage(join(cache, "tracks", name + ".json"));
const keys = fromRecording(sim, lap.recording, lap.frames, 60000 - lap.frames);
const rows = [];
const schemes = (worker + seed) % 2 === 0 ? ["single", "standard"] : ["standard", "single"];
for (const scheme of schemes) {
  const workerSeed = 1000 * seed + worker;
  const random = rng(workerSeed);
  const start = performance.now();
  const cpu = process.cpuUsage();
  const ref = referenceTrace(sim, track, keys.slice(), lap.frames);
  let ticks = ref.frames;
  const safe = scheme === "single" ? new SafeSet(SAFESET_PARAMS) : null;
  if (safe) safe.addLap(ref, "initial");
  const score = safe ? (car, end, p) => safeSetScore(car, ref, end, G1_PARAMS, p, safe,
    c => endScore(c, ref, end, G1_PARAMS, p)) : undefined;
  const result = beamSweep(sim, track, ref, random, {
    beam: 1, candidates: 128, segment: G1_PARAMS.segment, horizon: G1_PARAMS.horizon,
    opts: G1_PARAMS, propose: proposalFor("pulse"), limit: ref.frames + 300,
    cpLimits: ref.crossings.map(t => t + 2000), onTicks: n => { ticks += n; }, score,
  });
  const cost = process.cpuUsage(cpu);
  const wall_ms = Math.round(performance.now() - start);
  const row = {track: name, seed, worker, scheme, order: rows.length + 1, base_ms: ref.frames,
    finish_ms: null, first_changed: null, n_changed: null, ticks, cpu_us: cost.user + cost.system, wall_ms,
    verified: null};
  if (result) {
    row.finish_ms = result.frames;
    const r = verifyTranscript(sim, track, result.keys, result.frames);
    assert.equal(r.ok, true, JSON.stringify(row));
    row.verified = true;
    row.first_changed = -1;
    row.n_changed = 0;
    for (let i = 0; i < result.frames; i++) {
      if (keys[i] === result.keys[i]) continue;
      if (row.first_changed < 0) row.first_changed = i;
      row.n_changed++;
    }
  }
  rows.push(row);
}
console.log(JSON.stringify(rows));
