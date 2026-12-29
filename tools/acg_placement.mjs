// Compare equal amounts of early and late partner playback. Local tapes only.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {pathToFileURL} from "node:url";
import {check, config, development, environment, meter, sha} from "./polysim/acg_penalty.mjs";
import {expired, skipDecisions, sweepFrom} from "./polysim/acg_release.mjs";
import {rng} from "./polysim/edits.mjs";
import {alignIndex, drive, referenceTrace, stateCheckpoint, stateHeading, statePosition, stateSpeed} from "./polysim/repair.mjs";
import {endScore,G1_PARAMS} from "./polysim/search_g1.mjs";
import {fromRecording} from "./polysim/transcript.mjs";

export function splice(reference, own, partner, b, order) {
  assert(/^[OB]{2}$/.test(order) && [1000,2000].includes(b));
  const stop = b + 8000;
  for (const tape of [reference, own, partner]) {
    assert(tape instanceof Uint8Array && !Buffer.isBuffer(tape) && tape.length > stop);
  }
  const input = reference.slice();
  input.set(own.subarray(0,b));
  const changed = [], selected = [], matchesSource = [];
  for (let block=0; block<2; block++) {
    const a = b+block*4000, end = a+4000;
    const tape = order[block] === "O" ? own : partner;
    input.set(tape.subarray(a,end),a);
    changed.push(own.subarray(a,end).reduce((n,k,i)=>n+Number(k!==partner[a+i]),0));
    selected.push(sha(tape.subarray(a,end)));
    matchesSource.push(selected[block] === sha(reference.subarray(a,end)));
  }
  return {input, changed, selected, matchesSource};
}

export function borrowedTicks(order, elapsed) {
  assert(/^[OB]{2}$/.test(order) && Number.isSafeInteger(elapsed) && elapsed >= 0 && elapsed <= 8000);
  return (order[0]==="B" ? Math.min(elapsed,4000) : 0) + (order[1]==="B" ? Math.max(elapsed-4000,0) : 0);
}

function measure(car, ref) {
  const t=car.frames-1;
  const {j,dist}=alignIndex(ref,statePosition(car.state),t,4000);
  return {distance:dist, heading:Math.abs(((stateHeading(car.state)-ref.heading[j]+540)%360)-180),
    lag:t-j, speed_deficit:ref.speed[j]-stateSpeed(car.state),
    value:endScore(car,ref,car.frames,G1_PARAMS,new Float64Array(3))};
}

async function run({pair,receiver,order}) {
  const {track:name,seed,worker,split} = pair;
  const b = split+1000, stop = b+8000, cap = 24_000_000;
  const index = development.indexOf(name);
  assert(index >= 0 && ["standard","once"].includes(receiver));
  const stream = 280000000 + 100000*index + 1000*seed + worker;
  const {sim,track,keys,frames:T} = await environment(name);
  const tapes = {};
  for (const arm of ["standard","once"]) {
    const r = pair[arm];
    assert(r.finish_ms > stop && r.finish_ms <= T+300);
    tapes[arm] = fromRecording(sim,r.recording,r.finish_ms,0);
    assert.equal(sha(tapes[arm]), r.input_sha256);
  }
  const other = receiver === "standard" ? "once" : "standard", own = tapes[receiver];
  const {input,changed,selected,matchesSource} = splice(keys,own,tapes[other],b,order);
  const start = performance.now(), cpu = process.cpuUsage(), base = meter(sim);
  const counter = {
    get ticks() {return base.ticks;},
    createCar:base.createCar, deleteCar:base.deleteCar, snapshot:base.snapshot, restore:base.restore,
    step(car, controls) {
      if (base.ticks >= cap) throw Error("placement step cap exceeded");
      return base.step(car, controls);
    },
  };
  const ref = referenceTrace(counter,track,keys,T), opts=config(ref);
  assert(opts.limit === T+300 && T+stop+Math.ceil((opts.limit-stop)/1000)*517000 <= cap);
  const car = counter.createCar(track), applied = keys.slice();
  drive(counter,car,i=>input[i],applied,stop,opts.cpLimits);
  const prefixTicks = car.frames;
  assert.deepEqual(applied.subarray(0,prefixTicks),input.subarray(0,prefixTicks));
  const lockedFinish = Boolean(car.hasFinished);
  const early = !lockedFinish && expired(car,opts.cpLimits);
  assert(prefixTicks >= b && (early || lockedFinish || prefixTicks === stop));
  const release = early || lockedFinish ? null : measure(car,ref);
  const checkpoint = stateCheckpoint(car.state), stateHash = sha(new Uint8Array(car.state));
  const next=rng(stream);
  let draws=0;
  const random=()=>{draws++; return next();};
  skipDecisions(opts.propose,random,keys,stop);
  const initial=draws;
  const path=release ? sweepFrom(counter,car,ref,applied,opts,random,()=>draws) : [];
  const time=car.hasFinished ? car.frames : null, frame=car.frames;
  const terminal=early ? "deadline" : time!==null ? "finish" : path.at(-1).index<0 ? "no_candidate" : "limit";
  counter.deleteCar(car);
  assert.equal(counter.ticks,T+prefixTicks+path.reduce((n,d)=>n+d.steps,0));
  assert.deepEqual(applied.subarray(0,prefixTicks),input.subarray(0,prefixTicks));
  const cost=process.cpuUsage(cpu);
  const row={track:name,seed,worker,b,receiver,order,stream,base_ms:T,terminal,release,cap,
    h:8000, prefix_ticks:prefixTicks, prefix_sha256:sha(applied.subarray(0,b)), lock_sha256:sha(input.subarray(b,stop)),
    block_sha256:selected, block_matches_source:matchesSource, between_tape_changes:changed,
    actual_borrowed_ticks:borrowedTicks(order,prefixTicks-b), playback_end_checkpoint:checkpoint,
    actual_changed_ticks:input.subarray(b,prefixTicks).reduce((n,k,i)=>n+Number(k!==own[i+b]),0),
    playback_end_state_sha256:stateHash, finished_during_playback:lockedFinish, draws:initial, path,
    end_frame:frame, ticks:counter.ticks, cpu_us:cost.user+cost.system, wall_ms:Math.round(performance.now()-start),
    finish_ms:time, verified:null, input_sha256:null};
  if (time!==null) Object.assign(row,check(sim,track,applied,time),{verified:true});
  return row;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  console.log(JSON.stringify(await run(JSON.parse(readFileSync(0,"utf8")))));
}
