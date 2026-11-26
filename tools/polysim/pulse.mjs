// S1 pulse-pattern proposals (horizon-gated search programme, log 2026-11-16).
//
// TAS laps steer by pulsing (34–63 steering changes per second, log "S0 development"), so these operators change pulse
// patterns rather than flipping single key runs:
//   steer  re-modulate steering in a window: s = duty(LEFT) - duty(RIGHT) in [-1, 1]; s' = clip(s + delta); regenerate
//          as PWM of LEFT (s' > 0) or RIGHT (s' < 0) with period P and carried rounding error (sum-up rounding).
//   phase  shift the steering pattern inside a window by +-1..phaseMs ticks.
//   down / up  re-modulate the brake or throttle duty in a window the same way.
// Every operator changes many frames at once and keeps the window's average input close to the original.

import { pick, poisson } from "./edits.mjs";
import { DOWN, LEFT, RIGHT, UP } from "./transcript.mjs";

export const PULSE_PARAMS = { windowMs: [50, 500], periodMs: [4, 40], dutyDelta: 0.3, phaseMs: 5,
  opProbs: { steer: 0.5, phase: 0.2, down: 0.15, up: 0.15 }, extraOpsPoissonMean: 0.5 };

/** Fraction of frames in [a, b) where `bit` is pressed. */
export function duty(keys, bit, a, b) {
  let on = 0;
  for (let f = a; f < b; f++) on += (keys[f] & bit) !== 0;
  return b > a ? on / (b - a) : 0;
}

/** Write `bit` over [a, b) as PWM with duty d and period P; the rounding error carries across periods. */
export function modulate(keys, bit, a, b, d, period) {
  let carry = 0;
  for (let s = a; s < b; s += period) {
    const len = Math.min(period, b - s);
    const want = d * len + carry;
    const on = Math.max(0, Math.min(len, Math.round(want)));
    carry = want - on;
    for (let f = s; f < s + len; f++) keys[f] = f - s < on ? keys[f] | bit : keys[f] & ~bit;
  }
}

/** Steering value in [-1, 1] over [a, b). */
export function steerValue(keys, a, b) {
  return duty(keys, LEFT, a, b) - duty(keys, RIGHT, a, b);
}

/** Rewrite steering over [a, b) to value s (PWM of one key, the other released). */
export function setSteer(keys, a, b, s, period) {
  const [on, off] = s >= 0 ? [LEFT, RIGHT] : [RIGHT, LEFT];
  for (let f = a; f < b; f++) keys[f] &= ~off;
  modulate(keys, on, a, b, Math.abs(s), period);
}

/** Shift the pattern of `bits` in [a, b) by `shift` ticks (frames shifted in from outside keep their own values). */
export function shiftPattern(keys, bits, a, b, shift) {
  const src = keys.slice(a, b);
  for (let f = a; f < b; f++) {
    const g = f - shift;
    const v = g >= a && g < b ? src[g - a] : keys[f];
    keys[f] = (keys[f] & ~bits) | (v & bits);
  }
}

const clip = (x, lo, hi) => Math.max(lo, Math.min(hi, x));
const uniformInt = (random, lo, hi) => lo + Math.floor(random() * (hi - lo + 1));

/** One pulse operator on keys within [w0, w1). Returns a description. */
export function pulseOp(random, keys, w0, w1, params = PULSE_PARAMS) {
  const op = pick(random, Object.entries(params.opProbs));
  const len = Math.min(uniformInt(random, params.windowMs[0], params.windowMs[1]), w1 - w0);
  const a = w0 + Math.floor(random() * Math.max(1, w1 - w0 - len + 1));
  const b = a + len;
  const drawn = uniformInt(random, params.periodMs[0], params.periodMs[1]);
  const period = params.solid ? len : drawn; // mechanism round "solid": one block per op (mechanism.mjs)
  if (op === "phase") {
    const shift = uniformInt(random, 1, params.phaseMs) * (random() < 0.5 ? -1 : 1);
    shiftPattern(keys, LEFT | RIGHT, a, b, shift);
    return `phase@${a}+${len}:${shift}`;
  }
  const delta = (2 * random() - 1) * params.dutyDelta;
  if (op === "steer") {
    const s = clip(steerValue(keys, a, b) + delta, -1, 1);
    setSteer(keys, a, b, s, period);
    return `steer@${a}+${len}:${s.toFixed(2)}/${period}`;
  }
  const bit = op === "down" ? DOWN : UP;
  const d = clip(duty(keys, bit, a, b) + delta, 0, 1);
  modulate(keys, bit, a, b, d, period);
  return `${op}@${a}+${len}:${d.toFixed(2)}/${period}`;
}

/** 1 + Poisson(mean) pulse operators in [w0, w1); returns the descriptions. */
export function pulseWindow(random, keys, w0, w1, params = PULSE_PARAMS) {
  const ops = [];
  const count = 1 + poisson(random, params.extraOpsPoissonMean);
  for (let k = 0; k < count; k++) ops.push(pulseOp(random, keys, w0, w1, params));
  return ops;
}
