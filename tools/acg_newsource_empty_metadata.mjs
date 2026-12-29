import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { loadMessage, loadSim } from "./polysim/polysim.mjs";

const dir = ".cache/polytrack/0.6.3";
const files = [process.execPath, "tools/acg_newsource_empty_metadata.mjs", "tools/polysim/polysim.mjs",
  "docs/research/acg-followup/new-sources/empty-metadata-plan.md", `${dir}/init.json`,
  `${dir}/tracks/summer-1.json`, `${dir}/simulation_worker.bundle.js`, `${dir}/polytrack_physics.js`, `${dir}/polytrack_physics.wasm`];
const hashes = Object.fromEntries(files.map((p) => [p, createHash("sha256").update(readFileSync(p)).digest("hex")]));
const sim = await loadSim(dir);
sim.init(loadMessage(`${dir}/init.json`));
const Track = sim.api.Track;
const base = Track.fromSaveString(loadMessage(`${dir}/tracks/summer-1.json`).trackData);
if (!base) throw new Error("fixed track does not parse");
const args = [["environment_sun", base.environment, base.sunDirection], ["sun_environment", base.sunDirection, base.environment]];
const checks = [];
for (const [name, first, second] of args) {
  const row = {name};
  try {
    const empty = new Track(first, second);
    row.constructed = true;
    row.number_of_parts = empty.numberOfParts;
    row.has_start = empty.hasStartingPoint();
    const save = empty.toSaveString();
    row.save_is_string = typeof save === "string";
    row.save_roundtrip = !!Track.fromSaveString(save);
  } catch (error) { row.error = {name: error.name, message: String(error.message).slice(0, 300)}; }
  checks.push(row);
}
const result = {schema: "acg.newsource.empty-metadata.v1", node: process.version, hashes, checks};
mkdirSync("runs/research/acg-followup/new-sources", {recursive: true});
writeFileSync("runs/research/acg-followup/new-sources/empty-metadata.json", `${JSON.stringify(result, null, 2)}\n`);
console.log(JSON.stringify(checks, null, 2));
if (checks.some((row) => row.error)) process.exitCode = 1;
