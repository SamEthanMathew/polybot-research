// Reconnect the original output at fixed times before the starting lap's finish.
// Run from the repository root with the private files and Node version used for
// acg_audit.mjs. The numerical export contains no inputs, positions or names.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { loadMessage, loadSim } from "./polysim.mjs";
import { gameHashes } from "./provenance.mjs";
import { alignedReplay, drive, referenceTrace, statePosition, stateHeading, stateSpeed } from "./repair.mjs";
import { SafeSet, SAFESET_PARAMS, safeSetScore } from "./safeset.mjs";
import { G1_PARAMS } from "./search_g1.mjs";
import { fromRecording, toRecording } from "./transcript.mjs";

const audit = "results/research/acg-audit";
const work = "runs/research/acg-extension/horizon";
const out = "results/research/acg-extension/horizon.json";
const plan = "docs/paper/acg2027/extension/horizon-plan.md";
const read = file => JSON.parse(readFileSync(file, "utf8"));
const sha = bytes => createHash("sha256").update(bytes).digest("hex");
const hash = file => sha(readFileSync(file));
const write = (file, data) => {
  writeFileSync(file + ".part", JSON.stringify(data) + "\n");
  renameSync(file + ".part", file);
};
const meta = read(join(audit, "replay.json"));
const old = read(join(audit, "matches.json")).config;
const cache = join(".cache/polytrack", meta.game);
const cuts = [500, 1000, 2000, 3000, 4000, 5000, 6000, 8000, 10000, 12000, 14000, 16000];
const sources = {
  plan: hash(plan),
  script: hash(fileURLToPath(import.meta.url)),
  reports: hash(join(audit, "reports.csv")),
  replay: hash(join(audit, "replay.json")),
  matches: hash(join(audit, "matches.json")),
  input: hash(join(audit, "suffix_unpruned.json")),
};
assert.equal(sources.plan, "6b0e738254fc72ae07395b413b763b5c2a04a70cef92072ed5b983bae7b94f96");
assert.equal(sources.reports, "93e9bccb790e86ebcbf97b81cbfe92c17f96ce446c5ff79ef040784bfcfc4540");
assert.equal(sources.replay, "645657538114a8753e6d34af70b2fd36f6a55bbfd2b8d885e961cb27a98905b7");
assert.equal(sources.matches, "d3f392b97ac457c4486ed7cb05cb19159bfea23fda611ea2dbce28ce2b5b464e");
assert.equal(sources.input, old.input);
assert.equal(process.version, meta.node);
assert.deepEqual(SAFESET_PARAMS, old.match);
assert.deepEqual(G1_PARAMS, old.scoring);
for (const [name, digest] of Object.entries(old.helpers))
  assert.equal(hash("tools/polysim/" + name + ".mjs"), digest);
const slack = old.slack;
assert.equal(slack, 2000);
const config = {node: process.version, game: meta.game, cuts, slack, sources, helpers: old.helpers};
const frozen = sha(JSON.stringify(config));
const files = readFileSync(join(audit, "reports.csv"), "utf8").trim().split("\n").slice(1);
const reports = new Map(files.map(line => line.split(",").slice(0, 2)));
assert.equal(reports.size, 300);
const jobs = read(join(audit, "suffix_unpruned.json")).rows.filter(r =>
  r.cut === "checkpoint" && (r.id === "base" || r.final < r.base));
assert.equal(jobs.length, 202);
assert.equal(jobs.filter(r => r.id === "base").length, 6);
assert.equal(jobs.filter(r => r.id.includes("/a0-seed")).length, 13);
assert(jobs.every(r => r.base - cuts[0] < r.final && r.base > cuts.at(-1)));

const sim = await loadSim(cache);
sim.init(loadMessage(join(cache, "init.json")));
const bases = new Map();
function reference(r) {
  const key = r.track + "." + r.start;
  if (bases.has(key)) return bases.get(key);
  const hashes = gameHashes(cache, r.track);
  assert.deepEqual(hashes.game_files, meta.engine);
  assert.equal(hashes.track.sha256, meta.tracks[r.track].sha256);
  const track = loadMessage(join(cache, "tracks", r.track + ".json"));
  const tas = read("runs/tas/" + r.track + ".json");
  assert.equal(tas.source_commit, meta.tas_commit);
  const lap = r.start === "tas" ? tas.entries.at(-1) :
    read("runs/leaderboard/summer-5-top50.json").entries.find(e => e.position === 1);
  assert.equal(lap.frames, r.base);
  const keys = fromRecording(sim, lap.recording, r.base, slack);
  const ref = referenceTrace(sim, track, keys, r.base);
  const safe = new SafeSet(SAFESET_PARAMS);
  assert(safe.addLap(ref));
  assert.equal(ref.crossings[r.checkpoint - 1], r.resume);
  assert.equal(true, sim.verify(track, lap.recording, r.base));
  const base = {track, ref, safe};
  bases.set(key, base);
  return base;
}

function original(r, ref) {
  if (r.id === "base") return ref.keys.subarray(0, r.base);
  const bytes = readFileSync(join("runs/research", r.id));
  assert.equal(sha(bytes), reports.get(r.id));
  const report = JSON.parse(bytes);
  assert.equal(report.final_frames, r.final);
  assert.equal(report.base_frames, r.base);
  return fromRecording(sim, report.final_recording, r.final, 0);
}

function run(r, input, {track, ref, safe}) {
  const own = referenceTrace(sim, track, input, r.final);
  assert.equal(own.crossings[r.checkpoint - 1], r.at);
  assert.equal(sim.verify(track, toRecording(sim, input, r.final), r.final), true);
  assert.equal(input.findIndex((v, i) => ref.keys[i] !== v), r.firstChange);
  const limit = r.base + slack;
  let ticks = r.final;
  function cut(h) {
    const t = r.base - h;
    const p = own.pos.subarray(3 * (t - 1), 3 * t);
    const hit = safe.nearest(p, own.heading[t - 1]);
    let match = null;
    if (hit) {
      const u = hit.row + 1;
      assert.equal(r.base - u, hit.ttg);
      const angle = Math.abs(((own.heading[t - 1] - ref.heading[u - 1] + 540) % 360) - 180);
      const deficit = Math.max(0, hit.speed - own.speed[t - 1]);
      const score = t + hit.ttg + G1_PARAMS.speedPenaltyMs * deficit;
      match = {u, distance: hit.dist, angle, deficit, score};
    }
    function branch(policy) {
      const car = sim.createCar(track);
      const applied = new Uint8Array(limit);
      const prefix = drive(sim, car, i => input[i], applied, t);
      assert.equal(prefix.finished, false);
      assert.equal(prefix.frames, t);
      assert.deepEqual(applied.subarray(0, t), input.subarray(0, t));
      assert.deepEqual(statePosition(car.state), p);
      assert.equal(stateHeading(car.state), own.heading[t - 1]);
      assert.equal(stateSpeed(car.state), own.speed[t - 1]);
      const score = safeSetScore(car, ref, t, G1_PARAMS, new Float64Array(3), safe, () => Infinity);
      assert.equal(score, match?.score ?? Infinity);
      const result = drive(sim, car, policy, applied, limit);
      sim.deleteCar(car);
      ticks += prefix.ticks + result.ticks;
      let diff = 0;
      for (let i = t; i < Math.min(r.final, result.frames); i++) diff += Number(applied[i] !== input[i]);
      const finish = result.finished ? result.frames : null;
      if (diff === 0) assert.equal(finish, r.final);
      if (r.id === "base") assert.equal(finish, r.base);
      let verified = null;
      if (result.finished) {
        verified = sim.verify(track, toRecording(sim, applied, finish), finish);
        assert(verified);
      }
      return {finish, diff, verified};
    }
    const matched = match ? branch(i => ref.keys[Math.min(r.base - 1, match.u + i - t)]) : null;
    const clock = branch(i => ref.keys[i]);
    const aligned = branch(alignedReplay(ref));
    if (r.id === "base") assert(match && match.u === t && match.score === r.base);
    if (match?.u === t) assert.deepEqual(matched, clock);
    return {h, prefix: sha(input.subarray(0, t)), match, matched, clock, aligned};
  }
  const rows = cuts.map(cut);
  return {track: r.track, start: r.start, id: r.id, base: r.base, final: r.final, ticks, rows};
}

// One checkpoint per output. Resume only under identical source and input hashes.
mkdirSync(work, {recursive:true});
const results = [];
for (const [i, r] of jobs.entries()) {
  const base = reference(r);
  const input = original(r, base.ref);
  assert.equal(sha(input.subarray(0, r.at)), r.prefixSHA256);
  const signature = sha(JSON.stringify([frozen, r, sha(input), sha(base.ref.keys)]));
  const path = join(work, i + ".json");
  if (!existsSync(path)) write(path, {signature, result: run(r, input, base)});
  const saved = read(path);
  assert.equal(saved.signature, signature);
  assert.equal(saved.result.id, r.id);
  results.push(saved.result);
  console.log(new Date().toISOString(), results.length, "/", jobs.length, r.track, saved.result.ticks, "steps");
}
assert.equal(bases.size, 6);
const ticks = results.reduce((n, r) => n + r.ticks, 0)
  + Array.from(bases.values()).reduce((n, b) => n + b.ref.frames, 0);
write(out, {config, ticks, results});
console.log("Complete", ticks, "simulation steps, excluding offline game verification.");
