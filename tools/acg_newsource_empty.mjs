import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { loadMessage, loadSim } from "./polysim/polysim.mjs";

const dir = ".cache/polytrack/0.6.3";
const files = [process.execPath, "tools/acg_newsource_empty.mjs", "tools/polysim/polysim.mjs",
  "docs/research/acg-followup/new-sources/empty-track-plan.md", `${dir}/init.json`,
  `${dir}/simulation_worker.bundle.js`, `${dir}/polytrack_physics.js`, `${dir}/polytrack_physics.wasm`];
const hashes = Object.fromEntries(files.map((p) => [p, createHash("sha256").update(readFileSync(p)).digest("hex")]));
const result = {schema: "acg.newsource.empty.v1", node: process.version, hashes};
const sim = await loadSim(dir);
sim.init(loadMessage(`${dir}/init.json`));
const Track = sim.api.Track;
result.arities = Object.fromEntries(["fromSaveString", "fromExportString"].map((k) => [k, Track[k].length]));
Object.assign(result.arities, Object.fromEntries(["addPart", "toSaveString", "toExportString", "getStartTransform"].map((k) => [k, Track.prototype[k].length])));
result.constructor_arity = Track.length;
try {
  const track = new Track();
  result.constructed = true;
  result.number_of_parts = track.numberOfParts;
  result.has_start = track.hasStartingPoint();
  const save = track.toSaveString();
  result.save_is_string = typeof save === "string";
  result.save_roundtrip = !!Track.fromSaveString(save);
} catch (error) {
  result.error = {name: error.name, message: String(error.message).slice(0, 300)};
}
mkdirSync("runs/research/acg-followup/new-sources", {recursive: true});
writeFileSync("runs/research/acg-followup/new-sources/empty-track.json", `${JSON.stringify(result, null, 2)}\n`);
console.log(JSON.stringify({constructor_arity: result.constructor_arity, arities: result.arities,
  constructed: result.constructed, number_of_parts: result.number_of_parts, has_start: result.has_start,
  save_is_string: result.save_is_string, save_roundtrip: result.save_roundtrip, error: result.error}, null, 2));
if (result.error) process.exitCode = 1;
