// Download the PolyTrack simulation files into the gitignored cache and record hashes.
// Usage: node tools/polysim/fetch_game.mjs [--version 0.6.3] [--cache .cache/polytrack]
// These files belong to the game's developer; never commit or redistribute them.

import { createHash } from "node:crypto";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { parseArgs } from "node:util";

const { values } = parseArgs({
  options: { version: { type: "string", default: "0.6.3" }, cache: { type: "string", default: ".cache/polytrack" } },
});
const base = `https://app-polytrack.kodub.com/${values.version}/`;
const files = {
  "simulation_worker.bundle.js": "simulation_worker.bundle.js",
  "polytrack_physics.js": "lib/polytrack_physics.js",
  "polytrack_physics.wasm": "polytrack_physics.wasm",
};
const dir = join(values.cache, values.version);
mkdirSync(dir, { recursive: true });
const manifest = { version: values.version, fetched_at: new Date().toISOString(), files: {} };
for (const [name, path] of Object.entries(files)) {
  const response = await fetch(base + path);
  if (!response.ok) throw new Error(`${path}: HTTP ${response.status}`);
  const bytes = Buffer.from(await response.arrayBuffer());
  writeFileSync(join(dir, name), bytes);
  manifest.files[name] = { url: base + path, bytes: bytes.length, sha256: createHash("sha256").update(bytes).digest("hex") };
  console.log(`${name}: ${bytes.length} bytes ${manifest.files[name].sha256}`);
}
writeFileSync(join(dir, "manifest.json"), JSON.stringify(manifest, null, 2));
