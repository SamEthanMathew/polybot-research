// Independent audit of final laps: fresh full replay from t=0 plus the game's Verify, per-section splits against the WR,
// and distance from the WR line. Read-only and offline.
//
// Usage: node tools/polysim/lap_audit.mjs --out audit.json runs/.../study/m1-c128-seed3.json ...

import { readFileSync, writeFileSync } from "node:fs";
import { basename, join } from "node:path";
import { parseArgs } from "node:util";
import { loadMessage, loadSim } from "./polysim.mjs";
import { alignIndex, referenceTrace } from "./repair.mjs";
import { fromRecording } from "./transcript.mjs";

const { values, positionals } = parseArgs({ allowPositionals: true, options: {
  export: { type: "string", default: "runs/leaderboard/summer-5-top50.json" }, track: { type: "string", default: "summer-5" },
  version: { type: "string", default: "0.6.3" }, cache: { type: "string", default: ".cache/polytrack" }, out: { type: "string" },
} });
const dir = join(values.cache, values.version);
const sim = await loadSim(dir);
sim.init(loadMessage(join(dir, "init.json")));
const track = loadMessage(join(dir, "tracks", `${values.track}.json`));
const wr = JSON.parse(readFileSync(values.export, "utf8")).entries.find((e) => e.position === 1);
const ref = referenceTrace(sim, track, fromRecording(sim, wr.recording, wr.frames, 0), wr.frames);
const wrCross = [0, ...ref.crossings.filter((c) => c < wr.frames), wr.frames];
const laps = [];
for (const path of positionals) {
  const run = JSON.parse(readFileSync(path, "utf8"));
  const frames = run.final_verification.replay_frames;
  const lap = referenceTrace(sim, track, fromRecording(sim, run.final_recording, frames, 0), frames);
  const cross = [0, ...lap.crossings.filter((c) => c < frames), frames];
  if (cross.length !== wrCross.length) throw new Error(`${path}: ${cross.length} splits vs WR ${wrCross.length}`);
  const offline = [];
  for (let sec = 0; sec + 1 < cross.length; sec++) {
    let sum = 0, max = 0, n = 0, guess = wrCross[sec];
    for (let f = cross[sec]; f < cross[sec + 1]; f++) {
      const a = alignIndex(ref, lap.pos.subarray(3 * f, 3 * f + 3), guess, 300);
      guess = a.j; sum += a.dist; max = Math.max(max, a.dist); n += 1;
    }
    offline.push({ mean_m: sum / n, max_m: max });
  }
  laps.push({ name: basename(path, ".json"), arm: run.arm, seed: run.seed, frames, reported_frames: run.final_frames,
    game_verify: sim.verify(track, run.final_recording, frames), crossings: cross,
    section_gain_ms: cross.slice(1).map((c, i) => (wrCross[i + 1] - wrCross[i]) - (c - cross[i])), offline });
}
writeFileSync(values.out, JSON.stringify({ wr_crossings: wrCross, laps }, null, 1));
for (const l of laps) console.log(l.name, l.frames, l.game_verify, l.section_gain_ms.join(" "));
