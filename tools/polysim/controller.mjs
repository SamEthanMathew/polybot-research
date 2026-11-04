// Learned closed-loop repair controller (Phase 3 arm A3; design in docs/research/learned-repair.md).
//
// One feature function is shared by data generation and inference, so training and
// deployment can never disagree. Features describe the car relative to the reference lap
// at the aligned index j (nearest reference position), plus the reference's upcoming keys
// and our own recent keys. The model is a small MLP over 16 key combinations, evaluated in
// plain JS from exported JSON weights.

import { alignIndex, stateHeading, statePosition, stateSpeed } from "./repair.mjs";

export const FEATURE_VERSION = 1;
const UPCOMING = [1, 20, 40, 60, 80, 100, 130, 160, 200]; // ms ahead on the reference for its key state
export const FEATURE_SIZE = 14 + 4 * UPCOMING.length + 4 + 1;

function wrapDeg(d) { return ((d + 540) % 360) - 180; }

/** Pitch/roll (degrees) and wheel data straight from the state record. */
function attitudeAndWheels(state) {
  const bytes = new Uint8Array(state);
  const view = new DataView(state);
  const finished = (bytes[11] & 2) !== 0;
  let o = (finished ? 17 : 14) + 12;
  const x = view.getFloat32(o, true), y = view.getFloat32(o + 4, true), z = view.getFloat32(o + 8, true), w = view.getFloat32(o + 12, true);
  o += 16;
  const pitch = Math.asin(Math.max(-1, Math.min(1, 2 * (y * z - w * x)))) * 180 / Math.PI;
  const roll = Math.asin(Math.max(-1, Math.min(1, 2 * (x * y + w * z)))) * 180 / Math.PI;
  const impulses = bytes[o]; o += 1 + 4 * impulses;
  const flags = bytes[11];
  const contacts = [8, 16, 32, 64].map((m) => ((flags & m) ? 1 : 0));
  for (const c of contacts) if (c) o += 24;
  const suspension = [0, 1, 2, 3].map((k) => view.getFloat32(o + 4 * k, true)); o += 16;
  o += 16; // suspension velocities
  o += 16; // wheel rotations
  const skid = [0, 1, 2, 3].map((k) => view.getFloat32(o + 4 * k, true)); o += 16;
  const steering = view.getFloat32(o, true);
  return { pitch, roll, contacts, suspension, skid, steering };
}

/**
 * Features for the decision at ``frame`` given the latest ``state`` (after frame ticks),
 * the reference trace ``ref`` and our recent applied keys. ``guess`` is the previous aligned
 * index (or frame - 1). Returns { features, j }.
 */
export function controllerFeatures(state, ref, frame, guess, recentKeys, out = new Float32Array(FEATURE_SIZE)) {
  const p = statePosition(state);
  const { j, dist } = alignIndex(ref, p, guess, 300);
  const h = stateHeading(state);
  const hr = ref.heading[j] * Math.PI / 180;
  const dx = p[0] - ref.pos[3 * j], dy = p[1] - ref.pos[3 * j + 1], dz = p[2] - ref.pos[3 * j + 2];
  // Reference-frame offsets: forward along the reference heading, left = +x when heading +z.
  const forward = dx * Math.sin(hr) + dz * Math.cos(hr);
  const left = dx * Math.cos(hr) - dz * Math.sin(hr);
  const a = attitudeAndWheels(state);
  let i = 0;
  out[i++] = (frame - 1 - j) / 50; // lag (ms / 50)
  out[i++] = left;
  out[i++] = forward;
  out[i++] = dy;
  out[i++] = Math.min(dist, 20) / 5;
  out[i++] = (stateSpeed(state) - ref.speed[j]) / 5;
  out[i++] = stateSpeed(state) / 100;
  out[i++] = wrapDeg(h - ref.heading[j]) / 10;
  out[i++] = a.pitch / 20;
  out[i++] = a.roll / 20;
  out[i++] = a.steering * 4;
  out[i++] = a.contacts.reduce((s, c) => s + c, 0) / 4;
  out[i++] = (a.skid[0] + a.skid[1]) / 2;
  out[i++] = (a.skid[2] + a.skid[3]) / 2;
  for (const ahead of UPCOMING) {
    const k = ref.keys[Math.min(j + ahead, ref.keys.length - 1)];
    out[i++] = k & 1 ? 1 : 0; out[i++] = k & 2 ? 1 : 0; out[i++] = k & 4 ? 1 : 0; out[i++] = k & 8 ? 1 : 0;
  }
  const last = recentKeys[recentKeys.length - 1] ?? 0;
  out[i++] = last & 1 ? 1 : 0; out[i++] = last & 2 ? 1 : 0; out[i++] = last & 4 ? 1 : 0; out[i++] = last & 8 ? 1 : 0;
  let same = 0;
  for (let q = recentKeys.length - 1; q >= 0 && recentKeys[q] === last && same < 100; q--) same++;
  out[i++] = same / 100; // how long the current key state has been held (capped at 100 ms)
  return { features: out, j };
}

/** Plain-JS MLP from exported weights: { layers: [{w: [out][in], b: [out]}...], version }. */
export function loadMlp(json) {
  if (json.feature_version !== FEATURE_VERSION) throw new Error("controller feature version mismatch");
  const layers = json.layers.map((l) => ({ w: l.w.map((row) => Float32Array.from(row)), b: Float32Array.from(l.b) }));
  const buffers = layers.map((l) => new Float32Array(l.b.length));
  return (x) => {
    let input = x;
    layers.forEach((l, li) => {
      const outBuf = buffers[li];
      for (let o = 0; o < l.b.length; o++) {
        let s = l.b[o];
        const row = l.w[o];
        for (let k = 0; k < row.length; k++) s += row[k] * input[k];
        outBuf[o] = li < layers.length - 1 ? Math.max(0, s) : s;
      }
      input = outBuf;
    });
    let best = 0;
    for (let o = 1; o < input.length; o++) if (input[o] > input[best]) best = o;
    return best; // key bits (argmax over the 16 combinations)
  };
}

/** Policy (frame, state) -> key bits using the MLP; decides every ``holdMs`` ms. */
export function controllerPolicy(ref, mlp, { holdMs = 1 } = {}) {
  let guess = null;
  let current = 0;
  const recent = [];
  const feats = new Float32Array(FEATURE_SIZE);
  return (frame, state) => {
    if (!state) return ref.keys[frame];
    if (guess === null) guess = alignIndex(ref, statePosition(state), frame - 1, 4000).j;
    if (frame % holdMs === 0) {
      const { j } = controllerFeatures(state, ref, frame, guess, recent, feats);
      guess = j;
      current = mlp(feats);
    }
    recent.push(current);
    if (recent.length > 100) recent.shift();
    return current;
  };
}
