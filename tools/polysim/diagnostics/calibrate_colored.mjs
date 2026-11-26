// Offline calibration for the mechanism round (no search, no simulation beyond decoding the base laps): mean frames
// changed and key mix of one proposal per 1 s segment window, per operator family, on the five S1 benchmark base laps.
// Used once to set COLORED_PARAMS.sigma so coloured noise changes as many frames as pulse; also documents the key mix of
// keymix vs pulse. Usage: node tools/polysim/diagnostics/calibrate_colored.mjs [sigma ...]
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { rng } from "../edits.mjs";
import { COLORED_PARAMS, coloredWindow, proposalFor } from "../mechanism.mjs";
import { loadMessage, loadSim } from "../polysim.mjs";
import { DOWN, LEFT, RIGHT, UP, fromRecording } from "../transcript.mjs";

const root = new URL("../../..", import.meta.url).pathname;
const v = join(root, ".cache/polytrack/0.6.3");
const sim = await loadSim(v); sim.init(loadMessage(join(v, "init.json")));
const BASES = { "summer-5": 2, "winter-3": 2, "winter-5": 3, "desert-1": 2, "summer-7": 3 };
const N = 4000;
function stats(keysBase, propose, seed) {
  const random = rng(seed);
  let changed = 0, steer = 0, up = 0, down = 0, noop = 0;
  for (let n = 0; n < N; n++) {
    const s0 = 1000 * Math.floor(random() * Math.floor((keysBase.length - 2000) / 1000));
    const k = keysBase.slice();
    propose(random, k, s0, s0 + 1000);
    let c = 0;
    for (let f = s0; f < s0 + 1000; f++) {
      const d = k[f] ^ keysBase[f];
      if (d) c++;
      if (d & (LEFT | RIGHT)) steer++;
      if (d & UP) up++;
      if (d & DOWN) down++;
    }
    changed += c; if (!c) noop++;
  }
  return { frames: +(changed / N).toFixed(1), noop: +(noop / N).toFixed(3), steer: +(steer / N).toFixed(1), up: +(up / N).toFixed(1), down: +(down / N).toFixed(1) };
}
const sigmas = process.argv.slice(2).map(Number);
for (const [t, pos] of Object.entries(BASES)) {
  const e = JSON.parse(readFileSync(join(root, `runs/tas/${t}.json`), "utf8")).entries.find((x) => x.position === pos);
  const keys = fromRecording(sim, e.recording, e.frames, 0);
  const row = { track: t };
  for (const name of ["pulse", "random", "keymix", "solid"]) row[name] = stats(keys, proposalFor(name), 7);
  for (const s of sigmas.length ? sigmas : [COLORED_PARAMS.sigma]) {
    row[`colored_${s}`] = stats(keys, (r, k, a, b) => coloredWindow(r, k, a, b, { ...COLORED_PARAMS, sigma: s }), 7);
  }
  console.log(JSON.stringify(row));
}
