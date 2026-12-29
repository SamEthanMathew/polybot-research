// Offline audit of the Direction A recordings. Run from repository root with Node 24.
// node tools/polysim/acg_audit.mjs [report.json]
// No assets or player data leave the machine. Only hashes, counts, search run IDs
// and checkpoint frames for the base and search methods enter the report.
import assert from "node:assert/strict";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { isMainThread, parentPort, Worker, workerData } from "node:worker_threads";
import { loadMessage, loadSim } from "./polysim.mjs";
import { fromRecording, runToFinish } from "./transcript.mjs";
import { gameHashes } from "./provenance.mjs";

const cache = ".cache/polytrack/0.6.3";
const read = path => JSON.parse(readFileSync(path, "utf8"));
const seeds = [2, 3, 4, 5, 6];
const version = "439b8e2900706a1cf65c934ca7898828f819648d";
const benchmark = ["summer-5", "winter-3", "winter-5", "desert-1", "summer-7"];
const tracks = ["summer", "winter", "desert"].flatMap(
  season => Array.from({length: season === "summer" ? 7 : 5}, (_, i) => season + "-" + (i + 1)));

function searchFiles(name) {
  if (!benchmark.includes(name)) return [];
  const paths = [];
  function group(root, arms, ids = seeds) {
    for (const arm of arms) for (const seed of ids) paths.push(root + "/" + arm + "-seed" + seed + ".json");
  }
  if (name === "summer-5") {
    group("summer-5/phase3/study", ["m1-c128", "a0"]);
    group("summer-5/phase4/p4b", ["m1"], [8,9,10,11,12]);
    group("summer-5/seeds10", ["a0"], [8,9,10,11,12]);
    group("s1/bench/summer-5", ["m1"]);
  } else group("multitrack/" + name, ["m1", "a0"]);
  group("s1/bench/" + name, ["g1-pulse", "g1-random"]);
  group("s2/bench/" + name, ["g1-pulse-ss"]);
  group("mech/bench/" + name, ["g1-pulse", "g1-colored", "g1-keymix", "g1-solid", "g1-pulse-ss", "g1-pulse-tube"],
    [7,8,9,10,11]);
  if (name === "summer-5" || name === "winter-3") group("mech/replicate/" + name, ["g1-pulse"]);
  return paths.sort();
}

async function audit(name) {
  const hashes = gameHashes(cache, name);
  const sim = await loadSim(cache);
  sim.init(loadMessage(join(cache, "init.json")));
  const track = loadMessage(join(cache, "tracks", name + ".json"));
  function verify(recording, expected) {
    const keys = fromRecording(sim, recording, expected, 0);
    const car = sim.createCar(track);
    // A new car, no snapshots, then an independent call through the game's own Verify.
    const r = runToFinish(sim, car, keys, expected + 1);
    sim.deleteCar(car);
    assert.equal(r.finished, true, name);
    assert.equal(r.frames, expected, name);
    assert.equal(sim.verify(track, recording, expected), true, name);
    return {frames: r.frames, crossings: r.checkpoints.filter(f => f < r.frames)};
  }
  const human = [];
  if (name === "summer-5") {
    const entries = read("runs/leaderboard/summer-5-top50.json").entries;
    for (const e of entries) {
      const replay = verify(e.recording, e.frames);
      human.push(e.position === 1 ? replay : {frames: replay.frames});
    }
    assert.equal(human.length, 50);
    assert.equal(human[0].frames, 49815);
  }
  const data = read("runs/tas/" + name + ".json");
  assert.equal(data.source_commit, version);
  const tas = data.entries.map(e => verify(e.recording, e.frames));
  const finals = {};
  for (const path of searchFiles(name)) {
    const r = read("runs/research/" + path);
    if (r.provenance) {
      assert.deepEqual(r.provenance.game_files, hashes.game_files, path);
      assert.deepEqual(r.provenance.track, hashes.track, path);
    }
    assert(r.final_verification.ok && r.final_verification.game_verify, path);
    assert.equal(r.final_verification.replay_frames, r.final_frames, path);
    assert.equal(r.base_frames, path.startsWith("summer-5/") ? human[0].frames : tas.at(-1).frames, path);
    finals[path] = verify(r.final_recording, r.final_frames);
    assert.equal(finals[path].crossings.length, tas[0].crossings.length, path);
  }
  return {sha256: hashes.track.sha256, engine: hashes.game_files, human, tas, finals};
}

if (!isMainThread) {
  parentPort.postMessage(await audit(workerData));
} else {
  const out = process.argv[2] ?? "runs/research/acg2027/replay.json";
  const remaining = [...benchmark, ...tracks.filter(t => !benchmark.includes(t))];
  const results = new Map();
  // A separate simulator isolate per track, with at most four active at once.
  const run = async () => {
    while (remaining.length) {
      const name = remaining.shift();
      const data = await new Promise((resolve,reject) => {
        const worker = new Worker(new URL(import.meta.url), {workerData: name});
        worker.once("message", resolve);
        worker.once("error", reject);
        worker.once("exit", code => { if (code) reject(new Error(name + " exited " + code)); });
      });
      console.log(name, data.human.length, data.tas.length, Object.keys(data.finals).length);
      results.set(name, data);
    }
  };
  await Promise.all(Array.from({length: 4}, run));
  const engine = results.get("summer-5").engine;
  const report = {node: process.version, game: "0.6.3", engine, tas_commit: version, tracks: {}};
  for (const name of tracks) {
    const {engine: hashes, ...data} = results.get(name);
    assert.deepEqual(engine, hashes);
    report.tracks[name] = data;
  }
  assert.equal(Object.values(report.tracks).flatMap(t => t.tas).length, 37);
  assert.equal(Object.values(report.tracks).flatMap(t => Object.keys(t.finals)).length, 300);
  mkdirSync(dirname(out), {recursive: true});
  writeFileSync(out, JSON.stringify(report, null, 1) + "\n");
  console.log("Passed 50 human, 37 public TAS and 300 search replays from frame zero plus offline game Verify.");
}
