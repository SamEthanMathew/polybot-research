// Fidelity check for imported polytrack-tas recordings (tools/import_tas_runs.py): every recording of a track must finish
// at exactly its claimed frame in our headless simulator (full replay from t=0, no savestates) and pass the game's own
// Verify. A track enters the multi-track study only if all its recordings pass (CLAUDE.md section 5, fidelity first).
//
// Usage: node tools/polysim/tas_fidelity.mjs --track summer-5 [--tas runs/tas] [--out runs/tas/fidelity-summer-5.json]

import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { parseArgs } from "node:util";
import { loadMessage, loadSim } from "./polysim.mjs";
import { gameHashes } from "./provenance.mjs";
import { fromRecording, runToFinish } from "./transcript.mjs";

const { values } = parseArgs({ options: {
  track: { type: "string" }, tas: { type: "string", default: "runs/tas" }, out: { type: "string", default: "" },
  version: { type: "string", default: "0.6.3" }, cache: { type: "string", default: ".cache/polytrack" },
} });
const dir = join(values.cache, values.version);
const sim = await loadSim(dir);
sim.init(loadMessage(join(dir, "init.json")));
const track = loadMessage(join(dir, "tracks", `${values.track}.json`));
const doc = JSON.parse(readFileSync(join(values.tas, `${values.track}.json`), "utf8"));
const results = doc.entries.map((e) => {
  const keys = fromRecording(sim, e.recording, e.frames);
  const car = sim.createCar(track);
  const run = runToFinish(sim, car, keys, e.frames + 1000);
  sim.deleteCar(car);
  const verify = sim.verify(track, e.recording, e.frames);
  return { position: e.position, claimed_frames: e.frames, replay_finished: run.finished, replay_frames: run.frames,
    game_verify: verify, ok: run.finished && run.frames === e.frames && verify === true };
});
const report = { schema: "polybot.tas-fidelity.v1", track: values.track, source: doc.source, source_commit: doc.source_commit,
  all_ok: results.every((r) => r.ok), results, ...gameHashes(dir, values.track) };
writeFileSync(values.out || join(values.tas, `fidelity-${values.track}.json`), JSON.stringify(report, null, 1));
for (const r of results) console.log(values.track, r.position, r.claimed_frames, r.replay_frames, r.game_verify, r.ok ? "OK" : "FAIL");
console.log(`${values.track}: ${report.all_ok ? "ALL OK" : "FAILURES"}`);
