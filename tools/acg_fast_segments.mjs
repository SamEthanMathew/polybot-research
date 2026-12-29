// Private stdin/stdout only. The guide loader and execution path are compared
// byte for byte with the two previously sealed workers in the accompanying test.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {join} from "node:path";
import {pathToFileURL} from "node:url";
import {fastestLap, validateInput as checkOriginal} from "./acg_fast_reference.mjs";
import {anchors, exposure, mix} from "./acg_segments.mjs";
import {order as guides, recommend} from "./acg_guide_choice.mjs";
import {check, config, meter, sha} from "./polysim/acg_penalty.mjs";
import {expired, skipDecisions, sweepFrom} from "./polysim/acg_release.mjs";
import {rng} from "./polysim/edits.mjs";
import {loadMessage, loadSim} from "./polysim/polysim.mjs";
import {gameHashes} from "./polysim/provenance.mjs";
import {drive, referenceTrace, stateCheckpoint, stateHeading, statePosition} from "./polysim/repair.mjs";
import {G1_PARAMS} from "./polysim/search_g1.mjs";
import {fromRecording} from "./polysim/transcript.mjs";

const arms = guides.slice(1);
const read = p => JSON.parse(readFileSync(p, "utf8"));
const h = 8000;

export function validateInput(task) {
  assert.deepEqual(Object.keys(task).sort(), ["b", "cap", "order", "pair", "receiver", "replicate", "stream", "track"]);
  const {order, pair} = task;
  assert(typeof order === "string" && order.length === 4 && /^[AB]{4}$/.test(order));
  assert(!anchors.includes(order));
  // Delegate track, cut, receiver, seed interval and cap checks to the
  // original point of entry. Only that input validator sees an OO label.
  checkOriginal({...task, event:"play", order:"OO"});
  for (const arm of arms) {
    const saved = pair[arm];
    assert.equal(saved.cap, task.cap);
    assert.equal(saved.stream, pair.standard.stream);
    assert.equal(saved.prefix_sha256, pair.standard.prefix_sha256);
    checkOriginal({event:"generate", track:task.track, replicate:task.replicate,
      arm, stream:saved.stream, cap:task.cap});
  }
}

async function environment(name) {
  const meta = read("results/research/acg-audit/replay.json");
  assert.equal(meta.game, "0.6.3");
  assert.equal(meta.node, process.version);
  const cache = join(".cache/polytrack", meta.game);
  const hashes = gameHashes(cache, name);
  assert.deepEqual(hashes.game_files, meta.engine);
  assert.equal(hashes.track.sha256, meta.tracks[name].sha256);
  const g = G1_PARAMS;
  assert.deepEqual([g.segment, g.horizon, g.metrePenaltyMs, g.speedPenaltyMs, g.headingPenaltyMs],
    [1000, 3000, 100, 20, 5]);
  const lap = fastestLap(read(join("runs/tas", name + ".json")), meta, name);
  const sim = await loadSim(cache);
  sim.init(loadMessage(join(cache, "init.json")));
  const track = loadMessage(join(cache, "tracks", name + ".json"));
  const keys = fromRecording(sim, lap.recording, lap.frames, 60000 - lap.frames);
  return {name, sim, track, keys, frames:lap.frames, crossings:meta.tracks[name].tas[0].crossings};
}

export function run(task, env) {
  validateInput(task);
  const {track:name, replicate, b, receiver, order, pair, stream, cap} = task;
  const {sim, track, keys:source, frames:T} = env;
  const stop = b+h, limit = T+300, lengths = {source:T}, tapes = {source};
  const sourceHash = sha(source.subarray(0,T));
  for (const label of arms) {
    const r = pair[label];
    assert(r.track === name && r.replicate === replicate && r.arm === label);
    assert(r.base_ms === T && r.first_split !== null && r.first_split + 1000 === b);
    assert(r.verified && r.finish_ms > stop && r.finish_ms <= limit);
    assert.equal(r.source_sha256,sourceHash);
    lengths[label] = r.finish_ms;
    tapes[label] = fromRecording(sim,r.recording,r.finish_ms,60000-r.finish_ms);
    assert.equal(sha(tapes[label].subarray(0,r.finish_ms)), r.input_sha256);
  }
  assert.notEqual(sha(tapes.standard.subarray(0,b)),sha(tapes.once.subarray(0,b)));
  const {assigned, info} = mix(tapes,receiver,order,b);
  const start = performance.now(), cpu = process.cpuUsage(), base = meter(sim);
  const counter = {
    get ticks() {return base.ticks;},
    createCar:base.createCar, deleteCar:base.deleteCar, snapshot:base.snapshot, restore:base.restore,
    step(car, controls) {
      if (base.ticks >= cap) throw Error("mixed playback step cap exceeded");
      return base.step(car, controls);
    },
  };
  const refs = {};
  for (const label of guides) refs[label] = referenceTrace(counter,track,tapes[label],lengths[label]);
  const referenceTicks = counter.ticks;
  assert.equal(referenceTicks,T+lengths.standard+lengths.once);
  const opts = config(refs.source);
  assert.equal(opts.limit,limit);
  assert.deepEqual(opts.cpLimits,refs.source.crossings.map(t=>t+2000));
  const reserve = referenceTicks + stop + Math.ceil((limit-stop)/1000)*517000;
  assert(reserve+T+3*limit <= cap);
  const applied = source.slice(), car = counter.createCar(track);
  drive(counter,car,f=>assigned[f],applied,stop,opts.cpLimits);
  const frame = car.frames, locked = car.hasFinished;
  const early = !locked && expired(car,opts.cpLimits), noSearch = early || locked;
  assert(frame >= b && frame <= stop && (noSearch || frame === stop));
  assert.deepEqual(applied.subarray(0,frame),assigned.subarray(0,frame));
  assert.deepEqual(applied.subarray(frame),source.subarray(frame));
  const handoff = {frame, checkpoint:stateCheckpoint(car.state), early, finished_during_playback:locked,
    input_sha256:sha(applied.subarray(0,frame)), state_sha256:sha(new Uint8Array(car.state)),
    position_sha256:sha(new Uint8Array(statePosition(car.state).buffer)), heading_deg:stateHeading(car.state)};
  const choice = recommend(car,refs,noSearch); // diagnostic only, no guide selection
  const actual = exposure(tapes,assigned,receiver,order,b,frame);
  const next = rng(stream);
  let draws = 0;
  const random = () => {++draws; return next();};
  skipDecisions(opts.propose,random,source,stop);
  const initial = draws;
  const path = noSearch ? [] : sweepFrom(counter,car,refs.source,applied,opts,random,()=>draws);
  assert(initial > 0 && draws < 100000);
  const endFrame = car.frames, finish = car.hasFinished ? endFrame : null;
  const terminal = early ? "deadline" : finish !== null ? "finish" : path.at(-1).index < 0 ? "no_candidate" : "limit";
  counter.deleteCar(car);
  assert.equal(counter.ticks,referenceTicks+frame+path.reduce((n,d)=>n+d.steps,0));
  assert(counter.ticks <= reserve);
  assert.deepEqual(applied.subarray(0,frame),assigned.subarray(0,frame));
  const elapsed = process.cpuUsage(cpu);
  const row = {track:name, replicate, b, h, receiver, order, mode:"mixed", guide:"source", stream,
    base_ms:T, reference_ticks:referenceTicks, guide_ms:T, guide_sha256:sourceHash, limit_ms:limit,
    guide_window_covers_final:true, checkpoint_limits:opts.cpLimits, ...info, ...actual, handoff, choice,
    lock_matches_guide:info.lock_sha256 === info.windows_sha256.source,
    prefix_through_handoff_matches_guide:noSearch ? null : handoff.input_sha256 === sha(source.subarray(0,stop)),
    draws:initial, path, terminal, cap, ticks:counter.ticks, end_frame:endFrame, cpu_us:elapsed.user+elapsed.system,
    wall_ms:Math.round(performance.now()-start), finish_ms:finish, verified:null, input_sha256:null};
  if (finish !== null) Object.assign(row,check(sim,track,applied,finish),{verified:true});
  return row;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try {
    const task = read(0);
    validateInput(task);
    process.stdout.write(JSON.stringify(run(task, await environment(task.track))) + "\n");
  } catch (error) {
    // Privately supplied JSON and byte arrays can appear in assertion messages.
    // Keep only the source locations needed to diagnose a technical stop.
    const lines = String(error.stack ?? "").split("\n").filter(x => /^    at .*\.mjs:\d+:\d+\)?$/.test(x));
    process.stderr.write("Fast four-block worker failed\n" + lines.join("\n") + "\n");
    process.exitCode = 1;
  }
}
