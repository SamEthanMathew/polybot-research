// Fixed-prefix interventions defined in docs/paper/acg2027/suffix-plan.md.
// Run at the repo root after acg_audit.mjs. Uses no network, optimiser or snapshots.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { isMainThread, parentPort, Worker, workerData } from "node:worker_threads";
import { loadMessage, loadSim } from "./polysim.mjs";
import { fromRecording, toRecording } from "./transcript.mjs";
import { alignedReplay, drive, referenceTrace } from "./repair.mjs";
import { gameHashes } from "./provenance.mjs";

const read = file => JSON.parse(readFileSync(file, "utf8"));
const hash = bytes => createHash("sha256").update(bytes).digest("hex");
const path = "runs/research/acg2027/replay.json";
const audit = read(path);
const cache = ".cache/polytrack/" + audit.game;
const slack = 2000;
const planHash = hash(readFileSync("docs/paper/acg2027/suffix-plan.md"));
// The sensitivity run changes only the stopping rule. The original protocol
// remains the default and its results are kept separately.
const noIntermediateCutoff = !isMainThread ? workerData.unpruned : process.argv.includes("--unpruned");

async function assess(name) {
  const data = audit.tracks[name];
  const hashes = gameHashes(cache, name);
  assert.deepEqual(audit.engine, hashes.game_files);
  assert.equal(hashes.track.sha256, data.sha256);
  assert.equal(process.version, audit.node);
  const sim = await loadSim(cache);
  sim.init(loadMessage(join(cache, "init.json")));
  const track = loadMessage(join(cache, "tracks", name + ".json"));
  const rows = [];
  const tas = read("runs/tas/" + name + ".json").entries.at(-1);
  const bases = [{kind: "tas", lap: tas, ...data.tas.at(-1)}];
  if (data.human.length) bases.push({kind: "human", ...data.human[0],
    lap: read("runs/leaderboard/summer-5-top50.json").entries.find(e => e.position === 1)});
  for (const {kind, lap, frames: base, crossings} of bases) {
    assert.equal(base, lap.frames);
    const keys = fromRecording(sim, lap.recording, base, slack);
    const ref = referenceTrace(sim, track, keys, base);
    assert.deepEqual(ref.crossings.filter(t => t < base), crossings);
    const cpLimit = noIntermediateCutoff ? null : crossings.map(t => t + slack);
    const cp = crossings.reduce((best, t, i) =>
      Math.abs(2 * t - base) < Math.abs(2 * crossings[best] - base) ? i : best, 0);
    const limit = base + slack;

    function evaluate(id, final, input, finalCrossings) {
      const mid = Math.floor(base / 2);
      assert(final > mid);
      const firstChange = input.subarray(0, final).findIndex((k, t) => keys[t] !== k);
      for (const cut of ["half", "checkpoint"]) {
        const at = cut === "half" ? mid : finalCrossings[cp];
        const resume = cut === "half" ? mid : crossings[cp];
        const bytes = input.subarray(0, at);
        assert(at > 0 && at < final);
        const result = {track: name, start: kind, id, cut, base, final, firstChange,
          changed: firstChange >= 0 && firstChange < at, at, resume,
          checkpoint: cp + 1, lead: crossings[cp] - finalCrossings[cp], prefixSHA256: hash(bytes)};
        const run = (policy, self = false) => {
          const car = sim.createCar(track);
          const applied = new Uint8Array(limit);
          const outcome = drive(sim, car, (t, state) => t < at ? input[t] : policy(t, state),
            applied, limit, cpLimit);
          sim.deleteCar(car);
          assert.deepEqual(applied.subarray(0, at), bytes);
          if (self) {
            assert(outcome.finished, id);
            assert.equal(outcome.frames, final);
            assert.deepEqual(applied.subarray(0, final), input.subarray(0, final));
          }
          if (!outcome.finished) return null;
          const record = toRecording(sim, applied, outcome.frames);
          assert.equal(sim.verify(track, record, outcome.frames), true, id);
          return outcome.frames;
        };
        result.self = run(t => input[t], true);
        result.fixed = run(t => keys[Math.min(base - 1, t + resume - at)]);
        result.aligned = run(alignedReplay(ref));
        if (id === "base") assert.equal(result.fixed, base);
        rows.push(result);
      }
    }
    evaluate("base", base, keys, crossings);
    for (const [id, output] of Object.entries(data.finals)) {
      if ((kind === "human") !== id.startsWith("summer-5/")) continue;
      const r = read("runs/research/" + id);
      assert.equal(r.base_frames, base);
      assert.equal(r.final_frames, output.frames);
      const input = fromRecording(sim, r.final_recording, output.frames, 0);
      evaluate(id, output.frames, input, output.crossings);
    }
  }
  return rows;
}

if (!isMainThread) {
  parentPort.postMessage(await assess(workerData.name));
} else {
  const out = process.argv.slice(2).find(s => !s.startsWith("--")) ??
    ("results/research/acg-audit/suffix" + (noIntermediateCutoff ? "_unpruned" : "") + ".json");
  const names = Object.keys(audit.tracks).filter(t => Object.keys(audit.tracks[t].finals).length);
  const queue = [...names];
  const results = new Map();
  const worker = async () => {
    while (queue.length) {
      const name = queue.shift();
      const rows = await new Promise((resolve, reject) => {
        const w = new Worker(new URL(import.meta.url), {workerData: {name, unpruned: noIntermediateCutoff}});
        w.once("message", resolve);
        w.once("error", reject);
        w.once("exit", code => { if (code) reject(new Error(name + " exited " + code)); });
      });
      console.log(name, rows.length, "cut pairs checked");
      results.set(name, rows);
    }
  };
  await Promise.all(Array.from({length: 4}, worker));
  const rows = names.flatMap(name => results.get(name));
  assert.equal(rows.length, 612);
  mkdirSync(dirname(out), {recursive: true});
  const result = {node: process.version, game: audit.game, slack, planHash, rows};
  if (noIntermediateCutoff) result.checkpointPruning = false;
  writeFileSync(out, JSON.stringify(result, null, 1) + "\n");
  console.log(rows.filter(r => r.id === "base" && r.aligned !== r.base).length, "base alignment deviations");
  console.log("All retained originals reproduced. All finishes passed offline Verify.");
}
