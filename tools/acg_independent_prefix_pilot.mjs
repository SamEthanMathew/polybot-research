// Local feasibility pilot. Outputs no recordings or control bytes.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync, readdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { loadMessage, loadSim } from "./polysim/polysim.mjs";
import { gameHashes } from "./polysim/provenance.mjs";
import { fromRecording } from "./polysim/transcript.mjs";

const tracks = ["desert-2", "desert-3", "desert-4", "desert-5", "summer-1", "summer-2",
  "summer-3", "summer-6", "winter-1", "winter-2", "winter-4"];
const read = p => JSON.parse(readFileSync(p, "utf8"));
const hash = b => createHash("sha256").update(b).digest("hex");
const digest = p => hash(readFileSync(p));
const plan = "docs/research/acg-followup/independent/pilot-plan.md";
const output = "results/research/acg-followup/independent/prefix-pilot.json";
const meta = read("results/research/acg-audit/replay.json");
const manifest = read("results/research/acg-exchange/provenance/transfer-manifest.json");
const cache = ".cache/polytrack/" + meta.game;
assert.equal(meta.game, "0.6.3");
assert.equal(process.version, meta.node);
const sim = await loadSim(cache);
sim.init(loadMessage(join(cache, "init.json")));
const started = performance.now(), cpu = process.cpuUsage();
const rows = [];
for (const name of tracks) {
  const game = gameHashes(cache, name);
  assert.deepEqual(game.game_files, meta.engine);
  assert.equal(game.track.sha256, meta.tracks[name].sha256);
  const path = `runs/tas/${name}.json`;
  assert.equal(digest(path), manifest.conditions.sha256[path]);
  const tas = read(path);
  assert.equal(tas.source_commit, meta.tas_commit);
  assert.deepEqual(tas.entries.map(e => e.frames), meta.tracks[name].tas.map(e => e.frames));
  assert(tas.entries.length >= 2);
  const laps = [tas.entries[0], tas.entries.at(-1)];
  const reasons = [];
  if (laps.some(e => e.frames <= 9000)) reasons.push("source_not_long_enough");
  const controls = laps.map(e => fromRecording(sim, e.recording, e.frames, 0));
  const differs = (a, b) => Buffer.compare(controls[0].subarray(a, b), controls[1].subarray(a, b)) !== 0;
  const distinctPrefix = differs(0, 1000);
  const distinct3 = differs(1000, 4000);
  const distinct8 = differs(1000, 9000);
  if (!distinctPrefix) reasons.push("identical_prefix");
  if (!distinct3) reasons.push("identical_3s_window");
  if (!distinct8) reasons.push("identical_8s_window");
  rows.push({ track: name, source_frames: laps.map(e => e.frames), source_count: tas.entries.length,
    distinct_prefix: distinctPrefix, distinct_3s_window: distinct3, distinct_8s_window: distinct8,
    eligible: reasons.length === 0, reasons });
}
const cost = process.cpuUsage(cpu);
const dependencies = readdirSync("tools/polysim").filter(x => x.endsWith(".mjs"))
  .sort().map(x => `tools/polysim/${x}`);
const files = [plan, "tools/acg_independent_prefix_pilot.mjs", "results/research/acg-audit/replay.json",
  "results/research/acg-exchange/provenance/transfer-manifest.json", ...dependencies,
  ...tracks.map(t => `runs/tas/${t}.json`)];
const report = { protocol: "source-prefix-feasibility-only", node: process.version,
  source_commit: meta.tas_commit, cut_ms: 1000, durations_ms: [3000, 8000],
  selected: tracks.length, eligible: rows.filter(r => r.eligible).length,
  unique_track_prefixes: rows.reduce((n, r) => n + 1 + Number(r.distinct_prefix), 0),
  rows, hashes: Object.fromEntries(files.map(p => [p, digest(p)])),
  elapsed_ms: Math.round(performance.now() - started), cpu_us: cost.user + cost.system };
writeFileSync(output, JSON.stringify(report, null, 2) + "\n", { flag: "wx" });
console.log(JSON.stringify({selected: report.selected, eligible: report.eligible,
  unique_track_prefixes: report.unique_track_prefixes, rows: report.rows,
  elapsed_ms: report.elapsed_ms, cpu_us: report.cpu_us}));
