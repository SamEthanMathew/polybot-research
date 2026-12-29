// Independent playback, alignment and scoring. The shared modules below provide
// only physics, transcript decoding, the RNG and the Pulse mutation primitive.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {rng} from "./polysim/edits.mjs";
import {loadMessage, loadSim} from "./polysim/polysim.mjs";
import {pulseWindow} from "./polysim/pulse.mjs";
import {CONTROLS, fromRecording} from "./polysim/transcript.mjs";

const read = file => JSON.parse(readFileSync(file, "utf8"));
export const hash = bytes => createHash("sha256").update(bytes).digest("hex");
export const stateBody = car => hash(new Uint8Array(car.state).subarray(4));
const tracks = ["desert-1", "summer-5", "summer-7", "winter-3", "winter-5"];

// Skip the optional three-byte finish time in the simulator record.
function checkpointOffset(view) {
  return 12 + ((view.getUint8(11) & 2) ? 3 : 0);
}

export function pending(car) {
  const view = new DataView(car.state);
  return view.getUint16(checkpointOffset(view), true);
}

function fields(state) {
  const view = new DataView(state);
  const base = checkpointOffset(view) + 2;
  const at = i => view.getFloat32(base + 4*i, true);
  const qx = at(3), qy = at(4), qz = at(5), qw = at(6);
  const angle = Math.atan2(2*(qx*qz + qw*qy), 1 - 2*(qx*qx + qy*qy));
  return {x:at(0), y:at(1), z:at(2), heading:angle*180/Math.PI, speed:view.getFloat32(7,true)/3.6};
}

export function closest(points, position, centre, radius) {
  const last = Math.min(centre + radius, points.length - 1);
  let row = -1, squared = Infinity;
  for (let i = Math.max(0, centre - radius); i <= last; i++) {
    const current = points[i];
    const x = position.x - current.x, y = position.y - current.y, z = position.z - current.z;
    const d = x*x + y*y + z*z;
    if (d < squared) {
      squared = d;
      row = i;
    }
  }
  assert(row >= 0, "no reference position");
  return {row, distance:Math.sqrt(squared)};
}

export function metrics(car, ref) {
  const t = car.frames - 1, here = fields(car.state);
  const {row, distance} = closest(ref.points, here, t, 4000);
  const prior = ref.points[row];
  const heading = Math.abs((here.heading - prior.heading + 540) % 360 - 180);
  const deficit = prior.speed - here.speed, lag = t - row;
  const value = lag + 100*distance + 20*Math.max(0, deficit) + 5*heading;
  assert(Number.isFinite(value));
  return {distance, heading, lag, speed_deficit:deficit, value};
}

export function scoreEnd(car, ref, end) {
  if (car.hasFinished) return car.frames - ref.t - 1_000_000;
  return car.frames < end ? null : metrics(car, ref).value;
}

export function choose(slots) {
  let best = -1, low = Infinity;
  for (const s of slots) {
    if (s.score !== null && s.score < low) {
      best = s.index;
      low = s.score;
    }
  }
  return best;
}

export function environmentClock() {
  const cpu = process.cpuUsage(), then = performance.now();
  return () => {
    const used = process.cpuUsage(cpu);
    return {cpu_us:used.user + used.system, wall_ms:Math.round(performance.now() - then)};
  };
}

// One reference drive per job. Guard the total at the step interface.
export async function openJob({pair, receiver, mode, cutoff, max_steps}) {
  const {track:name, seed, worker, split} = pair;
  const trackIndex = tracks.indexOf(name);
  assert(trackIndex >= 0 && [0,1000].includes(split));
  assert(["standard","once"].includes(receiver) && ["exchange","own"].includes(mode));
  assert(["legacy","disabled"].includes(cutoff) && Number.isSafeInteger(max_steps));
  const audit = read("results/research/acg-audit/replay.json");
  const folder = ".cache/polytrack/" + audit.game;
  assert.equal(process.version, audit.node);
  const sim = await loadSim(folder);
  sim.init(loadMessage(folder + "/init.json"));
  const track = loadMessage(folder + "/tracks/" + name + ".json");
  const tas = read("runs/tas/" + name + ".json");
  const lap = tas.entries.at(-1);
  const t = lap.frames, limit = t + 300, b = split + 1000, stop = b + 8000;
  assert.equal(tas.source_commit, audit.tas_commit);
  assert.equal(t, audit.tracks[name].tas.at(-1).frames);
  assert(t === Math.max(...tas.entries.map(l => l.frames)) && stop+4000 < limit);
  const reference = fromRecording(sim, lap.recording, t, 60000-t);
  const prefix = new Uint8Array(stop);
  for (const side of ["standard","once"]) {
    const source = pair[side];
    assert(source.finish_ms > stop && source.finish_ms <= limit);
    const raw = fromRecording(sim, source.recording, source.finish_ms, 0);
    assert.equal(hash(raw), source.input_sha256);
    if (side === receiver) prefix.set(raw.subarray(0, b));
    if ((side === receiver) === (mode === "own")) prefix.set(raw.subarray(b, stop), b);
  }
  let ticks = 0;
  const create = () => {
    const c = sim.createCar(track);
    assert(c.frames === 0 && !c.hasFinished);
    return c;
  };
  const dispose = c => sim.deleteCar(c);
  function step(c, bits) {
    assert(++ticks <= max_steps, "simulation bound exceeded");
    sim.step(c, CONTROLS[bits]);
    return pending(c);
  }
  const points = [], crossings = [], c = create();
  for (let i = 0; i < t; i++) {
    assert(!c.hasFinished);
    const cp = step(c, reference[i]);
    points.push(fields(c.state));
    while (crossings.length < cp) crossings.push(c.frames);
  }
  assert(c.hasFinished && c.frames === t);
  dispose(c);
  assert.deepEqual(crossings, audit.tracks[name].tas.at(-1).crossings);
  const deadlines = crossings.map(u => u + 2000);
  const stream = 280000000 + trackIndex*100000 + seed*1000 + worker;
  const generator = rng(stream);
  let draws = 0;
  const random = () => { draws++; return generator(); };
  const edit = template => {
    // Pulse only accesses this bounded slice. Use local coordinates and a new
    // template copy for each mutation, including the skipped decisions.
    const part = template.slice();
    pulseWindow(random, part, 0, part.length);
    return part;
  };
  for (let tick = 0; tick < stop; tick += 1000) {
    const untouched = reference.subarray(tick,tick+1000);
    for (let k = 0; k < 128; k++) edit(untouched);
  }
  const ref = {reference, points, crossings, deadlines, t};
  const info = {stream, b, stop, base_ms:t, draws, prefix_sha256:hash(prefix.subarray(0,b)),
    lock_sha256:hash(prefix.subarray(b)), reference_crossings:crossings};
  return {sim, ref, limit, stop, prefix, guard:cutoff === "legacy", edit, info,
    create, dispose, step, get ticks() {return ticks;}, get draws() {return draws;}};
}

// Count strict violations using crossings themselves, independently of the
// historical guard. The guard inspects the updated next-unpassed checkpoint.
export function advance(job, car, end, action, guard, crossed = []) {
  let cp = car.state === null ? 0 : pending(car);
  const deadlines = job.ref.deadlines;
  while (car.frames < end && !car.hasFinished) {
    const after = job.step(car, action(car.frames));
    if (after !== cp) {
      assert(after > cp && after <= deadlines.length);
      while (cp < after) crossed.push({cp:cp++, frame:car.frames});
    }
    if (guard && cp < deadlines.length && car.frames > deadlines[cp]) break;
  }
  return crossed;
}

export function observation(job, car) {
  const cp = pending(car), at = car.frames, cutoff = job.ref.deadlines[cp] ?? null;
  return {at, cp, cutoff, late:cutoff !== null && at > cutoff};
}

export function handoff(job, car) {
  const crossings = advance(job, car, job.stop, i => job.prefix[i], job.guard);
  const initial = observation(job, car);
  const early = job.guard && initial.late;
  assert(!car.hasFinished && (early || car.frames === job.stop));
  const release = early ? null : metrics(car, job.ref);
  return {initial, release, crossings, body_sha256:stateBody(car)};
}

// Each new call starts a fresh alignment if and when it needs reference
// following. Slot zero retains the unplayed part of the reference template.
export function rollout(job, car, index, actionEnd, end, template) {
  const start = car.frames, {ref} = job;
  const segment = index === 0 ? ref.reference.slice(start, actionEnd) : job.edit(template);
  let previous = null;
  const control = frame => {
    if (index !== 0 && frame < actionEnd) return segment[frame-start];
    const first = previous === null;
    const centre = first ? frame-1 : previous+1;
    previous = closest(ref.points, fields(car.state), centre, first ? 4000 : 60).row;
    const key = ref.reference[previous+1];
    if (frame < actionEnd) segment[frame-start] = key;
    return key;
  };
  const crossings = advance(job, car, end, control, job.guard);
  const seen = observation(job, car);
  const score = scoreEnd(car, ref, end);
  const timedOut = job.guard && seen.late && !car.hasFinished;
  assert(score !== null || (timedOut && car.frames < end));
  const used = Math.min(car.frames, actionEnd) - start;
  const unplayed = segment.length - used;
  if (index === 0 && unplayed > 0) {
    assert.equal(Buffer.compare(segment.subarray(used), ref.reference.subarray(start+used,actionEnd)), 0);
  }
  const slot = {index, ...seen, crossings, score, endpoint_expiry:timedOut && car.frames === end,
    finish:car.hasFinished, used, body_sha256:stateBody(car),
    segment_sha256:hash(segment), executed_sha256:hash(segment.subarray(0,used))};
  return {slot, segment};
}

export function partition(items) {
  // Byte comparisons within a pool avoid treating syntactically distinct
  // mutation requests as distinct inputs. Never emit the bytes.
  const representatives = [];
  return items.map(value => {
    const i = representatives.findIndex(earlier => Buffer.compare(earlier, value) === 0);
    if (i !== -1) return i;
    return representatives.push(value)-1;
  });
}

export function poolData(slots, segments) {
  assert(slots.length === 129 && segments.length === 129);
  const planned = partition(segments);
  const effective = partition(segments.map((s,i) => s.subarray(0,slots[i].used)));
  const selected = choose(slots);
  const equal = selected < 0 ? 0 : slots.filter(s => s.score === slots[selected].score).length;
  return {
    slots:slots.length, winner:selected, finite:slots.filter(s => s.score !== null).length,
    tied_minima:equal, endpoint_expiries:slots.filter(s => s.endpoint_expiry).length,
    template_ticks:slots[0].used, planned_count:new Set(planned).size,
    executed_count:new Set(effective).size,
    unchanged_planned:planned.slice(1).filter(i => i === 0).length,
    unchanged_executed:effective.slice(1).filter(i => i === 0).length,
    tail_only:effective.filter((e,i) => e === 0 && planned[i] !== 0).length,
    pool_sha256:hash(JSON.stringify(slots)),
  };
}
