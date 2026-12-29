// Where do the same 161 leads disappear? See extension/progress-plan.md.
// The three endpoints per prefix are already known. We remeasure the intervening
// states from tick zero and compare the very next mandatory checkpoint.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { loadMessage, loadSim } from "./polysim.mjs";
import { gameHashes } from "./provenance.mjs";
import { alignedReplay, stateCheckpoint, referenceTrace, statePosition, stateHeading, stateSpeed } from "./repair.mjs";
import { SafeSet, SAFESET_PARAMS, safeSetScore } from "./safeset.mjs";
import { G1_PARAMS } from "./search_g1.mjs";
import { CONTROLS, fromRecording, toRecording } from "./transcript.mjs";

const audit = "results/research/acg-audit";
const work = "runs/research/acg-extension/progress";
const out = "results/research/acg-extension/progress.json";
const plan = "docs/paper/acg2027/extension/progress-plan.md";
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
const cuts = [0, 1000, 3000];
const sources = {
  plan: hash(plan),
  script: hash(fileURLToPath(import.meta.url)),
  reports: hash(join(audit, "reports.csv")),
  replay: hash(join(audit, "replay.json")),
  matches: hash(join(audit, "matches.json")),
  input: hash(join(audit, "suffix_unpruned.json")),
};
assert.equal(sources.plan, "32448f50a394da32ad4dc3ed21fcdb211fd181a6415d775f56a0b9a992b345b7");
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

const matches = new Map(read(join(audit, "matches.json")).rows.map(r => [r.key, r]));
const getKey = r => [r.track, r.start, r.at, r.prefixSHA256].join(".");
const cases = new Map();
let forward = 0;
for (const r of read(join(audit, "suffix_unpruned.json")).rows) {
  if (r.cut !== "checkpoint") continue;
  if (r.id !== "base") {
    if (!r.changed || r.lead <= 0 || r.final >= r.base || r.id.includes("/a0-seed")) continue;
    forward++;
  }
  const k = getKey(r), previous = cases.get(k);
  if (previous) {
    assert.equal(previous.aligned, r.aligned);
    assert.equal(previous.fixed, r.fixed);
  }
  if (!previous || r.id < previous.id) cases.set(k, r);
}
const jobs = [...cases.values()].sort((a,b) => Number(a.id !== "base") - Number(b.id !== "base"));
assert.equal(forward, 176);
assert.equal(jobs.length, 167);
assert.equal(jobs.filter(r => r.id === "base").length, 6);
for (const r of jobs) {
  assert.equal(matches.get(getKey(r)).run, r.id);
  assert.equal(matches.get(getKey(r)).finish, r.id === "base" ? r.base : null);
}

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

function snapshot(car, ref, safe, elapsed, changed) {
  const p = statePosition(car.state);
  const heading = stateHeading(car.state);
  const hit = safe.nearest(p, heading);
  let match = null;
  if (hit) {
    const u = hit.row + 1;
    const deficit = Math.max(0, hit.speed - stateSpeed(car.state));
    const angle = Math.abs(((heading - ref.heading[hit.row] + 540) % 360) - 180);
    const score = car.frames + hit.ttg + G1_PARAMS.speedPenaltyMs * deficit;
    match = {u, deficit, angle, distance: hit.dist, score};
  }
  // We count eligibility and positive matched estimates only. A fallback score
  // cannot turn a missed match into a usable continuation.
  const cost = safeSetScore(car, ref, car.frames, G1_PARAMS, p, safe, () => Infinity);
  assert.equal(cost, match?.score ?? Infinity);
  return {elapsed, changed, match};
}

function measure(r, input, {track, ref, safe}) {
  const key = getKey(r), previous = matches.get(key);
  const next = ref.crossings[r.checkpoint], limit = r.base + slack;
  assert(r.resume < next && next < r.base && r.at + 3000 < r.final);
  assert.equal(sha(input.subarray(0, r.at)), r.prefixSHA256);
  function replay(policy, known) {
    const car = sim.createCar(track);
    const applied = new Uint8Array(limit);
    const samples = [];
    let changed = 0, following = null;
    while (!car.hasFinished && car.frames < limit) {
      const t = car.frames;
      const bits = t < r.at ? input[t] : policy(t, car.state);
      assert(Number.isInteger(bits) && bits >= 0 && bits < 16);
      applied[t] = bits;
      if (t >= r.at && t < r.final && input[t] !== bits) changed++;
      const cp = stateCheckpoint(sim.step(car, CONTROLS[bits]));
      if (t + 1 < r.at) assert(cp < r.checkpoint);
      if (t + 1 === r.at) assert.equal(cp, r.checkpoint);
      if (cp > r.checkpoint && following === null) following = car.frames;
      const elapsed = car.frames - r.at;
      if (cuts.includes(elapsed)) samples.push(snapshot(car, ref, safe, elapsed, changed));
    }
    const finish = car.hasFinished ? car.frames : null;
    const frames = car.frames;
    sim.deleteCar(car);
    assert.deepEqual(applied.subarray(0, r.at), input.subarray(0, r.at));
    assert.equal(finish, known);
    assert.equal(samples.length, cuts.length);
    assert.deepEqual(samples[0].match, {...previous.single, score: previous.cost});
    let verified = null;
    if (finish !== null) {
      assert(following !== null && following < finish);
      verified = sim.verify(track, toRecording(sim, applied, finish), finish);
      assert.equal(verified, true);
    }
    return {following, finish, verified, frames, samples};
  }
  const own = replay(t => input[t], r.self);
  const expected = r.id === "base" ? next : meta.tracks[r.track].finals[r.id].crossings[r.checkpoint];
  assert.equal(own.following, expected);
  const matched = replay(t => ref.keys[Math.min(r.base - 1, previous.single.u + t - r.at)], previous.finish);
  const aligned = replay(alignedReplay(ref), r.aligned);
  for (const arm of [own, matched, aligned]) {
    for (let i = 0; i < cuts.length; i++) {
      if (arm.samples[i].changed === 0) assert.deepEqual(arm.samples[i], own.samples[i]);
    }
    if (r.id === "base") {
      assert.equal(arm.following, next);
      assert.equal(arm.finish, r.base);
    }
  }
  return {key, id:r.id, next, own, matched, aligned};
}

mkdirSync(work, {recursive:true});
const rows = [];
for (const [i, job] of jobs.entries()) {
  const context = reference(job);
  const input = original(job, context.ref);
  const path = join(work, i + ".json");
  if (!existsSync(path)) write(path, {frozen, row:measure(job, input, context)});
  const saved = read(path);
  assert.equal(saved.frozen, frozen);
  assert.equal(saved.row.key, getKey(job));
  assert.equal(saved.row.id, job.id);
  rows.push(saved.row);
  if (i < 6 || (i+1) % 10 === 0) console.log(new Date().toISOString(), i+1, "/", jobs.length);
}
const steps = rows.reduce((n,r) => n+r.own.frames+r.matched.frames+r.aligned.frames, 0) +
  [...bases.values()].reduce((n,c) => n + c.ref.frames, 0);
assert.equal(bases.size, 6);
write(out, {config, steps, rows});
console.log(new Date().toISOString(), "Validated all", rows.length, "triples,", steps, "simulation steps.");
