import { readFileSync } from "node:fs";
import { join } from "node:path";
import { loadMessage, loadSim } from "/usr1/home/semathew/poly-bot/tools/polysim/polysim.mjs";
import { referenceTrace } from "/usr1/home/semathew/poly-bot/tools/polysim/repair.mjs";
import { fromRecording } from "/usr1/home/semathew/poly-bot/tools/polysim/transcript.mjs";
const v = "/usr1/home/semathew/poly-bot/.cache/polytrack/0.6.3";
const sim = await loadSim(v); sim.init(loadMessage(join(v, "init.json")));
for (const t of process.argv.slice(2)) {
  const track = loadMessage(join(v, "tracks", `${t}.json`));
  const es = JSON.parse(readFileSync(`/usr1/home/semathew/poly-bot/runs/tas/${t}.json`, "utf8")).entries;
  const fast = es[0], slow = es[es.length - 1];
  const kf = fromRecording(sim, fast.recording, fast.frames), ks = fromRecording(sim, slow.recording, slow.frames);
  const rf = referenceTrace(sim, track, kf, fast.frames), rs = referenceTrace(sim, track, ks, slow.frames);
  let first = -1, ndiff = 0; const n = Math.min(kf.length, ks.length);
  for (let f = 0; f < n; f++) if (kf[f] !== ks[f]) { if (first < 0) first = f; ndiff++; }
  // nearest-point distance from slow trace to fast trace (sampled), max and median
  const d = [];
  for (let i = 0; i < rs.frames; i += 50) { let best = Infinity;
    for (let j = Math.max(0, i - 3000); j < Math.min(rf.frames, i + 3000); j += 5) {
      const dx = rs.pos[3*i]-rf.pos[3*j], dy = rs.pos[3*i+1]-rf.pos[3*j+1], dz = rs.pos[3*i+2]-rf.pos[3*j+2];
      best = Math.min(best, Math.hypot(dx, dy, dz)); }
    d.push(best); }
  const sd = [...d].sort((a, b) => a - b);
  console.log(`${t}: ${es.length} runs, fast ${fast.frames} slow ${slow.frames} (gap ${slow.frames - fast.frames} ms); first input diff ${(first/1000).toFixed(2)} s, frames differing ${(100*ndiff/n).toFixed(0)}%; line separation median ${sd[sd.length>>1].toFixed(2)} m, p90 ${sd[Math.floor(sd.length*0.9)].toFixed(2)} m, max ${sd[sd.length-1].toFixed(1)} m`);
}
