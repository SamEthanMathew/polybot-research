// Check every result in the exploration of timing offsets, including nonfinishes.
// One isolate per prefix. No snapshots, leaderboard access, or new optimization.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {existsSync, mkdirSync, readFileSync, renameSync, writeFileSync} from "node:fs";
import {isMainThread, parentPort, Worker, workerData} from "node:worker_threads";
import {loadMessage, loadSim} from "./polysim.mjs";
import {gameHashes} from "./provenance.mjs";
import {fromRecording, runToFinish} from "./transcript.mjs";

const digest = bytes => createHash("sha256").update(bytes).digest("hex");
const read = name => JSON.parse(readFileSync(name, "utf8"));
const dir = "results/research/acg-audit/";
const info = read(dir + "replay.json");
const cache = ".cache/polytrack/" + info.game + "/";
const radius = 200, slack = 2000;
assert.equal(process.version, info.node);

async function replay(r) {
  const hashes = gameHashes(cache, r.track);
  assert.deepEqual(hashes.game_files, info.engine);
  assert.equal(hashes.track.sha256, info.tracks[r.track].sha256);
  const sim = await loadSim(cache);
  sim.init(loadMessage(cache + "init.json"));
  const track = loadMessage(cache + "tracks/" + r.track + ".json");
  const start = r.start === "human" ? read("runs/leaderboard/summer-5-top50.json").entries[0]
    : read("runs/tas/" + r.track + ".json").entries.at(-1);
  assert.equal(start.frames, r.base);
  const base = fromRecording(sim, start.recording, start.frames, 0);
  const first = r.id === "base" ? base :
    fromRecording(sim, read("runs/research/" + r.id).final_recording, r.final, 0);
  const prefix = first.slice(0, r.at);
  assert.equal(digest(prefix), r.prefixSHA256);
  const limit = r.base + slack;
  const full = new Uint8Array(limit);
  full.set(prefix);
  const times = [];
  let ticks = 0;
  // Construct each transcript before simulation. No offsets are applied by the driver.
  for (let from = r.resume - radius; from <= r.resume + radius; from++) {
    assert(from >= 0 && from < base.length);
    full.fill(base.at(-1), r.at);
    full.set(base.subarray(from), r.at);
    const car = sim.createCar(track);
    assert.equal(car.frames, 0);
    const result = runToFinish(sim, car, full, limit);
    sim.deleteCar(car);
    assert.equal(result.checkpoints[r.checkpoint - 1], r.at, r.key);
    assert.equal(result.frames, result.ticks);
    if (!result.finished) assert.equal(result.ticks, limit);
    ticks += result.ticks;
    times.push(result.finished ? result.frames : null);
  }
  return {key: r.key, times, ticks};
}

if (!isMainThread) {
  parentPort.postMessage(await replay(workerData));
} else {
  const jobs = Number(process.argv[2] || 5);
  assert(Number.isInteger(jobs) && jobs >= 1 && jobs <= 16);
  const inputs = read(dir + "suffix_unpruned.json");
  const config = {game: info.game, node: process.version, radius, slack, jobs,
    program: digest(readFileSync(new URL(import.meta.url))),
    plan: digest(readFileSync("docs/paper/acg2027/offset-replay-plan.md")),
    helpers: Object.fromEntries(["polysim", "transcript", "provenance"].map(name =>
      [name, digest(readFileSync(new URL(name + ".mjs", import.meta.url)))])),
    input: digest(readFileSync(dir + "suffix_unpruned.json"))};
  const scratch = "runs/research/acg2027/offset-replay/" + digest(JSON.stringify(config)) + "/";
  mkdirSync(scratch, {recursive: true});
  const selected = new Map();
  for (const r of inputs.rows) {
    if (r.cut !== "checkpoint") continue;
    if (r.id !== "base" && !(r.changed && r.base > r.final)) continue;
    const key = [r.track, r.start, r.at, r.prefixSHA256].join(".");
    // Keep the last representative for identical prefixes.
    selected.set(key, {...r, key});
  }
  assert.equal(selected.size, 173);
  const queue = [...selected.values()].sort((a, b) => b.base - a.base);
  const observed = new Map();
  const started = performance.now();
  async function run() {
    while (queue.length) {
      const r = queue.shift();
      const path = scratch + r.key + ".json";
      if (!existsSync(path)) {
        const data = await new Promise((resolve, reject) => {
          const worker = new Worker(new URL(import.meta.url), {workerData: r});
          let saved;
          worker.once("message", msg => { saved = msg; });
          worker.once("error", reject);
          worker.once("exit", code => code || !saved ? reject(new Error(r.key + " failed")) : resolve(saved));
        });
        writeFileSync(path + ".tmp", JSON.stringify(data));
        renameSync(path + ".tmp", path);
      }
      const row = read(path);
      assert.equal(row.key, r.key);
      assert.equal(row.times.length, 401);
      observed.set(r.key, row);
      if (observed.size === 1 || observed.size % 10 === 0)
        console.log(observed.size + "/173 prefixes after " + Math.round((performance.now() - started)/1000) + "s");
    }
  }
  await Promise.all(Array.from({length: jobs}, run));
  const results = [...observed.values()].sort((a, b) => a.key < b.key ? -1 : a.key > b.key ? 1 : 0);
  assert.equal(results.length, 173);
  // Save even if comparisons fail. The original time arrays are read only after full reconstruction.
  writeFileSync(dir + "offset_replay.json", JSON.stringify({config, results}) + "\n");
  const frozen = read(dir + "offsets.json");
  assert.equal(frozen.results.length, observed.size);
  for (const r of frozen.results) assert.deepEqual(observed.get(r.key).times, r.times, r.key);
  console.log("Full replay check matched all 69,373 offset outcomes.");
}
