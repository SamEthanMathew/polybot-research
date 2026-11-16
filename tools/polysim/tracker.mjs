// S0 (horizon-gated search programme, log 2026-11-16): closed-loop feedback tracker around a reference lap.
//
// Feedforward: position-aligned replay of the reference keys (repair.mjs R1).
// Feedback: steering override from the car's error relative to the aligned reference row, in the ground (x, z) plane:
//   e = lateral offset (m, positive = right of the reference tangent) - headingGain * heading error (deg, positive = left).
//   e > deadband  -> steer LEFT  (measured: LEFT moves the car towards negative offset and raises heading)
//   e < -deadband -> steer RIGHT
//   otherwise     -> the reference's own steering bits.
// Throttle and brake bits always come from the reference. With no perturbation the error is 0, so the tracker reproduces the
// reference exactly.

import { LEFT, RIGHT } from "./transcript.mjs";
import { stateHeading, statePosition } from "./repair.mjs";

export const TRACKER_PARAMS = { headingGain: 0.05, deadband: 0.15, search: 60, firstSearch: 4000 };

/** Signed lateral offset (m) of point (px, pz) from the reference at row j; positive = right of the travel direction. */
export function lateralOffset(pos, frames, j, px, pz) {
  const a = Math.max(0, j - 1), b = Math.min(frames - 1, j + 1);
  const tx = pos[3 * b] - pos[3 * a], tz = pos[3 * b + 2] - pos[3 * a + 2];
  const n = Math.hypot(tx, tz);
  if (n === 0) return 0;
  return (tx * (pz - pos[3 * j + 2]) - tz * (px - pos[3 * j])) / n;
}

/** Heading difference in degrees wrapped to (-180, 180]. */
export function headingError(car, ref) {
  let d = car - ref;
  while (d > 180) d -= 360;
  while (d <= -180) d += 360;
  return d;
}

/** Steering decision from the error signal: LEFT, RIGHT or null (keep the reference steering). */
export function steerFor(offset, headErr, { headingGain, deadband }) {
  const e = offset - headingGain * headErr;
  if (e > deadband) return LEFT;
  if (e < -deadband) return RIGHT;
  return null;
}

/** Tracker policy (frame, state) -> key bits around reference trace `ref` (from repair.referenceTrace). */
export function trackerPolicy(ref, params = TRACKER_PARAMS) {
  const p = { ...TRACKER_PARAMS, ...params };
  let offset = 0;
  let initialised = false;
  const q = new Float64Array(3);
  return (frame, state) => {
    if (!state) return ref.keys[frame];
    statePosition(state, q);
    const expected = frame - 1 + offset;
    const width = initialised ? p.search : p.firstSearch;
    initialised = true;
    let best = expected;
    let bestD = Infinity;
    const lo = Math.max(0, expected - width), hi = Math.min(ref.frames - 1, expected + width);
    for (let j = lo; j <= hi; j++) {
      const dx = ref.pos[3 * j] - q[0], dy = ref.pos[3 * j + 1] - q[1], dz = ref.pos[3 * j + 2] - q[2];
      const d = dx * dx + dy * dy + dz * dz;
      if (d < bestD) { bestD = d; best = j; }
    }
    offset = best - (frame - 1);
    const bits = ref.keys[Math.min(best + 1, ref.keys.length - 1)];
    if (bestD === 0) return bits;
    const steer = steerFor(lateralOffset(ref.pos, ref.frames, best, q[0], q[2]),
      headingError(stateHeading(state), ref.heading[best]), p);
    return steer === null ? bits : (bits & ~(LEFT | RIGHT)) | steer;
  };
}
