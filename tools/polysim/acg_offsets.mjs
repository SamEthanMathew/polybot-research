// Bounded timing sensitivity on recorded prefixes. See docs/paper/acg2027/offset-plan.md.
// node tools/polysim/acg_offsets.mjs [results.json] from the repository root.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { isMainThread, parentPort, Worker } from "node:worker_threads";
import { loadMessage, loadSim } from "./polysim.mjs";
import { gameHashes } from "./provenance.mjs";
import { stateCheckpoint } from "./repair.mjs";
import { CONTROLS, fromRecording, verifyTranscript } from "./transcript.mjs";

const hash = bytes => createHash("sha256").update(bytes).digest("hex");
const read = file => JSON.parse(readFileSync(file, "utf8"));
const input = "results/research/acg-audit/suffix_unpruned.json";
const report = read(input);
const audit = read("results/research/acg-audit/replay.json");
const cache = ".cache/polytrack/" + audit.game;
const radius = 200;
const config = {radius, slack: 2000, plan: hash(readFileSync("docs/paper/acg2027/offset-plan.md")),
  program: hash(readFileSync(fileURLToPath(import.meta.url))), input: hash(readFileSync(input)),
  game: audit.game, node: process.version};
assert.equal(config.node, audit.node);
assert.equal(report.checkpointPruning, false);

function cases() {
  const unique = new Map();
  for (const r of report.rows) {
    if (r.cut !== "checkpoint" || (r.id !== "base" && (!r.changed || r.final >= r.base))) continue;
    const key = [r.track, r.start, r.at, r.prefixSHA256].join(".");
    if (!unique.has(key)) unique.set(key, {key, ...r});
    assert.equal(unique.get(key).fixed, r.fixed);
  }
  assert.equal(unique.size, 173);
  return Array.from(unique.values()).sort((a,b) => b.base - b.at - (a.base - a.at));
}

async function simulate() {
  const sim = await loadSim(cache);
  sim.init(loadMessage(join(cache, "init.json")));
  const bases = new Map();
  parentPort.on("message", r => {
    if (r === null) return parentPort.close();
    const source = r.track + "/" + r.start;
    if (!bases.has(source)) {
      const hashes = gameHashes(cache, r.track);
      assert.deepEqual(hashes.game_files, audit.engine);
      assert.equal(hashes.track.sha256, audit.tracks[r.track].sha256);
      const lap = r.start === "human" ?
        read("runs/leaderboard/summer-5-top50.json").entries.find(e => e.position === 1) :
        read("runs/tas/" + r.track + ".json").entries.at(-1);
      assert.equal(lap.frames, r.base);
      const keys = fromRecording(sim, lap.recording, r.base, 0);
      const track = loadMessage(join(cache, "tracks", r.track + ".json"));
      bases.set(source, {keys, track});
    }
    const {keys, track} = bases.get(source);
    const original = r.id === "base" ? keys :
      fromRecording(sim, read("runs/research/" + r.id).final_recording, r.final, 0);
    assert.equal(hash(original.subarray(0, r.at)), r.prefixSHA256);
    assert(Math.abs(r.at - r.resume) <= radius);
    const car = sim.createCar(track);
    for (let t = 0; t < r.at; t++) sim.step(car, CONTROLS[original[t]]);
    assert.equal(stateCheckpoint(car.state), r.checkpoint);
    const save = sim.snapshot(car);
    for (let t = r.at; t < r.final; t++) sim.step(car, CONTROLS[original[t]]);
    assert(car.hasFinished && car.frames === r.final);
    const times = [];
    const limit = r.base + config.slack;
    let ticks = 0;
    for (let delta = -radius; delta <= radius; delta++) {
      sim.restore(save, car);
      const shift = r.resume + delta - r.at;
      assert(r.at + shift >= 0);
      while (car.frames < limit && !car.hasFinished) {
        const f = Math.min(car.frames + shift, r.base - 1);
        sim.step(car, CONTROLS[keys[f]]);
      }
      ticks += car.frames - r.at;
      times.push(car.hasFinished ? car.frames : null);
    }
    sim.deleteCar(car);
    assert.equal(times.length, 401);
    assert.equal(times[radius], r.fixed);
    // Rebuild all successful inputs, always rechecking outside the saved state.
    for (let i = 0; i < times.length; i++) {
      if (times[i] === null) continue;
      const applied = new Uint8Array(times[i]);
      applied.set(original.subarray(0, r.at));
      for (let j = r.at; j < times[i]; j++)
        applied[j] = keys[Math.min(r.base - 1, r.resume + (i - radius) + j - r.at)];
      assert.equal(verifyTranscript(sim, track, applied, times[i]).ok, true, r.key + " offset " + (i - radius));
    }
    parentPort.postMessage({key: r.key, ticks, times});
  });
}

if (!isMainThread) {
  await simulate();
} else {
  const out = process.argv[2] ?? "results/research/acg-audit/offsets.json";
  const scratch = "runs/research/acg2027/offsets/" + hash(JSON.stringify(config));
  mkdirSync(scratch, {recursive: true});
  const all = cases();
  const queue = [];
  const done = new Map();
  const path = key => join(scratch, key + ".json");
  for (const r of all) {
    if (existsSync(path(r.key))) done.set(r.key, read(path(r.key)));
    else queue.push(r);
  }
  const started = performance.now();
  function processQueue() {
    return new Promise((resolve, reject) => {
      const worker = new Worker(new URL(import.meta.url));
      const assign = () => worker.postMessage(queue.shift() ?? null);
      worker.once("error", reject);
      worker.once("exit", code => code ? reject(new Error("Worker exit " + code)) : resolve());
      worker.on("message", row => {
        const file = path(row.key);
        writeFileSync(file + ".tmp", JSON.stringify(row));
        renameSync(file + ".tmp", file);
        done.set(row.key, row);
        if (done.size === 1 || done.size % 10 === 0)
          console.log(done.size + "/" + all.length + " prefixes after " +
            Math.round((performance.now() - started) / 1000) + "s");
        assign();
      });
      assign();
    });
  }
  await Promise.all(Array.from({length: Math.min(queue.length, 4)}, processQueue));
  assert.equal(done.size, all.length);
  const results = all.map(r => {
    const row = done.get(r.key);
    assert.equal(row.key, r.key);
    assert.equal(row.times.length, 401);
    assert.equal(row.times[radius], r.fixed);
    return row;
  });
  mkdirSync(dirname(out), {recursive: true});
  writeFileSync(out, JSON.stringify({config, results}) + "\n");
  console.log("Verified all finishing offsets. Recorded " + results.length + " distinct prefixes.");
}
