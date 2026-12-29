// Adaptive paired-feasibility pilot; derived from the sealed first-sweep observer.
// See docs/research/acg-followup/independent/paired-feasibility-plan.md.
// The planner is unchanged. Score only the pools the selected path actually visits.
// Stdout includes private controls for a second, independent check. Never distribute.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { rng } from "./polysim/edits.mjs";
import { proposalFor } from "./polysim/mechanism.mjs";
import { loadMessage, loadSim } from "./polysim/polysim.mjs";
import { gameHashes } from "./polysim/provenance.mjs";
import { alignIndex, referenceTrace, stateHeading, statePosition, stateSpeed } from "./polysim/repair.mjs";
import { SafeSet, SAFESET_PARAMS, safeSetScore } from "./polysim/safeset.mjs";
import { beamSweep, endScore, G1_PARAMS as g } from "./polysim/search_g1.mjs";
import { fromRecording, verifyTranscript } from "./polysim/transcript.mjs";

const read = f => JSON.parse(readFileSync(f, "utf8"));
export const development = ["desert-1", "summer-5", "summer-7", "winter-3", "winter-5"];
export const transfer = ["desert-2", "desert-3", "desert-4", "desert-5", "summer-1", "summer-2",
  "summer-3", "summer-6", "winter-1", "winter-2", "winter-4"];
export const sha = a => createHash("sha256").update(a).digest("hex");
export async function environment(name) {
  assert(["desert-3", "winter-1"].includes(name));
  const meta = read("results/research/acg-audit/replay.json");
  const cache = ".cache/polytrack/" + meta.game;
  const hashes = gameHashes(cache, name);
  assert.deepEqual(meta.engine, hashes.game_files);
  assert.equal(meta.tracks[name].sha256, hashes.track.sha256);
  assert.equal(meta.node, process.version);
  const report = read("results/research/acg-followup/independent/source-generation.json");
  assert(report.completed);
  const selected = report.rows.find(x => x.track === name);
  assert(selected && selected.verified && selected.fresh_process_verified);
  const strict = read(`results/research/acg-followup/independent/crossing-audit-${name}.json`);
  assert.deepEqual(strict.strict_violations, []);
  const lap = read(`runs/research/acg-followup/independent/source-generation/${name}.json`);
  assert.equal(lap.finish_ms, selected.finish_ms);
  assert.equal(lap.input_sha256, selected.input_sha256);
  const sim = await loadSim(cache);
  sim.init(loadMessage(join(cache, "init.json")));
  const track = loadMessage(join(cache, "tracks", name + ".json"));
  const keys = fromRecording(sim, lap.recording, lap.finish_ms, 60000 - lap.finish_ms);
  assert.equal(sha(keys.subarray(0, lap.finish_ms)), lap.input_sha256);
  return { sim, track, keys, frames: lap.finish_ms, name };
}

export function meter(sim) {
  let ticks = 0;
  return {
    get ticks() { return ticks; },
    createCar: sim.createCar.bind(sim), deleteCar: sim.deleteCar.bind(sim),
    snapshot: sim.snapshot.bind(sim), restore: sim.restore.bind(sim),
    step(car, controls) { ticks++; return sim.step(car, controls); },
  };
}
export function config(ref) {
  return { beam: 1, candidates: 128, segment: g.segment, horizon: g.horizon, opts: g,
    propose: proposalFor("pulse"), limit: ref.frames + 300, cpLimits: ref.crossings.map(t => t + 2000) };
}

// Order matters. Never compute a relaxed score by subtracting terms from a rounded sum.
// Scores are Standard, Relaxed, drop only distance, drop only heading, gate hit.
export function terms(lag, dist, speedDeficit, angle) {
  const speed = g.speedPenaltyMs * Math.max(0, speedDeficit);
  const heading = g.headingPenaltyMs * angle;
  const line = lag + g.metrePenaltyMs * dist + speed;
  const standard = line + heading;
  if (dist <= 2 && angle <= 30) return [standard, lag + speed, lag + speed + heading, line, true];
  return [standard, standard, standard, standard, false];
}
export function values(car, ref, end, p) {
  if (car.hasFinished || !car.state || car.frames < end) {
    const a = endScore(car, ref, end, g, p);
    return [a, a, a, a, false];
  }
  const t = car.frames - 1;
  const { j, dist } = alignIndex(ref, statePosition(car.state, p), t, 4000);
  const theta = Math.abs(((stateHeading(car.state) - ref.heading[j] + 540) % 360) - 180);
  return terms(t - j, dist, ref.speed[j] - stateSpeed(car.state), theta);
}

// Width one has no diversity filter. Keep the first finite minimum, as selectBeam does.
export function winner(rows, column) {
  let best = Infinity, index = -1;
  for (let i = 0; i < rows.length; i++) {
    const x = rows[i][column];
    if (Number.isFinite(x) && x < best) { best = x; index = i; }
  }
  return index;
}
export function same(keys, i, j) {
  return i === j || (i >= 0 && j >= 0 && Buffer.compare(keys[i], keys[j]) === 0);
}

function observer(ref, arm, drawCount) {
  const safe = new SafeSet(SAFESET_PARAMS);
  safe.addLap(ref, "initial");
  const pulse = proposalFor("pulse");
  const decisions = [], hash = createHash("sha256");
  let keys = [], scores = [], first = null, through = null;
  function propose(random, scratch, start, stop) {
    assert.equal(start, decisions.length * g.segment);
    // The first edit receives a copy of the unedited segment stored by beamSweep.
    if (keys.length === 0) keys.push(scratch.slice(start, stop));
    assert.equal(keys.length, scores.length);
    pulse(random, scratch, start, stop);
    keys.push(scratch.slice(start, stop));
  }
  function score(car, end, p) {
    const v = values(car, ref, end, p);
    const standard = endScore(car, ref, end, g, p);
    assert.equal(v[0], standard);
    const single = safeSetScore(car, ref, end, g, p, safe, () => standard);
    const active = arm === "standard" || (arm === "once" && first !== null) ? v[0] : v[1];
    scores.push([...v, single]);
    hash.update(JSON.stringify([car.frames, car.hasFinished, end, v, single]));
    if (car.state) hash.update(new Uint8Array(car.state));
    if (scores.length === 129) {
      assert.equal(keys.length, 129);
      for (const k of keys) hash.update(k);
      const [a, b, c, d, e] = [0, 1, 5, 2, 3].map(i => winner(scores, i));
      const decision = {
        s: decisions.length * g.segment, draws: drawCount(), gated: scores.filter(v => v[4]).length,
        winners: [a, b, c, d, e],
        // Representatives encode exact equivalence of the five winners' segment bytes.
        choices: [a, b, c, d, e].map(i => i < 0 ? -1 : keys.findIndex((_, j) => same(keys, i, j))),
      };
      decisions.push(decision);
      hash.update(JSON.stringify(decision));
      if (first === null && !same(keys, a, b)) {
        first = decision.s;
        through = hash.copy().digest("hex");
      }
      keys = [];
      scores = [];
    }
    return active;
  }
  function finish() {
    assert.equal(keys.length + scores.length, 0);
    const full = hash.digest("hex");
    return { decisions, first_split: first, prefix_sha256: through ?? full, path_sha256: full };
  }
  return { propose, score, finish };
}

export function check(sim, track, keys, frames) {
  const v = verifyTranscript(sim, track, keys, frames);
  assert.equal(v.ok, true, "transcript or game verification failed");
  const digest = sha(keys.subarray(0, frames));
  assert.equal(sha(fromRecording(sim, v.recording, frames, 0)), digest);
  return { recording: v.recording, input_sha256: digest };
}

function run(env, seed, worker, scheme) {
  const { name, sim, track, keys, frames } = env;
  const stream = 1000 * seed + worker, random = rng(stream);
  const start = performance.now(), cpu = process.cpuUsage();
  const counter = meter(sim);
  const ref = referenceTrace(counter, track, keys.slice(), frames);
  let ticks = frames, draws = 0;
  const obs = observer(ref, scheme, () => draws);
  const result = beamSweep(counter, track, ref, () => { draws++; return random(); },
    { ...config(ref), propose: obs.propose, score: obs.score, onTicks: n => { ticks += n; } });
  assert.equal(ticks, counter.ticks);
  const cost = process.cpuUsage(cpu);
  const row = { track: name, seed, worker, stream, scheme, base_ms: frames, finish_ms: null,
    first_changed: null, n_changed: null, ticks, cpu_us: cost.user + cost.system,
    wall_ms: Math.round(performance.now() - start), verified: null, ...obs.finish() };
  if (result) {
    const output = check(sim, track, result.keys, result.frames);
    Object.assign(row, output, { verified: true, finish_ms: result.frames, first_changed: -1, n_changed: 0 });
    for (let i = 0; i < result.frames; i++) {
      if (keys[i] === result.keys[i]) continue;
      if (row.first_changed < 0) row.first_changed = i;
      row.n_changed++;
    }
  }
  return row;
}

export async function recheck(name, rows) {
  const { sim, track } = await environment(name);
  const hashes = [];
  for (const { recording, finish_ms, input_sha256 } of rows) {
    const keys = fromRecording(sim, recording, finish_ms, 0);
    assert.equal(check(sim, track, keys, finish_ms).input_sha256, input_sha256);
    hashes.push(input_sha256);
  }
  return hashes;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [mode, name, arm] = process.argv.slice(2);
  assert(["desert-3", "winter-1"].includes(name));
  if (mode === "verify") {
    console.log(JSON.stringify(await recheck(name, read(0))));
  } else {
    assert.equal(mode, "arm");
    assert(["standard", "once"].includes(arm));
    const seed = name === "desert-3" ? 510000 : 510001;
    console.log(JSON.stringify(run(await environment(name), seed, 0, arm)));
  }
}
