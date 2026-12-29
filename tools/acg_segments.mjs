// One local, Source-guided recovery after mixing four two-second blocks.
// Standard output carries local recordings to the private coordinator only.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {pathToFileURL} from "node:url";
import {check, config, environment, meter, sha} from "./polysim/acg_penalty.mjs";
import {expired, skipDecisions, sweepFrom} from "./polysim/acg_release.mjs";
import {rng} from "./polysim/edits.mjs";
import {drive, referenceTrace, stateCheckpoint, stateHeading, statePosition} from "./polysim/repair.mjs";
import {fromRecording} from "./polysim/transcript.mjs";
import {order as guides, recommend} from "./acg_guide_choice.mjs";

const arms = guides.slice(1);
const block = 2000, h = 4*block;
export const anchors = ["AAAA", "AABB", "BBAA", "BBBB"];
const supplier = letter => letter==="A" ? "standard" : "once";
function pattern(order) {
  assert(typeof order==="string" && order.length===4 && /^[AB]{4}$/.test(order));
  assert(!anchors.includes(order));
}
export function validateInput(task) {
  assert.deepEqual(Object.keys(task).sort(), ["b", "cap", "order", "pair", "receiver", "replicate", "stream", "track"]);
  pattern(task.order);
  assert(arms.includes(task.receiver));
  assert.deepEqual(Object.keys(task.pair).sort(), ["once", "standard"]);
  assert.equal(task.cap, 20_000_000);
  assert(Number.isSafeInteger(task.b) && task.b > 0 && task.b%1000 === 0);
  assert(Number.isSafeInteger(task.replicate) && task.replicate >= 0 && task.replicate < 8);
  assert(Number.isSafeInteger(task.stream) && task.stream >= 870_000_000 && task.stream < 880_000_000);
}

function changes(a, b, start, stop) {
  let n = 0;
  for (let i=start; i<stop; ++i) n += Number(a[i] !== b[i]);
  return n;
}

export function mix(tapes, receiver, order, b) {
  pattern(order);
  assert(arms.includes(receiver) && Number.isSafeInteger(b) && b > 0 && b%1000===0);
  const stop = b+h, donor = arms.find(name => name !== receiver);
  const windows = {}, halves = {}, pieces = {};
  for (const label of guides) {
    const tape = tapes[label];
    assert(tape instanceof Uint8Array && !Buffer.isBuffer(tape) && tape.length > stop);
    windows[label] = sha(tape.subarray(b, stop));
    halves[label] = [sha(tape.subarray(b,b+4000)), sha(tape.subarray(b+4000,stop))];
    pieces[label] = [0,1,2,3].map(i=>sha(tape.subarray(b+i*block,b+(i+1)*block)));
  }
  // Reconstruct each older eight-second assignment directly from the original controls.
  const anchors_sha256 = {};
  for (const key of anchors) {
    const window = new Uint8Array(h);
    window.set(tapes[supplier(key[0])].subarray(b,b+4000));
    window.set(tapes[supplier(key[2])].subarray(b+4000,stop),4000);
    anchors_sha256[key] = sha(window);
  }
  assert.equal(anchors_sha256.AAAA, windows.standard);
  assert.equal(anchors_sha256.BBBB, windows.once);

  const block_donors = [...order].map(supplier);
  const assigned = tapes.source.slice(), selected = [], differences = [];
  assigned.set(tapes[receiver].subarray(0,b));
  let borrowed=0, planned=0;
  for (const [i,label] of block_donors.entries()) {
    const a=b+i*block;
    assigned.set(tapes[label].subarray(a,a+block),a);
    selected.push(sha(assigned.subarray(a,a+block)));
    assert.equal(selected[i],pieces[label][i]);
    differences.push(changes(tapes.standard,tapes.once,a,a+block));
    if (label!==receiver) {
      borrowed+=block;
      planned+=differences[i];
    }
  }
  assert.equal(changes(assigned,tapes[receiver],b,stop),planned);
  assert.deepEqual(assigned.subarray(stop),tapes.source.subarray(stop));
  const info = {donor, block_donors, block_sha256:selected, source_blocks_sha256:pieces,
    source_halves_sha256:halves, anchors_sha256,
    windows_sha256:windows, between_tape_changes:differences,
    planned_borrowed_ticks:borrowed, planned_changed_ticks:planned,
    lock_sha256:sha(assigned.subarray(b,stop)), prefix_sha256:sha(assigned.subarray(0,b))};
  return {assigned, info};
}

export function exposure(tapes, assigned, receiver, order, b, frame) {
  pattern(order);
  assert(arms.includes(receiver) && Number.isSafeInteger(frame) && b<=frame && frame<=b+h);
  const played=[0,1,2,3].map(i=>Math.max(0,Math.min(block,frame-b-i*block)));
  const actual_borrowed_ticks=played.reduce((n,v,i)=>n+(supplier(order[i])===receiver?0:v),0);
  const actual_changed_ticks=changes(assigned,tapes[receiver],b,frame);
  assert(actual_changed_ticks<=actual_borrowed_ticks);
  const alternatives = {};
  for (const name of arms) {
    const history=tapes[receiver].slice(0,frame);
    history.set(tapes[name].subarray(b,frame),b);
    alternatives[name]=sha(history);
  }
  return {played_block_ticks:played, actual_borrowed_ticks, actual_changed_ticks,
    pure_history_sha256:alternatives};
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
  const task = JSON.parse(readFileSync(0,"utf8"));
  validateInput(task);
  console.log(JSON.stringify(run(task,await environment(task.track))));
}
