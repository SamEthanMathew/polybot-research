// Retrospective terminal costs on the checkpoint cases in match-plan.md.
// No saved states, new searches, score tuning or online activity.
// Usage: node tools/polysim/acg_match.mjs [output.json] from the project root.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { loadMessage, loadSim } from "./polysim.mjs";
import { gameHashes } from "./provenance.mjs";
import { alignIndex, referenceTrace, stateCheckpoint, stateHeading, statePosition, stateSpeed } from "./repair.mjs";
import { SafeSet, SAFESET_PARAMS, safeSetScore } from "./safeset.mjs";
import { endScore, G1_PARAMS } from "./search_g1.mjs";
import { CONTROLS, fromRecording, verifyTranscript } from "./transcript.mjs";

const dir = "results/research/acg-audit";
const read = file => JSON.parse(readFileSync(file, "utf8"));
const digest = data => createHash("sha256").update(data).digest("hex");
const hash = file => digest(readFileSync(file));
const meta = read(join(dir, "replay.json"));
const cache = join(".cache/polytrack", meta.game);
const source = join(dir, "suffix_unpruned.json");
const grid = join(dir, "offsets.json");
const offsets = read(grid);
const times = new Map(offsets.results.map(r => [r.key, r.times]));
const { radius, slack } = offsets.config;
const helpers = ["polysim", "provenance", "repair", "safeset", "search_g1", "transcript"];
const config = { node: process.version, game: meta.game, radius, slack, input: hash(source), grid: hash(grid),
  plan: hash("docs/paper/acg2027/match-plan.md"), program: hash(fileURLToPath(import.meta.url)),
  helpers: Object.fromEntries(helpers.map(n => [n, hash("tools/polysim/" + n + ".mjs")])),
  match: SAFESET_PARAMS, scoring: G1_PARAMS };
assert.equal(config.node, meta.node);
assert.equal(config.input, offsets.config.input);
assert.equal(slack, 2000);
assert.equal(radius, 200);

// Read the accepted update itself. It may refer to an older incumbent.
function acceptedReference(r, key) {
  const raw = readFileSync(join("runs/research", r.id));
  const report = JSON.parse(raw);
  const a = report.trajectory;
  const last = a.at(-1);
  assert.equal(a[0].frames, r.base);
  assert.equal(last.frames, r.final);
  assert(a.slice(1).every((p, i) => p.frames < a[i].frames));
  const prior = a.findIndex(p => p.frames === last.ref_frames);
  assert(prior >= 0 && prior < a.length - 1);
  assert(report.passes.some(p => p.finished && p.worker === last.worker &&
    p.frames === last.frames && p.ref_frames === last.ref_frames));
  return { key, run: r.id, sha256: digest(raw), updates: a.length - 1, reference: last.ref_frames, prior };
}

const unique = new Map(), parents = [];
for (const r of read(source).rows) {
  if (r.cut !== "checkpoint" || (r.id !== "base" && (!r.changed || r.final >= r.base))) continue;
  const key = [r.track, r.start, r.at, r.prefixSHA256].join(".");
  assert(times.has(key));
  if (!unique.has(key)) unique.set(key, r);
  if (r.id !== "base" && !r.id.includes("/a0-seed")) parents.push(acceptedReference(r, key));
}
assert.equal(unique.size, times.size);
assert.equal(parents.length, 179);

const sim = await loadSim(cache);
sim.init(loadMessage(join(cache, "init.json")));
const bases = new Map();
let ticks = 0;
function reference(r) {
  const name = r.track + "." + r.start;
  if (!bases.has(name)) {
    const hashes = gameHashes(cache, r.track);
    assert.deepEqual(hashes.game_files, meta.engine);
    assert.equal(hashes.track.sha256, meta.tracks[r.track].sha256);
    const track = loadMessage(join(cache, "tracks", r.track + ".json"));
    const lap = r.start === "human" ?
      read("runs/leaderboard/summer-5-top50.json").entries.find(e => e.position === 1) :
      read("runs/tas/" + r.track + ".json").entries.at(-1);
    assert.equal(lap.frames, r.base);
    const keys = fromRecording(sim, lap.recording, r.base, 0);
    const ref = referenceTrace(sim, track, keys, r.base);
    ticks += ref.frames;
    const safe = new SafeSet(SAFESET_PARAMS);
    assert(safe.addLap(ref));
    bases.set(name, { track, ref, safe });
  }
  return bases.get(name);
}

function measures(car, ref, safe) {
  const t = car.frames, p = statePosition(car.state);
  const v = stateSpeed(car.state), h = stateHeading(car.state);
  const closest = alignIndex(ref, p, t - 1, 4000);
  const hit = safe.nearest(p, h);
  const describe = (j, distance) => ({
    u: j + 1, distance, deficit: Math.max(0, ref.speed[j] - v),
    angle: Math.abs(((h - ref.heading[j] + 540) % 360) - 180),
  });
  const standard = describe(closest.j, closest.dist);
  const single = hit ? describe(hit.row, hit.dist) : null;
  const tracking = c => endScore(c, ref, t, G1_PARAMS, p);
  const J = tracking(car);
  const cost = safeSetScore(car, ref, t, G1_PARAMS, p, safe, tracking);
  assert(Number.isFinite(J) && Number.isFinite(cost));
  assert(Math.abs(J - (t - standard.u + 100*standard.distance + 20*standard.deficit + 5*standard.angle)) < 1e-8);
  const expected = hit ? t + ref.frames - single.u + 20*single.deficit : J + ref.frames + 1;
  assert(Math.abs(cost - expected) < 1e-8);
  return { standard, single, J, cost };
}

function measure(key, r) {
  const { track, ref, safe } = reference(r);
  assert.equal(ref.crossings[r.checkpoint - 1], r.resume);
  const original = r.id === "base" ? ref.keys :
    fromRecording(sim, read(join("runs/research", r.id)).final_recording, r.final, 0);
  assert.equal(digest(original.subarray(0, r.at)), r.prefixSHA256);
  const car = sim.createCar(track);
  for (let f = 0; f < r.at; f++) {
    if (f + 1 === r.at) assert(stateCheckpoint(car.state) < r.checkpoint);
    sim.step(car, CONTROLS[original[f]]);
  }
  assert.equal(car.frames, r.at);
  assert.equal(stateCheckpoint(car.state), r.checkpoint);
  const row = measures(car, ref, safe);
  for (let f = r.at; f < r.final; f++) sim.step(car, CONTROLS[original[f]]);
  assert(car.hasFinished && car.frames === r.final);
  ticks += car.frames;
  sim.deleteCar(car);

  let delta = null, finish = null, verified = null;
  if (row.single) {
    // A row at elapsed time u has already consumed inputs 0 through u-1.
    delta = row.single.u - r.resume;
    const keys = new Uint8Array(r.base + slack);
    keys.set(original.subarray(0, r.at));
    for (let f = r.at; f < keys.length; f++)
      keys[f] = ref.keys[Math.min(r.base - 1, row.single.u + f - r.at)];
    const continuation = sim.createCar(track);
    while (!continuation.hasFinished && continuation.frames < keys.length)
      sim.step(continuation, CONTROLS[keys[continuation.frames]]);
    ticks += continuation.frames;
    if (continuation.hasFinished) finish = continuation.frames;
    sim.deleteCar(continuation);
    if (Math.abs(delta) <= radius) assert.equal(finish, times.get(key)[delta + radius]);
    if (finish !== null) {
      verified = verifyTranscript(sim, track, keys, finish).ok;
      assert(verified);
    }
  }
  return { key, run: r.id, ...row, delta, finish, verified };
}

const rows = Array.from(unique, ([key, r]) => measure(key, r));
const output = process.argv[2] ?? join(dir, "matches.json");
writeFileSync(output, JSON.stringify({ config, ticks, rows, parents }, null, 1) + "\n");
console.log("Checked", rows.length, "states,", parents.length, "forward outputs,", ticks, "simulation ticks.");
