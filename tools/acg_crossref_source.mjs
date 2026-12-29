// Forced-prefix source feasibility; offline. Generate stdout contains private recordings.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { check, meter, sha } from "./polysim/acg_penalty.mjs";
import { decisionBound, forcedPrefix } from "./acg_crossref_source_core.mjs";
import { skipDecisions } from "./acg_independent_recovery.mjs";
import { rng } from "./polysim/edits.mjs";
import { proposalFor } from "./polysim/mechanism.mjs";
import { loadMessage, loadSim } from "./polysim/polysim.mjs";
import { gameHashes } from "./polysim/provenance.mjs";
import { alignedReplay, drive, referenceTrace } from "./polysim/repair.mjs";
import { endScore, G1_PARAMS, selectBeam } from "./polysim/search_g1.mjs";
import { fromRecording } from "./polysim/transcript.mjs";

const CAP = 12_000_000, MAX_FRAMES = 60_000;
const streams = { "desert-3": 720_000_000, "winter-1": 720_001_000 };
const [mode, name] = process.argv.slice(2);
assert(["generate", "verify"].includes(mode) && Object.hasOwn(streams, name));
const read = p => JSON.parse(readFileSync(p, "utf8"));
const meta = read("results/research/acg-audit/replay.json");
const cache = `.cache/polytrack/${meta.game}`;
assert.equal(meta.game, "0.6.3");
assert.equal(process.version, meta.node);
const hashes = gameHashes(cache, name);
assert.deepEqual(hashes.game_files, meta.engine);
assert.equal(hashes.track.sha256, meta.tracks[name].sha256);
const tas = read(`runs/tas/${name}.json`);
assert.equal(tas.source_commit, meta.tas_commit);
assert.deepEqual(tas.entries.map(e => e.frames), meta.tracks[name].tas.map(e => e.frames));
const sim = await loadSim(cache);
sim.init(loadMessage(join(cache, "init.json")));
const track = loadMessage(join(cache, "tracks", `${name}.json`));
const entries = tas.entries.map(e => ({ frames: e.frames,
  keys: fromRecording(sim, e.recording, e.frames, MAX_FRAMES - e.frames) }));
const source = entries[0];

if (mode === "verify") {
  const row = read(0);
  assert(row.finish_ms > 3_000 && row.finish_ms <= source.frames + 2_000);
  const keys = fromRecording(sim, row.recording, row.finish_ms, 0);
  assert.equal(check(sim, track, keys, row.finish_ms).input_sha256, row.input_sha256);
  const same = entries.map(e => sha(keys.subarray(0, 3000)) === sha(e.keys.subarray(0, 3000)));
  assert.equal(sha(keys.subarray(0, 3000)), row.prefix_sha256);
  assert.deepEqual(same, row.equal_source_prefixes);
  console.log(JSON.stringify({fresh_process_verified:true, input_sha256:row.input_sha256,
    prefix_sha256:row.prefix_sha256, equal_source_prefixes:same}));
} else {
  const sourceCheck = check(sim, track, source.keys, source.frames);
  const cpu = process.cpuUsage(), started = performance.now();
  const counted = meter(sim);
  const counter = {
    get ticks() { return counted.ticks; },
    createCar: counted.createCar, deleteCar: counted.deleteCar,
    snapshot: counted.snapshot, restore: counted.restore,
    step(car, controls) {
      if (counted.ticks >= CAP) throw new Error("hard simulator-step cap exceeded");
      return counted.step(car, controls);
    },
  };
  const ref = referenceTrace(counter, track, source.keys, source.frames);
  const forced = forcedPrefix(source.keys);
  assert.equal([...forced.subarray(500, 520)].filter((v, i) => v !== source.keys[500 + i]).length, 20);
  const applied = source.keys.slice();
  const car = counter.createCar(track);
  drive(counter, car, f => forced[f], applied, 1000);
  assert.equal(car.frames, 1000);
  assert(!car.hasFinished);
  assert.equal(sha(applied.subarray(0, 1000)), sha(forced.subarray(0, 1000)));
  const generator = rng(streams[name]), propose = proposalFor("pulse");
  let draws = 0;
  const random = () => { draws++; return generator(); };
  skipDecisions(propose, random, source.keys, 1000);
  const atRelease = draws, limit = source.frames + 2_000;
  const path = [], scratch = source.keys.slice(), point = new Float64Array(3);
  let censored = false;
  while (car.frames < limit && !car.hasFinished) {
    const a = car.frames, b = Math.min(limit, a + 1000), end = Math.min(limit, b + 3000);
    const bound = decisionBound(a, limit);
    if (counter.ticks + bound > CAP) { censored = true; break; }
    const startTicks = counter.ticks, save = counter.snapshot(car), pool = [];
    for (let i = 0; i <= 128; i++) {
      counter.restore(save, car);
      scratch.set(applied);
      const follow = alignedReplay(ref);
      let keys;
      if (i === 0) {
        drive(counter, car, follow, scratch, end);
        keys = scratch.slice(a, b);
        applied.set(keys, a);
      } else {
        propose(random, scratch, a, b);
        keys = scratch.slice(a, b);
        drive(counter, car, (f, state) => f < b ? keys[f - a] : follow(f, state), scratch, end);
      }
      pool.push({parent:0, index:i, score:endScore(car, ref, end, G1_PARAMS, point), keys});
    }
    const chosen = selectBeam(pool, 1)[0];
    counter.restore(save, car);
    if (chosen) drive(counter, car, f => chosen.keys[f - a], applied, b);
    path.push({a, steps:counter.ticks - startTicks, draws, index:chosen?.index ?? -1});
    assert(path.at(-1).steps <= bound);
    if (!chosen) break;
  }
  const finish = car.hasFinished ? car.frames : null, endFrame = car.frames;
  const terminal = finish !== null ? "finish" : censored ? "budget" :
    path.at(-1)?.index === -1 ? "no_candidate" : "limit";
  counter.deleteCar(car);
  const cost = process.cpuUsage(cpu);
  const row = {track:name, stream:streams[name], base_ms:source.frames, source_sha256:sourceCheck.input_sha256,
    prefix_ticks:1000, forced_changed_ticks:20, forced_prefix_sha256:sha(forced.subarray(0, 1000)),
    terminal, finish_ms:finish, end_frame:endFrame, cap:CAP, ticks:counter.ticks,
    draws_at_release:atRelease, path, cpu_us:cost.user + cost.system, wall_ms:Math.round(performance.now()-started),
    verified:null, input_sha256:null, prefix_sha256:null, equal_source_prefixes:null, first_changed:null};
  assert.equal(counter.ticks, source.frames + 1000 + path.reduce((n, x) => n + x.steps, 0));
  if (finish !== null) {
    assert(finish > 3000 && finish <= limit);
    assert.equal(sha(applied.subarray(0, 1000)), row.forced_prefix_sha256);
    const validated = check(sim, track, applied, finish);
    const same = entries.map(e => sha(applied.subarray(0, 3000)) === sha(e.keys.subarray(0, 3000)));
    const first = applied.findIndex((v, i) => i < finish && v !== source.keys[i]);
    assert.equal(first, 500);
    Object.assign(row, validated, {verified:true, prefix_sha256:sha(applied.subarray(0, 3000)),
      equal_source_prefixes:same, first_changed:first});
  }
  console.log(JSON.stringify(row));
}
