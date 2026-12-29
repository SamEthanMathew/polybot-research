// Offline engineering pilot; stdout includes private recordings in generate mode.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { check, config, meter, sha } from "./polysim/acg_penalty.mjs";
import { rng } from "./polysim/edits.mjs";
import { loadMessage, loadSim } from "./polysim/polysim.mjs";
import { gameHashes } from "./polysim/provenance.mjs";
import { referenceTrace } from "./polysim/repair.mjs";
import { beamSweep } from "./polysim/search_g1.mjs";
import { fromRecording } from "./polysim/transcript.mjs";

const read = p => JSON.parse(readFileSync(p, "utf8"));
const jobs = { "desert-3": 410000000, "winter-1": 410001000 };
const [mode, name] = process.argv.slice(2);
assert(["generate", "verify"].includes(mode) && Object.hasOwn(jobs, name));
const meta = read("results/research/acg-audit/replay.json");
const cache = ".cache/polytrack/" + meta.game;
assert.equal(meta.game, "0.6.3");
assert.equal(process.version, meta.node);
const hashes = gameHashes(cache, name);
assert.deepEqual(hashes.game_files, meta.engine);
assert.equal(hashes.track.sha256, meta.tracks[name].sha256);
const tas = read(`runs/tas/${name}.json`);
assert.equal(tas.source_commit, meta.tas_commit);
assert.deepEqual(tas.entries.map(e => e.frames), meta.tracks[name].tas.map(e => e.frames));
const sim = await loadSim(cache);
sim.init(loadMessage(join(cache, "init.json")));
const track = loadMessage(join(cache, "tracks", `${name}.json`));
if (mode === "verify") {
  const row = read(0);
  assert(row.finish_ms > 3000 && row.finish_ms <= tas.entries[0].frames + 300);
  const keys = fromRecording(sim, row.recording, row.finish_ms, 0);
  const validated = check(sim, track, keys, row.finish_ms);
  assert.equal(validated.input_sha256, row.input_sha256);
  assert.equal(sha(keys.subarray(0, 3000)), row.prefix_sha256);
  console.log(JSON.stringify({ verified: true, input_sha256: validated.input_sha256 }));
} else {
  const started = performance.now(), cpu = process.cpuUsage();
  const entries = tas.entries.map(e => ({ frames: e.frames,
    keys: fromRecording(sim, e.recording, e.frames, 60000 - e.frames) }));
  const source = entries[0];
  const original = check(sim, track, source.keys, source.frames);
  const counted = meter(sim);
  const ref = referenceTrace(counted, track, source.keys.slice(), source.frames);
  let ticks = source.frames, draws = 0;
  const generator = rng(jobs[name]);
  const result = beamSweep(counted, track, ref, () => { draws++; return generator(); },
    { ...config(ref), onTicks: n => { ticks += n; } });
  assert.equal(ticks, counted.ticks);
  const cost = process.cpuUsage(cpu);
  const row = { track: name, stream: jobs[name], base_ms: source.frames,
    source_sha256: original.input_sha256, ticks, draws, cpu_us: cost.user + cost.system,
    wall_ms: Math.round(performance.now() - started), finish_ms: null, verified: false,
    input_sha256: null, prefix_sha256: null, equal_source_prefixes: null, first_changed: null };
  if (result !== null) {
    assert(result.frames > 3000 && result.frames <= source.frames + 300);
    const output = check(sim, track, result.keys, result.frames);
    const same = entries.map(e => Buffer.compare(result.keys.subarray(0, 3000), e.keys.subarray(0, 3000)) === 0);
    const changed = result.keys.findIndex((v, i) => i < result.frames && v !== source.keys[i]);
    Object.assign(row, output, { finish_ms: result.frames, verified: true,
      prefix_sha256: sha(result.keys.subarray(0, 3000)), equal_source_prefixes: same, first_changed: changed });
  }
  console.log(JSON.stringify(row));
}
