import { readFileSync } from "node:fs";
import { join } from "node:path";
import { loadMessage, loadSim } from "/usr1/home/semathew/poly-bot/tools/polysim/polysim.mjs";
import { referenceTrace } from "/usr1/home/semathew/poly-bot/tools/polysim/repair.mjs";
import { fromRecording } from "/usr1/home/semathew/poly-bot/tools/polysim/transcript.mjs";
const v = "/usr1/home/semathew/poly-bot/.cache/polytrack/0.6.3";
const sim = await loadSim(v); sim.init(loadMessage(join(v, "init.json")));
// time gap (slow - fast) at matched position: for each sampled point of the slow lap, nearest point on fast lap -> its frame
for (const t of process.argv.slice(2)) {
  const track = loadMessage(join(v, "tracks", `${t}.json`));
  const es = JSON.parse(readFileSync(`/usr1/home/semathew/poly-bot/runs/tas/${t}.json`, "utf8")).entries;
  const [fast, slow] = [es[0], es[es.length - 1]];
  const rf = referenceTrace(sim, track, fromRecording(sim, fast.recording, fast.frames), fast.frames);
  const rs = referenceTrace(sim, track, fromRecording(sim, slow.recording, slow.frames), slow.frames);
  let j = 0; const out = [];
  const step = Math.floor(rs.frames / 10); const fine = 100;
  for (let i = fine; i <= rs.frames; i += fine) {
    const ii = Math.min(i, rs.frames) - 1; let best = Infinity, bj = j;
    for (let k = Math.max(0, j - 500); k < Math.min(rf.frames, j + 400); k++) {
      const d = Math.hypot(rs.pos[3*ii]-rf.pos[3*k], rs.pos[3*ii+1]-rf.pos[3*k+1], rs.pos[3*ii+2]-rf.pos[3*k+2]);
      if (d < best) { best = d; bj = k; } }
    j = bj; if (i % step < fine) out.push(`${Math.round(100*(ii+1)/rs.frames)}%:${ii - bj}`);
  }
  console.log(`${t} (gap ${slow.frames - fast.frames} ms) cumulative ms gained by fast lap at % of slow lap: ${out.join(" ")}`);
}
