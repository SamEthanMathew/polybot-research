// One private stdin/stdout request per offline process. No acquisition on import.
// Adapted from acg_layout_generate, acg_pruning_verify, acg_layout_qualify
// and acg_blocks. The first imported lap is the only search guide.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {join} from "node:path";
import {pathToFileURL} from "node:url";
import {observer} from "./acg_crossref_pair_observer.mjs";
import {order as guides, recommend} from "./acg_guide_choice.mjs";
import {check, config, development, meter, sha, transfer} from "./polysim/acg_penalty.mjs";
import {expired, skipDecisions, sweepFrom} from "./polysim/acg_release.mjs";
import {rng} from "./polysim/edits.mjs";
import {loadMessage, loadSim} from "./polysim/polysim.mjs";
import {gameHashes} from "./polysim/provenance.mjs";
import {drive, referenceTrace, stateCheckpoint, stateHeading, statePosition} from "./polysim/repair.mjs";
import {beamSweep, G1_PARAMS} from "./polysim/search_g1.mjs";
import {fromRecording, tracePositions} from "./polysim/transcript.mjs";

const tracks = [...development, ...transfer.filter(t => t !== "desert-3" && t !== "winter-1")];
const arms = guides.slice(1);
const orders = ["OO", "OB", "BO", "BB"];
const block = 4000, h = 2 * block, cap = 27_000_000;
const read = p => JSON.parse(readFileSync(p, "utf8"));
const generationStream = s => Number.isSafeInteger(s) && s >= 882_000_000 && s < 883_000_000;
const playStream = s => Number.isSafeInteger(s) && s >= 883_000_000 && s < 884_000_000;

export function validateInput(task) {
  const {event} = task;
  const keys = fields => assert.deepEqual(Object.keys(task).sort(), ["event", ...fields].sort());
  const {track, replicate} = event === "verify" ? task.row : task;
  assert(tracks.includes(track));
  assert(Number.isSafeInteger(replicate) && replicate >= 0 && replicate < 8);
  switch (event) {
    case "generate":
      keys(["track", "replicate", "arm", "stream", "cap"]);
      assert(arms.includes(task.arm) && generationStream(task.stream));
      assert.equal(task.cap, cap);
      break;
    case "qualify":
      keys(["track", "replicate", "arms"]);
      assert.deepEqual(Object.keys(task.arms).sort(), ["once", "standard"]);
      break;
    case "verify":
      keys(["row"]);
      assert(task.row.verified === true && Number.isSafeInteger(task.row.finish_ms) && task.row.finish_ms > 0);
      break;
    case "probe":
    case "play":
      keys(["track", "replicate", "b", "receiver", "order", "stream", "cap", "pair"]);
      assert.deepEqual(Object.keys(task.pair).sort(), ["once", "standard"]);
      assert(arms.includes(task.receiver) && orders.includes(task.order));
      if (event === "probe") assert.equal(task.order, "OB");
      assert(Number.isSafeInteger(task.b) && task.b > 0 && task.b % 1000 === 0);
      assert(playStream(task.stream));
      assert.equal(task.cap, cap);
      break;
    default:
      throw new Error("Unknown fastest-reference event");
  }
  return track;
}

export function fastestLap(tas, meta, name) {
  assert(tracks.includes(name));
  assert.equal(tas.source_commit, meta.tas_commit);
  assert.deepEqual(tas.entries.map(x => x.frames), meta.tracks[name].tas.map(x => x.frames));
  const lap = tas.entries[0];
  assert(Number.isSafeInteger(lap.frames) && lap.frames > 0 && lap.frames + 2000 <= 60000);
  assert(tas.entries.every(x => lap.frames <= x.frames));
  return lap;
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

function checkSourceCrossings(env, crossings) {
  // acg_audit stores checkpoints strictly before the finish frame.
  assert.deepEqual(crossings.filter(frame => frame < env.frames), env.crossings);
}

function limitedMeter(sim) {
  const base = meter(sim);
  return {
    get ticks() {return base.ticks;},
    createCar:base.createCar, deleteCar:base.deleteCar, snapshot:base.snapshot, restore:base.restore,
    step(car, controls) {
      if (base.ticks >= cap) throw Error("Simulator step cap exceeded");
      return base.step(car, controls);
    },
  };
}

function generate({track:name, replicate, stream, arm}, env) {
  const {sim, track, keys, frames:T} = env;
  const cpu = process.cpuUsage(), start = performance.now(), counter = limitedMeter(sim);
  const ref = referenceTrace(counter, track, keys.slice(), T);
  assert.equal(counter.ticks, T);
  checkSourceCrossings(env, ref.crossings);
  const options = config(ref);
  assert.equal(options.limit, T + 300);
  assert(T + Math.ceil(options.limit / 1000) * 517000 + T + 3 * options.limit <= cap);
  const next = rng(stream);
  let draws = 0, charged = T;
  const random = () => {draws++; return next();};
  const obs = observer(ref, arm, () => draws);
  const output = beamSweep(counter, track, ref, random, {...options, propose:obs.propose, score:obs.score,
    onTicks:n => {charged += n;}});
  assert.equal(charged, counter.ticks);
  const history = obs.finish(), duration = process.cpuUsage(cpu);
  assert(draws < 100000 && draws === history.decisions.at(-1).draws);
  const terminal = output ? "finish" : history.decisions.at(-1).selected < 0 ? "no_candidate" : "limit";
  const row = {track:name, replicate, arm, stream, base_ms:T, cap, terminal, finish_ms:null, verified:null,
    input_sha256:null, source_sha256:sha(keys.subarray(0,T)), ticks:counter.ticks, draws,
    cpu_us:duration.user+duration.system, wall_ms:Math.round(performance.now()-start), ...history};
  if (output) {
    assert(output.frames <= options.limit);
    Object.assign(row, check(sim, track, output.keys, output.frames), {finish_ms:output.frames, verified:true});
  }
  return row;
}

function verify(row, env, {start, cpu} = {start:performance.now(), cpu:process.cpuUsage()}) {
  const {sim, track, keys, frames:T} = env;
  assert.equal(row.base_ms, T);
  assert(row.finish_ms <= T + 2000);
  if ("source_sha256" in row) assert.equal(row.source_sha256, sha(keys.subarray(0,T)));
  if ("guide_sha256" in row) assert.equal(row.guide_sha256, sha(keys.subarray(0,T)));
  const reference = tracePositions(sim, track, keys, T);
  assert(reference.finished);
  checkSourceCrossings(env, reference.crossings);
  const input = fromRecording(sim, row.recording, row.finish_ms, 0);
  assert.equal(sha(input), row.input_sha256);
  assert.equal(check(sim, track, input, row.finish_ms).input_sha256, row.input_sha256);
  const trace = tracePositions(sim, track, input, row.finish_ms);
  assert(trace.finished && trace.crossings.length === reference.crossings.length);
  const violations = trace.crossings.map((frame,i) => ({checkpoint:i, frame, limit:reference.crossings[i]+2000}))
    .filter(x => x.frame > x.limit);
  const cost = process.cpuUsage(cpu);
  return {fresh_process_verified:true, strict_violations:violations,
    candidate_crossings:trace.crossings, reference_crossings:reference.crossings,
    verification_replay_ticks:2*row.finish_ms+T, verifier_calls:1,
    cpu_us:cost.user+cost.system, wall_ms:Math.round(performance.now()-start)};
}

function checkArm(row, arm, task, env) {
  assert.equal(row.track, task.track);
  assert.equal(row.arm, arm);
  assert.equal(row.replicate, task.replicate);
  assert.equal(row.base_ms, env.frames);
  assert.equal(row.source_sha256, sha(env.keys.subarray(0,env.frames)));
  assert(generationStream(row.stream));
  assert.equal(row.cap, cap);
}

function decodeArm(row, sim) {
  const f = row.finish_ms;
  assert(row.verified === true && Number.isSafeInteger(f) && f > 0 && f <= row.base_ms+300);
  const tape = fromRecording(sim, row.recording, f, 60000-f);
  assert.equal(row.input_sha256, sha(tape.subarray(0,f)));
  return tape;
}

function changes(a, b, start, stop) {
  let n = 0;
  for (let i=start; i<stop; ++i) n += Number(a[i] !== b[i]);
  return n;
}

function qualify(task, env) {
  const {track:name, replicate, arms:generated} = task;
  const {sim, track, keys:source, frames:T} = env;
  const start = performance.now(), cpu = process.cpuUsage(), counter = limitedMeter(sim);
  const base = generated.standard.row, split = base.first_split;
  assert(split === null || (Number.isSafeInteger(split) && split >= 0 && split%1000 === 0));
  const b = split === null ? null : split + 1000;
  const reasons = [], full = [], tapes = {};
  for (const arm of arms) {
    const {row, verification} = generated[arm];
    checkArm(row, arm, task, env);
    assert.equal(row.stream, base.stream);
    assert.equal(row.first_split, split);
    assert.equal(row.prefix_sha256, base.prefix_sha256);
    if (row.finish_ms === null) {
      reasons.push(arm + "_no_finish");
      continue;
    }
    assert(verification.fresh_process_verified);
    checkSourceCrossings(env, verification.reference_crossings);
    if (verification.strict_violations.length > 0) reasons.push(arm + "_late_crossing");
    tapes[arm] = decodeArm(row, sim);
    if (b !== null && row.finish_ms <= b+h) reasons.push(arm + "_insufficient_tape");
  }
  if (split === null) reasons.push("no_disagreement");
  let geometry = null;
  if (reasons.length === 0) {
    const A = tapes.standard, B = tapes.once;
    assert.equal(sha(A.subarray(0,split)),sha(B.subarray(0,split)));
    assert.notEqual(sha(A.subarray(0,b)),sha(B.subarray(0,b)));
    const states = {}, cut = {}, windows = {};
    for (const arm of arms) {
      const tape = tapes[arm], car = counter.createCar(track), applied = source.slice();
      drive(counter,car,f=>tape[f],applied,b);
      assert(!car.hasFinished && car.frames === b);
      states[arm] = {pos:statePosition(car.state), heading:stateHeading(car.state)};
      cut[arm] = {prefix_sha256:sha(tape.subarray(0,b)), checkpoint:stateCheckpoint(car.state),
        position_sha256:sha(new Uint8Array(states[arm].pos.buffer)),
        state_sha256:sha(new Uint8Array(car.state)), matches_source:sha(tape.subarray(0,b)) === sha(source.subarray(0,b))};
      counter.deleteCar(car);
    }
    const a = states.standard, c = states.once;
    const distance_m = Math.hypot(...a.pos.map((v,i)=>v-c.pos[i]));
    const heading_deg = Math.abs(((a.heading-c.heading+540)%360)-180);
    for (const duration of [3000,h]) {
      windows[duration] = {standard:sha(A.subarray(b,b+duration)), once:sha(B.subarray(b,b+duration)),
        source:sha(source.subarray(b,b+duration)), differing_ticks:changes(A,B,b,b+duration)};
    }
    geometry = {distance_m, heading_deg, cut, windows, source_prefix_sha256:sha(source.subarray(0,b)),
      prefix_differing_ticks:changes(A,B,0,b)};
    for (const receiver of arms) for (const donor of arms) {
      const original = generated[receiver].row;
      const inputs = tapes[donor].slice(), applied = source.slice();
      inputs.set(tapes[receiver].subarray(0,b));
      const car = counter.createCar(track);
      drive(counter,car,f=>inputs[f],applied,T+2000);
      const frames = car.frames, finish = car.hasFinished ? frames : null;
      assert(frames === T+2000 || finish !== null);
      assert(sha(applied.subarray(0,frames)) === sha(inputs.subarray(0,frames)));
      const end = Math.min(original.finish_ms,frames);
      const first = inputs.subarray(b,end).findIndex((k,i)=>k !== tapes[receiver][b+i]);
      const row = {track:name, replicate, base_ms:T, receiver, donor, b, end_frame:frames,
        lock_sha256:sha(inputs.subarray(b,T+2000)), first_difference_ms:first < 0 ? null : first,
        finish_ms:finish, terminal:finish === null ? "limit" : "finish", input_sha256:null, verified:null};
      counter.deleteCar(car);
      if (finish !== null) Object.assign(row,check(sim,track,applied,finish),{verified:true});
      if (receiver === donor) {
        assert.equal(finish,original.finish_ms);
        assert.equal(row.input_sha256,original.input_sha256);
        assert.equal(row.first_difference_ms,null);
      }
      full.push(row);
    }
  }
  const usage = process.cpuUsage(cpu), cut_ticks = geometry ? 2*b : 0;
  assert.equal(counter.ticks,cut_ticks+full.reduce((n,r)=>n+r.end_frame,0));
  return {track:name, replicate, base_ms:T, stream:base.stream, b, eligible:reasons.length===0,
    exclusion_reasons:reasons, geometry, full, cut_ticks, ticks:counter.ticks, cpu_us:usage.user+usage.system,
    wall_ms:Math.round(performance.now()-start)};
}

function borrowed(order, counts) {
  return counts.reduce((sum,n,i) => sum + (order[i] === "B" ? n : 0), 0);
}

// O and B are relative to the receiver. Keep the source beyond the window,
// including the first tick at which the new search may act.
export function mix(tapes, receiver, order, b) {
  assert(orders.includes(order) && arms.includes(receiver));
  assert(Number.isSafeInteger(b) && b > 0 && b%1000 === 0);
  const stop = b + h, other = arms.find(name => name !== receiver);
  const donor = order === "OO" ? receiver : other;
  const block_donors = [...order].map(c => c === "O" ? receiver : other);
  const selected = [], differences = [], windows = {}, halves = {};
  for (const label of guides) {
    const tape = tapes[label];
    assert(tape instanceof Uint8Array && !Buffer.isBuffer(tape) && tape.length > stop);
    windows[label] = sha(tape.subarray(b,stop));
    halves[label] = [sha(tape.subarray(b,b+block)),sha(tape.subarray(b+block,stop))];
  }
  const assigned = tapes.source.slice();
  assigned.set(tapes[receiver].subarray(0,b));
  for (const [i,label] of block_donors.entries()) {
    const a = b+i*block;
    assigned.set(tapes[label].subarray(a,a+block),a);
    selected.push(sha(assigned.subarray(a,a+block)));
    assert.equal(selected[i], halves[label][i]);
    differences.push(changes(tapes.standard,tapes.once,a,a+block));
  }
  const planned = borrowed(order,differences);
  assert.equal(changes(assigned,tapes[receiver],b,stop), planned);
  assert.equal(changes(assigned,tapes.source,stop,assigned.length), 0);
  const info = {donor, block_donors, block_sha256:selected, source_blocks_sha256:halves,
    windows_sha256:windows, between_tape_changes:differences,
    planned_borrowed_ticks:borrowed(order,[block,block]), planned_changed_ticks:planned,
    lock_sha256:sha(assigned.subarray(b,stop)), prefix_sha256:sha(assigned.subarray(0,b))};
  return {assigned, info};
}

export function exposure(tapes, assigned, receiver, order, b, frame) {
  assert(orders.includes(order) && arms.includes(receiver));
  assert(Number.isSafeInteger(frame) && b <= frame && frame <= b+h);
  const elapsed = frame-b;
  const played = [Math.min(elapsed,block),Math.max(0,elapsed-block)];
  const actual_borrowed_ticks = borrowed(order,played);
  const actual_changed_ticks = changes(assigned,tapes[receiver],b,frame);
  assert(actual_changed_ticks <= actual_borrowed_ticks);
  const alternatives = {};
  for (const name of arms) {
    const history = tapes[receiver].slice(0,frame);
    history.set(tapes[name].subarray(b,frame),b);
    alternatives[name] = sha(history);
  }
  return {played_block_ticks:played, actual_borrowed_ticks, actual_changed_ticks,
    pure_history_sha256:alternatives};
}

function play(task, env) {
  const {track:name, replicate, b, receiver, order, pair, stream} = task;
  const {sim, track, keys:source, frames:T} = env;
  const stop = b+h, limit = T+300, lengths = {source:T}, tapes = {source};
  const sourceHash = sha(source.subarray(0,T));
  for (const label of arms) {
    const r = pair[label];
    checkArm(r, label, task, env);
    assert.equal(r.stream, pair.standard.stream);
    assert.equal(r.prefix_sha256, pair.standard.prefix_sha256);
    assert(r.first_split !== null && r.first_split + 1000 === b);
    assert(r.finish_ms > stop);
    lengths[label] = r.finish_ms;
    tapes[label] = decodeArm(r, sim);
  }
  assert.notEqual(sha(tapes.standard.subarray(0,b)),sha(tapes.once.subarray(0,b)));
  const {assigned, info} = mix(tapes, receiver, order, b);
  const start = performance.now(), cpu = process.cpuUsage(), counter = limitedMeter(sim);
  const refs = {};
  for (const label of guides) refs[label] = referenceTrace(counter,track,tapes[label],lengths[label]);
  const referenceTicks = counter.ticks;
  assert.equal(referenceTicks,T+lengths.standard+lengths.once);
  checkSourceCrossings(env, refs.source.crossings);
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
  assert.equal(changes(applied,assigned,0,frame),0);
  assert.equal(changes(applied,source,frame,applied.length),0);
  const handoff = {frame, checkpoint:stateCheckpoint(car.state), early, finished_during_playback:locked,
    input_sha256:sha(applied.subarray(0,frame)), state_sha256:sha(new Uint8Array(car.state)),
    position_sha256:sha(new Uint8Array(statePosition(car.state).buffer)), heading_deg:stateHeading(car.state)};
  const choice = recommend(car,refs,noSearch);
  if (task.event === "probe") {
    counter.deleteCar(car);
    assert.equal(counter.ticks,referenceTicks+frame);
    return {track:name, replicate, b, stream, base_ms:T, receiver, order, handoff, choice,
      ticks:counter.ticks, reference_ticks:referenceTicks, cap};
  }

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
  assert.equal(changes(applied,assigned,0,frame),0);
  const elapsed = process.cpuUsage(cpu);
  const mode = order === "OO" ? "own" : order === "BB" ? "exchange" : "mixed";
  const row = {track:name, replicate, b, h, receiver, order, mode, guide:"source", stream,
    base_ms:T, reference_ticks:referenceTicks, guide_ms:T, guide_sha256:sourceHash, limit_ms:limit,
    guide_window_covers_final:true, checkpoint_limits:opts.cpLimits, ...info, ...actual, handoff, choice,
    lock_matches_guide:info.lock_sha256 === info.windows_sha256.source,
    prefix_through_handoff_matches_guide:noSearch ? null : handoff.input_sha256 === sha(source.subarray(0,stop)),
    draws:initial, path, terminal, cap, ticks:counter.ticks, end_frame:endFrame, cpu_us:elapsed.user+elapsed.system,
    wall_ms:Math.round(performance.now()-start), finish_ms:finish, verified:null, input_sha256:null};
  if (finish !== null) Object.assign(row,check(sim,track,applied,finish),{verified:true});
  return row;
}

export function run(task, env, verifierStart) {
  assert.equal(validateInput(task), env.name);
  assert(env.keys instanceof Uint8Array && !Buffer.isBuffer(env.keys) && env.keys.length === 60000);
  switch (task.event) {
    case "generate": return generate(task, env);
    case "verify": return verify(task.row, env, verifierStart);
    case "qualify": return qualify(task, env);
    case "probe":
    case "play": return play(task, env);
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try {
    const task = read(0);
    // Match acg_pruning_verify's measurement, including fresh environment setup.
    const verifierStart = task.event === "verify" ? {start:performance.now(),cpu:process.cpuUsage()} : undefined;
    const env = await environment(validateInput(task));
    process.stdout.write(JSON.stringify(run(task, env, verifierStart)) + "\n");
  } catch (error) {
    // Privately supplied JSON and byte arrays can appear in assertion messages.
    // Keep only the source locations needed to diagnose a technical stop.
    const lines = String(error.stack ?? "").split("\n").filter(x => /^    at .*\.mjs:\d+:\d+\)?$/.test(x));
    process.stderr.write("Fast reference worker failed\n" + lines.join("\n") + "\n");
    process.exitCode = 1;
  }
}
