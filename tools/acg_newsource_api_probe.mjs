import { createHash } from "node:crypto";
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { loadMessage, loadSim } from "./polysim/polysim.mjs";

const dir = ".cache/polytrack/0.6.3";
const inputs = [
  process.execPath, "tools/acg_newsource_api_probe.mjs", "tools/polysim/polysim.mjs",
  `${dir}/init.json`, `${dir}/tracks/summer-1.json`, `${dir}/simulation_worker.bundle.js`,
  `${dir}/polytrack_physics.js`, `${dir}/polytrack_physics.wasm`,
  "docs/research/acg-followup/new-sources/api-probe-plan.md",
];
const sha256 = (path) => createHash("sha256").update(readFileSync(path)).digest("hex");
const hashes = Object.fromEntries(inputs.map((path) => [path, sha256(path)]));
const result = { schema: "acg.newsource.api-probe.v1", node: process.version, hashes, result: null };
try {
  const sim = await loadSim(dir);
  sim.init(loadMessage(`${dir}/init.json`));
  const msg = loadMessage(`${dir}/tracks/summer-1.json`);
  const Track = sim.api.Track;
  const parsed = Track.fromSaveString(msg.trackData);
  if (!parsed) throw new Error("Track.fromSaveString returned no track");
  result.result = {
    staticProperties: Object.getOwnPropertyNames(Track).sort(),
    prototypeProperties: Object.getOwnPropertyNames(Track.prototype).sort(),
    instanceProperties: Object.getOwnPropertyNames(parsed).sort(),
    trackFields: Object.fromEntries(Object.entries(msg).map(([key, value]) => [key,
      { type: typeof value, constructor: value?.constructor?.name ?? null,
        size: typeof value === "string" || Array.isArray(value) || ArrayBuffer.isView(value) ? value.length : null },
    ])),
  };
} catch (error) {
  result.error = { name: error.name, message: String(error.message).slice(0, 300) };
}
mkdirSync("runs/research/acg-followup/new-sources", { recursive: true });
writeFileSync("runs/research/acg-followup/new-sources/api-probe.json", `${JSON.stringify(result, null, 2)}\n`);
console.log(JSON.stringify(result.result ?? result.error, null, 2));
if (result.error) process.exitCode = 1;
