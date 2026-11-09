// Downstream repair after an input edit (Phase 3 pilot V1).
//
// R0 open-loop: replay the reference transcript at the same frame numbers.
// R1 position-aligned replay: at every tick, find the reference state nearest to the
//    car's current position (searching around the current time offset) and apply the
//    key state the reference applied next from there. With no edit this reproduces
//    the reference exactly.
// R2 local repair: bruteforce a short window after the edit (candidates continue with
//    R1 afterwards) and keep the fastest finish.

import { CONTROLS } from "./transcript.mjs";
import { editWindow } from "./edits.mjs";

/** Position (x, y, z) from a 227-byte state record. */
export function statePosition(state, out = new Float64Array(3)) {
  const bytes = new Uint8Array(state);
  const view = new DataView(state);
  const offset = (bytes[11] & 2) ? 17 : 14;
  out[0] = view.getFloat32(offset, true);
  out[1] = view.getFloat32(offset + 4, true);
  out[2] = view.getFloat32(offset + 8, true);
  return out;
}

/** Speed (m/s) from a state record. */
export function stateSpeed(state) {
  return new DataView(state).getFloat32(7, true) / 3.6;
}

/** Heading (degrees, from the car's forward axis projected on the ground plane). */
export function stateHeading(state) {
  const bytes = new Uint8Array(state);
  const view = new DataView(state);
  const o = ((bytes[11] & 2) ? 17 : 14) + 12;
  const x = view.getFloat32(o, true), y = view.getFloat32(o + 4, true), z = view.getFloat32(o + 8, true), w = view.getFloat32(o + 12, true);
  return Math.atan2(2 * (x * z + w * y), 1 - 2 * (x * x + y * y)) * 180 / Math.PI;
}

/** Next-checkpoint index from a state record. */
export function stateCheckpoint(state) {
  const bytes = new Uint8Array(state);
  const offset = (bytes[11] & 2) ? 15 : 12;
  return bytes[offset] | (bytes[offset + 1] << 8);
}

/** Run the reference transcript once and keep everything the repair methods need. */
export function referenceTrace(sim, track, keys, frames) {
  const car = sim.createCar(track);
  const pos = new Float64Array(frames * 3);
  const speed = new Float64Array(frames); // m/s, from the state record
  const heading = new Float64Array(frames); // degrees
  const p = new Float64Array(3);
  const crossings = [];
  let next = 0;
  while (!car.hasFinished && car.frames < frames + 10) {
    const state = sim.step(car, CONTROLS[keys[car.frames]]);
    statePosition(state, p);
    pos.set(p, (car.frames - 1) * 3);
    speed[car.frames - 1] = stateSpeed(state);
    heading[car.frames - 1] = stateHeading(state);
    const cp = stateCheckpoint(state);
    while (cp > next) { crossings[next] = car.frames; next += 1; }
  }
  sim.deleteCar(car);
  if (car.frames !== frames) throw new Error(`reference finished at ${car.frames}, expected ${frames}`);
  return { keys, frames, pos, speed, heading, crossings };
}

/**
 * Drive ``car`` from its current frame to the finish with ``policy`` (frame, state) -> key bits,
 * recording the applied keys into ``applied``. Stops at ``limit`` frames or when a
 * checkpoint is reached later than ``cpLimits[k]``.
 */
export function drive(sim, car, policy, applied, limit, cpLimits = null) {
  let ticks = 0;
  let next = car.state ? stateCheckpoint(car.state) : 0;
  while (!car.hasFinished && car.frames < limit) {
    const bits = policy(car.frames, car.state);
    applied[car.frames] = bits;
    const state = sim.step(car, CONTROLS[bits]);
    ticks += 1;
    const cp = stateCheckpoint(state);
    if (cp > next) next = cp;
    if (cpLimits && next < cpLimits.length && car.frames > cpLimits[next]) break;
  }
  return { finished: car.hasFinished, frames: car.frames, ticks };
}

export const openLoop = (ref) => (frame) => ref.keys[Math.min(frame, ref.keys.length - 1)];

/** Position-aligned replay policy (R1). ``search`` = frames either side of the current offset. */
export function alignedReplay(ref, search = 60, firstSearch = 4000) {
  let offset = 0;
  let initialised = false;
  const p = new Float64Array(3);
  return (frame, state) => {
    if (!state) return ref.keys[frame];
    statePosition(state, p);
    const expected = frame - 1 + offset; // reference row matching the current state
    // The first lookup searches widely: the car may already be far off the reference timing.
    const width = initialised ? search : firstSearch;
    initialised = true;
    let best = expected;
    let bestD = Infinity;
    const lo = Math.max(0, expected - width);
    const hi = Math.min(ref.frames - 1, expected + width);
    for (let j = lo; j <= hi; j++) {
      const dx = ref.pos[3 * j] - p[0], dy = ref.pos[3 * j + 1] - p[1], dz = ref.pos[3 * j + 2] - p[2];
      const d = dx * dx + dy * dy + dz * dz;
      if (d < bestD) { bestD = d; best = j; }
    }
    offset = best - (frame - 1);
    return ref.keys[Math.min(best + 1, ref.keys.length - 1)];
  };
}

/**
 * R2: from a savestate at frame ``w1`` (after the edit), try ``candidates`` random edits
 * to the R1 continuation within [w1, w1 + windowMs), continuing with R1 afterwards.
 * Candidate 0 is the unmodified R1 continuation. Returns the fastest finish found.
 */
export function localRepair(sim, car, save, ref, r1Applied, w1, random, { candidates = 40, windowMs = 1500, limit, cpLimits }) {
  let best = null;
  let ticks = 0;
  const keys = new Uint8Array(r1Applied.length);
  const applied = new Uint8Array(r1Applied.length);
  for (let c = 0; c <= candidates; c++) {
    keys.set(r1Applied);
    const ops = c === 0 ? [] : editWindow(random, keys, w1, Math.min(w1 + windowMs, ref.frames - 50));
    sim.restore(save, car);
    applied.set(keys);
    const r1 = alignedReplay(ref);
    const end = w1 + windowMs;
    const policy = (frame, state) => (frame < end ? keys[frame] : r1(frame, state));
    const bound = best ? Math.min(limit, best.frames - 1) : limit;
    const result = drive(sim, car, policy, applied, bound, cpLimits);
    ticks += result.ticks;
    if (result.finished && (!best || result.frames < best.frames)) {
      best = { frames: result.frames, keys: applied.slice(0, result.frames + 10), ops, candidate: c };
    }
  }
  return { best, ticks };
}

/** Nearest reference row to position ``p`` within ``width`` rows of ``guess``. */
export function alignIndex(ref, p, guess, width) {
  let best = guess;
  let bestD = Infinity;
  const lo = Math.max(0, guess - width);
  const hi = Math.min(ref.frames - 1, guess + width);
  for (let j = lo; j <= hi; j++) {
    const dx = ref.pos[3 * j] - p[0], dy = ref.pos[3 * j + 1] - p[1], dz = ref.pos[3 * j + 2] - p[2];
    const d = dx * dx + dy * dy + dz * dz;
    if (d < bestD) { bestD = d; best = j; }
  }
  return { j: best, dist: Math.sqrt(bestD) };
}

/**
 * R3 rolling repair: drive in segments; at each segment boundary try ``candidates`` random
 * edits to the R1 continuation over the segment, look ``horizon`` ms past it with R1, score
 * the end state by time lag behind the reference at its position (being ahead earns
 * nothing: the repair tracks the reference; gaining time is the outer search's job) plus
 * ``metrePenaltyMs`` per metre off the reference line, commit the best segment and continue.
 * The 3 s horizon covers the longest Summer 5 flight (2.45 s at jump 2). A candidate that
 * finishes inside the lookahead scores by its finish frame.
 */
export function rollingRepair(sim, car, ref, random, {
  segment = 1500, horizon = 3000, candidates = 16, metrePenaltyMs = 100, speedPenaltyMs = 0, headingPenaltyMs = 0,
  limit, cpLimits, applied, refSelector = null, shouldStop = null, onTicks = null, objective = "track",
  onSegment = null, proposer = null, editParams = undefined, candidatesAt = null,
}) {
  // candidatesAt (optional, item 13 `m1-σ`): s0 -> candidate count for that segment. Unset = ``candidates`` everywhere.
  // proposer (optional, Phase 4 P4b): after the base continuation is known, returns the segment's edited
  // candidates [{keys, ops}] (or null = plain random edits). editParams (optional): edit operator parameters
  // for plain random edits (default: Phase 2 EDIT_PARAMS). Both unset = the original M1 behaviour.
  // onSegment (optional, read-only): receives each segment's candidates and winner for logging. It must not
  // consume randomness or alter control flow (behaviour-neutral; checked by tools/polysim/check_m1_logging.mjs).
  // objective "track": being ahead of the reference earns nothing (repair). "time": lag can be negative,
  // so the search minimises time (M1 forward receding-horizon search); penalties keep it near the line.
  const baseRef = ref;
  let ticks = 0;
  let reported = 0; // ticks already passed to onTicks (live budget accounting)
  const p = new Float64Array(3);
  const scratch = new Uint8Array(applied.length);
  let segments = 0;
  while (!car.hasFinished && car.frames < limit) {
    if (onTicks) { onTicks(ticks - reported); reported = ticks; }
    if (shouldStop && shouldStop()) break; // budget exhausted: abort (reported as not finished)
    // Optionally switch the tracked reference by state (V2: donor lap inside a section, WR after it).
    ref = refSelector && car.state ? refSelector(car.state) : baseRef;
    const s0 = car.frames;
    const s1 = Math.min(s0 + segment, limit);
    const save = sim.snapshot(car);
    const base = new Uint8Array(applied.length);
    base.set(applied);
    // Base continuation: R1 over segment + horizon.
    let best = null;
    const segLog = onSegment ? [] : null;
    const startState = car.state;
    let proposed = null;
    const nCand = candidatesAt ? candidatesAt(s0) : candidates;
    for (let c = 0; c <= nCand; c++) {
      sim.restore(save, car);
      scratch.set(base);
      if (c === 0) {
        const r1 = alignedReplay(ref);
        const r = drive(sim, car, r1, scratch, Math.min(s1 + horizon, limit), cpLimits);
        ticks += r.ticks;
        base.set(scratch.subarray(s0, s1), s0); // base segment keys for mutation
        if (proposer) proposed = proposer({ s0, s1, base, state: startState, ref, random, count: nCand });
      } else {
        let ops;
        if (proposed && proposed[c - 1]) {
          scratch.set(proposed[c - 1].keys, s0);
          ops = proposed[c - 1].ops;
        } else ops = editWindow(random, scratch, s0, s1, editParams);
        if (segLog) segLog.push({ c, ops });
        const segKeys = scratch.slice(s0, s1);
        const r1 = alignedReplay(ref);
        const policy = (frame, state) => (frame < s1 ? segKeys[frame - s0] : r1(frame, state));
        const r = drive(sim, car, policy, scratch, Math.min(s1 + horizon, limit), cpLimits);
        ticks += r.ticks;
      }
      let score;
      if (car.hasFinished) score = car.frames - ref.frames - 1e6; // finishing beats any lag score
      else if (!car.state || car.frames < Math.min(s1 + horizon, limit)) score = Infinity; // aborted (behind a checkpoint deadline)
      else {
        statePosition(car.state, p);
        const { j, dist } = alignIndex(ref, p, car.frames - 1, 4000);
        const lag = car.frames - 1 - j;
        score = (objective === "time" ? lag : Math.max(0, lag)) + metrePenaltyMs * dist;
        if (speedPenaltyMs) score += speedPenaltyMs * Math.max(0, ref.speed[j] - stateSpeed(car.state));
        if (headingPenaltyMs) {
          const dh = Math.abs(((stateHeading(car.state) - ref.heading[j] + 540) % 360) - 180);
          score += headingPenaltyMs * dh;
        }
      }
      if (!best || score < best.score) best = { score, keys: scratch.slice(s0, s1), candidate: c };
      if (segLog) {
        if (c === 0) segLog.push({ c: 0, ops: [] });
        segLog[segLog.length - 1].score = score;
      }
    }
    if (onSegment) onSegment({ s0, s1, state: startState, base, candidates: segLog, winner: best.candidate,
      winnerScore: best.score, committed: Number.isFinite(best.score) });
    if (!Number.isFinite(best.score)) { sim.restore(save, car); break; }
    // Commit the best segment.
    sim.restore(save, car);
    for (let f = s0; f < s1 && !car.hasFinished; f++) {
      applied[f] = best.keys[f - s0];
      sim.step(car, CONTROLS[applied[f]]);
      ticks += 1;
    }
    segments += 1;
  }
  if (onTicks) onTicks(ticks - reported);
  return { finished: car.hasFinished, frames: car.frames, ticks, segments };
}

/** Score an end state: lag behind ``wr`` at the car's position (being ahead earns nothing)
 * plus deviation, speed deficit and heading error relative to the tracked reference ``ref``. */
function scoreAgainst(car, wr, ref, end, opts, p) {
  if (car.hasFinished) return car.frames - wr.frames - 1e6;
  if (!car.state || car.frames < end) return Infinity;
  statePosition(car.state, p);
  const lag = Math.max(0, car.frames - 1 - alignIndex(wr, p, car.frames - 1, 4000).j);
  const a = alignIndex(ref, p, car.frames - 1, 4000);
  let score = lag + opts.metrePenaltyMs * a.dist;
  score += opts.speedPenaltyMs * Math.max(0, ref.speed[a.j] - stateSpeed(car.state));
  score += opts.headingPenaltyMs * Math.abs(((stateHeading(car.state) - ref.heading[a.j] + 540) % 360) - 180);
  return score;
}

/**
 * R4 retrieval repair: like R3 but tracks the nearest of several human laps instead of only
 * the WR. At each segment: rank ``refs`` by distance (plus speed difference) to the car,
 * replay-track each of the ``nearest`` closest (position-aligned), keep the best-scoring
 * reference, then try ``candidates - nearest`` random edits of its segment keys (tracking it
 * afterwards). Equal rollout count to R3 with the same ``candidates``.
 */
export function rollingRepairMulti(sim, car, refs, wr, random, {
  segment = 1000, horizon = 3000, nearest = 8, candidates = 32, metrePenaltyMs = 100, speedPenaltyMs = 20,
  headingPenaltyMs = 5, limit, cpLimits, applied,
}) {
  const opts = { metrePenaltyMs, speedPenaltyMs, headingPenaltyMs };
  let ticks = 0;
  const p = new Float64Array(3);
  const scratch = new Uint8Array(applied.length);
  let segments = 0;
  const refUse = new Map();
  while (!car.hasFinished && car.frames < limit) {
    const s0 = car.frames;
    const s1 = Math.min(s0 + segment, limit);
    const end = Math.min(s1 + horizon, limit);
    const save = sim.snapshot(car);
    statePosition(car.state, p);
    const v = stateSpeed(car.state);
    const ranked = refs.map((ref, i) => {
      const a = alignIndex(ref, p, car.frames - 1, 4000);
      return { i, d: a.dist + 0.5 * Math.abs(ref.speed[a.j] - v) };
    }).sort((x, y) => x.d - y.d).slice(0, nearest);
    let best = null;
    for (const { i } of ranked) {
      sim.restore(save, car);
      scratch.set(applied);
      const r = drive(sim, car, alignedReplay(refs[i]), scratch, end, cpLimits);
      ticks += r.ticks;
      const score = scoreAgainst(car, wr, refs[i], end, opts, p);
      if (!best || score < best.score) best = { score, ref: i, keys: scratch.slice(s0, s1) };
    }
    const baseKeys = best.keys;
    for (let c = 0; c < candidates - nearest; c++) {
      sim.restore(save, car);
      scratch.set(applied);
      scratch.set(baseKeys, s0);
      editWindow(random, scratch, s0, s1);
      const segKeys = scratch.slice(s0, s1);
      const track = alignedReplay(refs[best.ref]);
      const policy = (frame, state) => (frame < s1 ? segKeys[frame - s0] : track(frame, state));
      const r = drive(sim, car, policy, scratch, end, cpLimits);
      ticks += r.ticks;
      const score = scoreAgainst(car, wr, refs[best.ref], end, opts, p);
      if (score < best.score) best = { score, ref: best.ref, keys: segKeys };
    }
    if (!Number.isFinite(best.score)) { sim.restore(save, car); break; }
    sim.restore(save, car);
    for (let f = s0; f < s1 && !car.hasFinished; f++) {
      applied[f] = best.keys[f - s0];
      sim.step(car, CONTROLS[applied[f]]);
      ticks += 1;
    }
    refUse.set(best.ref, (refUse.get(best.ref) ?? 0) + 1);
    segments += 1;
  }
  return { finished: car.hasFinished, frames: car.frames, ticks, segments, refs_used: Object.fromEntries(refUse) };
}
