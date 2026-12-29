import { loadMessage, loadSim } from "./polysim/polysim.mjs";
const dir = ".cache/polytrack/0.6.3";
const sim = await loadSim(dir);
sim.init(loadMessage(`${dir}/init.json`));
const Track = sim.api.Track;
const track = Track.fromSaveString(loadMessage(`${dir}/tracks/summer-1.json`).trackData);
if (!track) throw new Error("known track failed to parse");
const summary = (v) => ({type: typeof v, constructor: v?.constructor?.name ?? null,
  keys: v && typeof v === "object" && !Array.isArray(v) ? Object.keys(v).sort() : undefined,
  length: Array.isArray(v) || ArrayBuffer.isView(v) ? v.length : undefined});
const samples = [];
let callbacks = 0;
track.forEachPart((...args) => { callbacks++; if (samples.length < 3) samples.push(args.map(summary)); });
console.log(JSON.stringify({forEachPart_arity: Track.prototype.forEachPart.length,
  addPart_arity: Track.prototype.addPart.length, reported_parts: track.numberOfParts, callbacks, samples}));
