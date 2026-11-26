// Mechanism-round proposal operators (log 2026-11-26, "Direction critique"): controls that separate what in the S1 pulse
// proposals (pulse.mjs) matters.
//
//   colored  iCEM-style temporally correlated noise (Pinneri et al. 2020): in a window, add sigma x unit-variance
//            Brownian (1/f^2) noise to the per-frame input value (steering in {-1, 0, 1}, a pedal in {0, 1}) and
//            quantise back. Same window lengths, op mix (steering 0.7 / brake 0.15 / throttle 0.15) and op count as pulse;
//            sigma is set offline so the mean frames changed per candidate matches pulse (not tuned on search results).
//   keymix   Phase 2 random edit operators (edits.mjs) with the key mix matched to pulse's (LEFT 0.35, RIGHT 0.35, DOWN
//            0.15, UP 0.15) and no removal of held throttle (a "remove" drawn on UP becomes a flip).
//   solid    pulse with the PWM period equal to the window: each steer/brake/throttle op writes one solid block of the
//            new duty at the window start instead of a pulse train. Phase ops are unchanged.
// Every operator only writes inside [w0, w1).

import { editWindow, EDIT_PARAMS, pick, poisson } from "./edits.mjs";
import { PULSE_PARAMS, pulseWindow } from "./pulse.mjs";
import { DOWN, LEFT, RIGHT, UP } from "./transcript.mjs";

// sigma frozen offline (tools/polysim/diagnostics/calibrate_colored.mjs) before any search run; see the declaration.
export const COLORED_PARAMS = { windowMs: PULSE_PARAMS.windowMs, sigma: 0.43, // frozen 2026-11-26: mean frames changed 74.0 vs pulse 73.0 over the five base laps
  opProbs: { steer: 0.7, down: 0.15, up: 0.15 }, extraOpsPoissonMean: PULSE_PARAMS.extraOpsPoissonMean };

export const KEYMIX_PARAMS = { ...EDIT_PARAMS,
  key_probs: [[LEFT, 0.35], [RIGHT, 0.35], [DOWN, 0.15], [UP, 0.15]], no_remove_bits: UP };

export const SOLID_PARAMS = { ...PULSE_PARAMS, solid: true };

const uniformInt = (random, lo, hi) => lo + Math.floor(random() * (hi - lo + 1));

/** Standard normal via Box-Muller. */
function gauss(random) {
  const u = Math.max(random(), 1e-12);
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * random());
}

/** Unit-variance, zero-mean Brownian (1/f^2) noise of length n (cumulative sum of white noise, de-meaned, scaled). */
export function brownian(random, n) {
  const x = new Float64Array(n);
  let s = 0;
  for (let i = 0; i < n; i++) { s += gauss(random); x[i] = s; }
  const mean = x.reduce((a, b) => a + b, 0) / n;
  let v = 0;
  for (let i = 0; i < n; i++) { x[i] -= mean; v += x[i] * x[i]; }
  const sd = Math.sqrt(v / n) || 1;
  for (let i = 0; i < n; i++) x[i] /= sd;
  return x;
}

const steerOf = (k) => ((k & LEFT) ? 1 : 0) - ((k & RIGHT) ? 1 : 0);

/** One coloured-noise op on keys within [w0, w1). Returns a description. */
export function coloredOp(random, keys, w0, w1, params = COLORED_PARAMS) {
  const op = pick(random, Object.entries(params.opProbs));
  const len = Math.min(uniformInt(random, params.windowMs[0], params.windowMs[1]), w1 - w0);
  const a = w0 + Math.floor(random() * Math.max(1, w1 - w0 - len + 1));
  const n = brownian(random, len);
  for (let i = 0; i < len; i++) {
    const f = a + i;
    if (op === "steer") {
      const s = Math.max(-1, Math.min(1, Math.round(steerOf(keys[f]) + params.sigma * n[i])));
      keys[f] = (keys[f] & ~(LEFT | RIGHT)) | (s > 0 ? LEFT : s < 0 ? RIGHT : 0);
    } else {
      const bit = op === "down" ? DOWN : UP;
      const on = ((keys[f] & bit) ? 1 : 0) + params.sigma * n[i] >= 0.5;
      keys[f] = on ? keys[f] | bit : keys[f] & ~bit;
    }
  }
  return `colored-${op}@${a}+${len}`;
}

/** 1 + Poisson(mean) coloured-noise ops in [w0, w1). */
export function coloredWindow(random, keys, w0, w1, params = COLORED_PARAMS) {
  const ops = [];
  const count = 1 + poisson(random, params.extraOpsPoissonMean);
  for (let k = 0; k < count; k++) ops.push(coloredOp(random, keys, w0, w1, params));
  return ops;
}

export const keymixWindow = (random, keys, w0, w1) => editWindow(random, keys, w0, w1, KEYMIX_PARAMS);
export const solidWindow = (random, keys, w0, w1) => pulseWindow(random, keys, w0, w1, SOLID_PARAMS);

/** Proposal function by name (search_g1 --proposals). */
export function proposalFor(name) {
  if (name === "pulse") return (r, k, a, b) => pulseWindow(r, k, a, b, PULSE_PARAMS);
  if (name === "random") return (r, k, a, b) => editWindow(r, k, a, b);
  if (name === "colored") return coloredWindow;
  if (name === "keymix") return keymixWindow;
  if (name === "solid") return solidWindow;
  throw new Error(`unknown proposals: ${name}`);
}
export const PROPOSALS = ["pulse", "random", "colored", "keymix", "solid"];
