// Read-only review of the four original paired-continuation decision logs.
// No search, saved states, new conditions, recording output or external services.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { rng } from "./polysim/edits.mjs";
import { loadMessage, loadSim } from "./polysim/polysim.mjs";
import { pulseWindow } from "./polysim/pulse.mjs";

const read = path => JSON.parse(readFileSync(path, "utf8"));
const digest = bytes => createHash("sha256").update(bytes).digest("hex");
const raw = "runs/research/acg-followup/crossref";
const ledger = read("results/research/acg-followup/crossref/pairs.json");
const reference = read("results/research/acg-followup/crossref/source.json");
const meta = read("results/research/acg-audit/replay.json");
const cache = ".cache/polytrack/0.6.3";
assert.equal(process.version, meta.node);
assert.equal(meta.game, "0.6.3");
assert(ledger.completed && reference.completed);
assert.equal(ledger.jobs.length, 4);
assert.equal(ledger.pairs.length, 2);

const controls = Array.from({length:16}, (_, bits) => ({
  up:Boolean(bits & 1), right:Boolean(bits & 2), down:Boolean(bits & 4), left:Boolean(bits & 8), reset:false,
}));

function decode(sim, row, n) {
  const rec = sim.recordingControls(row.recording);
  const keys = Buffer.alloc(n);
  for (let i=0; i<n; ++i) {
    const c = rec.getControls(i);
    assert(!c.reset);
    keys[i] = (c.up ? 1 : 0) + (c.right ? 2 : 0) + (c.down ? 4 : 0) + (c.left ? 8 : 0);
  }
  rec.dispose?.();
  return keys;
}

function state(buffer) {
  const data = new DataView(buffer);
  const k = data.getUint8(11) & 2 ? 15 : 12;
  const [x,y,z,qx,qy,qz,qw] = Array.from({length:7}, (_, i) => data.getFloat32(k+2+4*i, true));
  return {x,y,z, cp:data.getUint16(k,true),
    yaw:Math.atan2(2*(qx*qz+qw*qy), 1-2*(qx*qx+qy*qy))};
}

// Replay from a newly created car. Never restore a branch from memory.
function replay(sim, track, keys) {
  const car = sim.createCar(track), path = [], crossings = [];
  for (const key of keys) {
    assert(!car.hasFinished, "saved sequence extends beyond first finish");
    const point = state(sim.step(car, controls[key]));
    path.push(point);
    assert(point.cp >= crossings.length);
    while (point.cp > crossings.length) crossings.push(car.frames);
  }
  assert.equal(car.frames, keys.length);
  sim.deleteCar(car);
  return {path, crossings, finished:car.hasFinished};
}

// Rebuild the unedited segment only. The next-key lookup starts anew at
// each decision. The lookup after frame zero also receives a wide window.
function baseSegment(sim, track, prior, source, trace, end) {
  const car = sim.createCar(track);
  for (const key of prior) sim.step(car, controls[key]);
  assert(!car.hasFinished);
  const segment = Buffer.alloc(end-prior.length);
  for (let i=0; i<segment.length; ++i) segment[i] = source[Math.min(prior.length+i,source.length-1)];
  let matched = null;
  for (let i=0; i<segment.length && !car.hasFinished; ++i) {
    if (car.state) {
      const pos = state(car.state), first = matched === null;
      const at = first ? car.frames-1 : matched+1, width = first ? 4000 : 60;
      let best = Infinity;
      for (let j=Math.max(0,at-width); j<=Math.min(source.length-1,at+width); ++j) {
        const ref = trace.path[j];
        const dx = ref.x-pos.x, dy = ref.y-pos.y, dz = ref.z-pos.z;
        const dist = dx*dx+dy*dy+dz*dz;
        if (dist < best) { best = dist; matched = j; }
      }
      assert(Number.isFinite(best));
      segment[i] = source[Math.min(matched+1,source.length-1)];
    }
    const {cp} = state(sim.step(car, controls[segment[i]]));
    if (cp < trace.crossings.length && car.frames > trace.crossings[cp]+2000) break;
  }
  sim.deleteCar(car);
  return segment;
}

// Use the saved choice, never score or simulate competing edits. Rebuild
// their bytes solely to verify representative indices and random draws.
function reconstruct(sim, track, source, trace, row) {
  const next = rng(row.stream), cap = source.length+300;
  let draws = 0, split = null, tape = Buffer.alloc(0);
  const random = () => { draws += 1; return next(); };
  assert.equal(row.budget, 12_000_000);
  assert(row.ticks <= row.budget && row.ticks >= source.length);
  for (const d of row.decisions) {
    assert.equal(d.s,tape.length);
    const end = Math.min(d.s+1000,cap);
    const base = baseSegment(sim,track,tape,source,trace,end);
    const pool = [base];
    for (let i=1; i<=128; ++i) {
      // Pulse shiftPattern expects TypedArray.slice() to copy the window.
      // Buffer.slice() would alias the edited bytes.
      const edit = Uint8Array.from(base);
      pulseWindow(random,edit,0,edit.length);
      pool.push(Buffer.from(edit));
    }
    assert.equal(d.draws,draws);
    const reps = d.winners.map(i => i === -1 ? -1 : pool.findIndex(k => k.equals(pool[i])));
    assert.deepEqual(reps,d.choices);
    const useRelaxed = row.arm === "once" && split === null;
    assert.equal(d.selected,d.winners[useRelaxed ? 1 : 0]);
    assert(d.selected >= 0 && d.selected <= 128);
    if (split === null && reps[0] !== reps[1]) split = d.s;
    tape = Buffer.concat([tape,pool[d.selected]]);
  }
  assert.equal(split,row.first_split);
  const length = row.finish_ms ?? cap;
  assert.equal(row.decisions.length,Math.ceil(length/1000));
  assert(length <= tape.length && length <= cap);
  return tape.subarray(0,length);
}

for (const [i, name] of ["desert-3","winter-1"].entries()) {
  const sim = await loadSim(cache);
  sim.init(loadMessage(cache+"/init.json"));
  const track = loadMessage(cache+"/tracks/"+name+".json");
  const tas = read("runs/tas/"+name+".json").entries;
  const archived = read(raw+"/source/"+name+".json");
  const src = reference.jobs[i];
  assert.equal(src.track,name);
  assert.equal(src.base_ms,Math.min(...tas.map(t => t.frames)));
  assert.equal(src.base_ms,tas[0].frames);
  const inputs = tas.map(t => decode(sim,t,t.frames));
  const source = decode(sim,archived,src.finish_ms);
  assert.equal(digest(inputs[0]),src.source_sha256);
  assert.equal(digest(source),src.input_sha256);
  assert.equal(source.length,archived.finish_ms);
  assert(source.length > 3000 && source.length <= src.base_ms+2000);
  assert(inputs.every(k => !k.subarray(0,3000).equals(source.subarray(0,3000))));
  for (let f=0; f<1000; ++f) assert.equal(source[f]^inputs[0][f], f>=500 && f<520 ? 1 : 0);
  const trace = replay(sim,track,source);
  assert(trace.finished && sim.verify(track,archived.recording,source.length));
  assert.equal(trace.crossings.length,meta.tracks[name].tas[0].crossings.length);

  const rows = ledger.jobs.slice(2*i,2*i+2), tapes = [], paths = [];
  assert.equal(rows[0].prefix_sha256,rows[1].prefix_sha256);
  assert.equal(rows[0].first_split,rows[1].first_split);
  const shared = row => row.decisions.filter(d => d.s <= row.first_split)
    .map(({selected, ...common}) => common);
  assert.deepEqual(shared(rows[0]),shared(rows[1]));
  assert.deepEqual(rows[0].decisions.map(d => d.draws),rows[1].decisions.map(d => d.draws));
  for (const [k,row] of rows.entries()) {
    assert.equal(row.track,name);
    assert.equal(row.status,"completed");
    assert.equal(row.arm,["standard","once"][k]);
    assert.equal(row.stream,740_000_000+1000*i);
    assert.equal(row.base_ms,source.length);
    const saved = read(raw+"/pairs/"+name+"-"+row.arm+".json");
    const { recording, ...reduced } = saved;
    for (const [field,value] of Object.entries(reduced)) assert.deepEqual(row[field],value);
    const tape = reconstruct(sim,track,source,trace,row);
    const path = replay(sim,track,tape);
    tapes.push(tape);
    paths.push(path);
    assert.equal(row.terminal,path.finished ? "finish" : "limit");
    assert.equal(row.fresh_process_verified,path.finished);
    if (path.finished) {
      assert(tape.equals(decode(sim,saved,saved.finish_ms)), "committed keys differ from recording");
      assert.equal(digest(tape),row.input_sha256);
      assert(sim.verify(track,recording,tape.length));
      const changed = f => tape[f] !== source[Math.min(f,source.length-1)];
      assert.equal(tape.findIndex((_,f) => changed(f)),row.first_changed);
      assert.equal(tape.reduce((n,_,f) => n+Number(changed(f)),0),row.n_changed);
      assert.equal(path.crossings.length,trace.crossings.length);
      assert(path.crossings.every((t,j) => t <= trace.crossings[j]+2000));
      assert.deepEqual(row.strict_checkpoint_audit.reference_crossings,trace.crossings);
      assert.deepEqual(row.strict_checkpoint_audit.candidate_crossings,path.crossings);
      assert.deepEqual(row.strict_checkpoint_audit.strict_violations,[]);
    } else {
      assert.equal(row.finish_ms,null);
      assert.equal(recording,undefined);
      assert.equal(tape.length,source.length+300);
    }
    console.log(name,row.arm,row.decisions.length,"decisions",row.terminal,tape.length,"crossings",path.crossings);
  }
  const pair = ledger.pairs[i];
  assert.equal(pair.track,name);
  const failed = paths.flatMap((p,k) => p.finished ? [] : [rows[k].arm+"_no_finish"]);
  assert.deepEqual(pair.exclusion_reasons,failed);
  if (failed.length) {
    assert(!pair.eligible && pair.pair === null);
    continue;
  }
  const split = rows[0].first_split, b = split+1000;
  assert([0,1000].includes(split));
  assert(tapes.every(t => t.length > b+8000));
  const [A,B] = tapes;
  assert(A.subarray(0,split).equals(B.subarray(0,split)));
  const mismatches = (lo,hi) => A.subarray(lo,hi).reduce((n,key,j) => n+Number(key!==B[lo+j]),0);
  const counts = [mismatches(0,b),mismatches(b,b+3000),mismatches(b,b+8000)];
  assert(counts.every(c => c>0));
  const [p,q] = paths.map(t => t.path[b-1]);
  const distance = Math.hypot(p.x-q.x,p.y-q.y,p.z-q.z);
  const diff = p.yaw-q.yaw;
  const heading = Math.abs(Math.atan2(Math.sin(diff),Math.cos(diff)))*180/Math.PI;
  assert(distance <= 2 && heading <= 30);
  assert(pair.eligible && pair.pair.future_3s_different && pair.pair.future_8s_different);
  assert.equal(pair.pair.split,split);
  assert.equal(pair.pair.b,b);
  assert.equal(pair.pair.standard_checkpoint,p.cp);
  assert.equal(pair.pair.once_checkpoint,q.cp);
  assert.equal(digest(A.subarray(0,b)),pair.pair.standard_prefix_sha256);
  assert.equal(digest(B.subarray(0,b)),pair.pair.once_prefix_sha256);
  assert(Math.abs(pair.pair.distance_m-distance)<1e-10);
  assert(Math.abs(pair.pair.heading_deg-heading)<1e-10);
  console.log(name,"at cut",b,"distance (m)",distance,"heading (deg)",heading,
    "prefix and future mismatches (ms)",counts);
}
