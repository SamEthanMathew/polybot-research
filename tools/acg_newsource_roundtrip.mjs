import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { loadMessage, loadSim } from "./polysim/polysim.mjs";
import { fromRecording, runToFinish } from "./polysim/transcript.mjs";

const dir = ".cache/polytrack/0.6.3";
const lapPath = "runs/tas/summer-1.json";
const files = [process.execPath, "tools/acg_newsource_roundtrip.mjs", "tools/polysim/polysim.mjs",
  "tools/polysim/transcript.mjs", "docs/research/acg-followup/new-sources/roundtrip-plan.md",
  `${dir}/init.json`, `${dir}/tracks/summer-1.json`, `${dir}/simulation_worker.bundle.js`,
  `${dir}/polytrack_physics.js`, `${dir}/polytrack_physics.wasm`, lapPath];
const hashes = Object.fromEntries(files.map((p) => [p, createHash("sha256").update(readFileSync(p)).digest("hex")]));
const result = {schema: "acg.newsource.roundtrip.v1", node: process.version, hashes, checks: []};
const sim = await loadSim(dir);
sim.init(loadMessage(`${dir}/init.json`));
const message = loadMessage(`${dir}/tracks/summer-1.json`);
const lap = JSON.parse(readFileSync(lapPath, "utf8")).entries[0];
if (!Number.isInteger(lap.frames) || typeof lap.recording !== "string") throw new Error("invalid reference entry");
const Track = sim.api.Track;
const original = Track.fromSaveString(message.trackData);
if (!original) throw new Error("original save does not parse");
const cases = [
  ["original", () => message.trackData],
  ["save_roundtrip", () => original.toSaveString()],
  ["export_roundtrip", () => {
    const decoded = Track.fromExportString(original.toExportString());
    if (!decoded) throw new Error("export does not parse");
    return decoded.toSaveString();
  }],
];
for (const [name, makeSave] of cases) {
  const row = {name};
  try {
    const save = makeSave();
    if (typeof save !== "string") throw new Error("save is not a string");
    const converted = Track.fromSaveString(save);
    if (!converted) throw new Error("round-tripped save does not parse");
    row.save_byte_equal = save === message.trackData;
    row.track_id_equal = converted.getId() === original.getId();
    const track = {...message, trackData: save};
    const keys = fromRecording(sim, lap.recording, lap.frames);
    const car = sim.createCar(track);
    const replay = runToFinish(sim, car, keys, lap.frames + 1000);
    sim.deleteCar(car);
    row.claimed_frames = lap.frames;
    row.replay_frames = replay.frames;
    row.finished = replay.finished;
    row.game_verify = sim.verify(track, lap.recording, lap.frames);
    row.ok = replay.finished && replay.frames === lap.frames && row.game_verify === true;
  } catch (error) {
    row.error = {name: error.name, message: String(error.message).slice(0, 300)};
  }
  result.checks.push(row);
}
mkdirSync("runs/research/acg-followup/new-sources", {recursive: true});
writeFileSync("runs/research/acg-followup/new-sources/roundtrip.json", `${JSON.stringify(result, null, 2)}\n`);
console.log(JSON.stringify(result.checks, null, 2));
if (result.checks.some((r) => !r.ok)) process.exitCode = 1;
