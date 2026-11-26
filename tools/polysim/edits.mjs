// Random edit operators on per-frame key transcripts (shared by bruteforce and the
// Phase 3 pilots so every experiment perturbs inputs the same way).

import { DOWN, LEFT, RIGHT, UP } from "./transcript.mjs";

export const EDIT_PARAMS = {
  window_ms: [100, 1500], // modification window length range
  shift_ms: 20, // max edge shift
  flip_ms: [5, 100], // flipped segment length range
  op_probs: { shift: 0.5, flip: 0.35, remove: 0.15 },
  key_probs: [[LEFT, 0.3], [RIGHT, 0.3], [DOWN, 0.3], [UP, 0.1]],
  extra_edits_poisson_mean: 1,
};

// Phase 4 P4b hand-tuned control arm ("M1-small"), declared 2026-11-05 before any P4b run: the P4a descriptive
// statistics (short flips, small shifts and single edits win more often; removals rarely), set by hand without
// a model. Window length is irrelevant in M1 (the window is the 1 s segment).
export const SMALL_EDIT_PARAMS = {
  window_ms: [100, 1500],
  shift_ms: 5,
  flip_ms: [5, 20],
  op_probs: { shift: 0.55, flip: 0.4, remove: 0.05 },
  key_probs: [[LEFT, 0.3], [RIGHT, 0.3], [DOWN, 0.3], [UP, 0.1]],
  extra_edits_poisson_mean: 0.3,
};

// Named edit distributions for `--edit-params`. "phase2" changes nothing; bruteforce keeps its own defaults.
export function editOverrides(name) {
  if (name === "phase2") return {};
  if (name === "small") return SMALL_EDIT_PARAMS;
  throw new Error(`unknown edit params: ${name}`);
}

export function rng(seed) {
  // mulberry32
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function pick(random, weighted) {
  let r = random() * weighted.reduce((s, [, p]) => s + p, 0);
  for (const [value, p] of weighted) if ((r -= p) <= 0) return value;
  return weighted.at(-1)[0];
}

export function poisson(random, mean) {
  let k = 0;
  let p = Math.exp(-mean);
  let s = p;
  const u = random();
  while (u > s) { k += 1; p *= mean / k; s += p; }
  return k;
}

/** Apply one random edit to keys within [w0, w1). Returns a short description. */
export function edit(random, keys, w0, w1, params = EDIT_PARAMS) {
  const bit = pick(random, params.key_probs);
  const op = pick(random, Object.entries(params.op_probs));
  const has = (f) => (keys[f] & bit) !== 0;
  const set = (from, to, on) => {
    for (let f = Math.max(w0, from); f < Math.min(w1, to); f++) keys[f] = on ? keys[f] | bit : keys[f] & ~bit;
  };
  if (op === "shift") {
    const edges = [];
    for (let f = Math.max(1, w0); f < w1; f++) if (has(f) !== has(f - 1)) edges.push(f);
    if (edges.length) {
      const f = edges[Math.floor(random() * edges.length)];
      const delta = (1 + Math.floor(random() * params.shift_ms)) * (random() < 0.5 ? -1 : 1);
      if (delta > 0) set(f, f + delta, has(f - 1));
      else set(f + delta, f, has(f));
      return `shift:${bit}@${f}${delta > 0 ? "+" : ""}${delta}`;
    }
  }
  if (op === "remove" && !(params.no_remove_bits && (bit & params.no_remove_bits))) {
    const presses = [];
    for (let f = w0; f < w1; f++) if (has(f) && (f === w0 || !has(f - 1))) presses.push(f);
    if (presses.length) {
      const f = presses[Math.floor(random() * presses.length)];
      let e = f;
      while (e < w1 && has(e)) e++;
      set(f, e, false);
      return `remove:${bit}@${f}+${e - f}`;
    }
  }
  const [lo, hi] = params.flip_ms;
  const length = lo + Math.floor(random() * (hi - lo + 1));
  const f = w0 + Math.floor(random() * Math.max(1, w1 - w0 - 1));
  for (let g = f; g < Math.min(w1, f + length); g++) keys[g] ^= bit;
  return `flip:${bit}@${f}+${length}`;
}

/** 1 + Poisson(mean) edits in [w0, w1); returns the descriptions. */
export function editWindow(random, keys, w0, w1, params = EDIT_PARAMS) {
  const ops = [];
  const count = 1 + poisson(random, params.extra_edits_poisson_mean);
  for (let e = 0; e < count; e++) ops.push(edit(random, keys, w0, w1, params));
  return ops;
}
