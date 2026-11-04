// Phase 2 splicing arm: replace one checkpoint section of a base lap with another
// run's inputs for that section (aligned at the section start), then continue with
// the base lap's remaining inputs shifted by the time difference. Exhaustive over
// runs × sections. Tests whether "sum of best splits" is reachable by recombination.
//
// Usage: node tools/polysim/splice.mjs --export runs/leaderboard/summer-5-top50.json \
//          --track summer-5 --out runs/research/summer-5/phase2/splice.json

import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { parseArgs } from "node:util";
import { loadMessage, loadSim } from "./polysim.mjs";
import { fromRecording, runToFinish, verifyTranscript } from "./transcript.mjs";

const { values } = parseArgs({ options: {
  export: { type: "string" }, track: { type: "string", default: "summer-5" }, base: { type: "string", default: "1" },
  version: { type: "string", default: "0.6.3" }, cache: { type: "string", default: ".cache/polytrack" },
  out: { type: "string", default: "runs/research/summer-5/phase2/splice.json" },
} });
const dir = join(values.cache, values.version);
const sim = await loadSim(dir);
sim.init(loadMessage(join(dir, "init.json")));
const track = loadMessage(join(dir, "tracks", `${values.track}.json`));
const entries = JSON.parse(readFileSync(values.export, "utf8")).entries.filter((e) => e.recording);
const started = performance.now();
let ticks = 0;

// Transcripts and checkpoint crossing frames for every run.
const runs = entries.map((entry) => {
  const keys = fromRecording(sim, entry.recording, entry.frames);
  const car = sim.createCar(track);
  const result = runToFinish(sim, car, keys, entry.frames + 10);
  sim.deleteCar(car);
  ticks += result.ticks;
  if (result.frames !== entry.frames) throw new Error(`run #${entry.position} does not reproduce`);
  return { position: entry.position, frames: entry.frames, keys, bounds: [0, ...result.checkpoints, entry.frames] };
});
const base = runs.find((run) => run.position === Number(values.base));
const sections = base.bounds.length - 1;

const rows = [];
let best = { frames: base.frames };
for (let k = 0; k < sections; k++) {
  // Savestate of the base lap at the start of section k.
  const car = sim.createCar(track);
  runToFinish(sim, car, base.keys, base.bounds[k]);
  ticks += base.bounds[k];
  const save = sim.snapshot(car);
  for (const donor of runs) {
    if (donor === base) continue;
    const a = base.bounds[k];
    const [da, db] = [donor.bounds[k], donor.bounds[k + 1]];
    const length = db - da;
    const shift = (a + length) - base.bounds[k + 1];
    const keys = new Uint8Array(base.keys.length + Math.max(0, -shift) + 5000);
    keys.set(base.keys.subarray(0, a));
    keys.set(donor.keys.subarray(da, db), a);
    // Remaining base inputs, shifted so they start where the spliced section ends.
    keys.set(base.keys.subarray(base.bounds[k + 1]), a + length);
    sim.restore(save, car);
    const result = runToFinish(sim, car, keys, base.frames + 3000, null, k);
    ticks += result.ticks;
    const sectionFrames = result.checkpoints[k] !== undefined ? result.checkpoints[k] - a
      : (k === sections - 1 && result.finished ? result.frames - a : null);
    const row = { section: k + 1, donor: donor.position, donor_section_ms: length,
      base_section_ms: base.bounds[k + 1] - a, spliced_section_ms: sectionFrames,
      finished: result.finished, frames: result.finished ? result.frames : null,
      delta_vs_base_ms: result.finished ? result.frames - base.frames : null };
    rows.push(row);
    if (result.finished && result.frames < best.frames) best = { frames: result.frames, keys: keys.slice(), row };
  }
  sim.deleteCar(car);
  const sec = rows.filter((r) => r.section === k + 1);
  const finished = sec.filter((r) => r.finished);
  const faster = finished.filter((r) => r.delta_vs_base_ms < 0);
  const reproduced = sec.filter((r) => r.spliced_section_ms !== null && r.spliced_section_ms === r.donor_section_ms).length;
  console.log(`section ${k + 1}: ${finished.length}/${sec.length} finish, ${faster.length} faster ` +
    `(best Δ ${finished.length ? Math.min(...finished.map((r) => r.delta_vs_base_ms)) : "–"} ms), ` +
    `donor section time reproduced exactly in ${reproduced}`);
}

let verification = null;
if (best.keys) {
  verification = verifyTranscript(sim, track, best.keys, best.frames);
  console.log(`best splice: ${best.frames} ms (Δ ${best.frames - base.frames} ms), section ${best.row.section} from #${best.row.donor}; ` +
    `full replay ${verification.replay_frames}, game Verify ${verification.game_verify}`);
}
mkdirSync(dirname(values.out), { recursive: true });
writeFileSync(values.out, JSON.stringify({
  base: base.position, base_frames: base.frames, ticks, wall_s: (performance.now() - started) / 1000,
  best: best.keys ? { frames: best.frames, ...best.row, verification } : null, rows,
}, null, 2));
console.log(`ticks ${ticks.toLocaleString()}, wall ${((performance.now() - started) / 1000).toFixed(1)} s`);
