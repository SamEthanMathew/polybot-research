// Phase 4 SFT prior: express the difference between a base segment and a human's keys in M1's edit grammar.
// Only edits inside the Phase 2 operator support are returned, so positives and random negatives share a range.

import { EDIT_PARAMS } from "./edits.mjs";

const KEY_BITS = [1, 2, 4, 8];

function edges(keys, bit, s0, s1) {
  const out = [];
  for (let f = Math.max(1, s0); f < s1; f++) {
    const now = (keys[f] & bit) !== 0;
    if (now !== ((keys[f - 1] & bit) !== 0)) out.push({ f, rising: now });
  }
  return out;
}

/** Edits turning ``base`` into ``human`` on [s0, s1). Returns strings such as "shift:2@422-16". */
export function diffOps(base, human, s0, s1, params = EDIT_PARAMS) {
  const ops = [];
  const [flipLo, flipHi] = params.flip_ms;
  for (const bit of KEY_BITS) {
    const target = edges(human, bit, s0, s1);
    const used = new Set();
    const work = base.slice();
    for (const e of edges(base, bit, s0, s1)) {
      let best = -1;
      target.forEach((t, i) => {
        if (used.has(i) || t.rising !== e.rising || Math.abs(t.f - e.f) > params.shift_ms) return;
        if (best < 0 || Math.abs(t.f - e.f) < Math.abs(target[best].f - e.f)) best = i;
      });
      if (best < 0) continue;
      used.add(best);
      const delta = target[best].f - e.f;
      if (delta === 0) continue;
      ops.push(`shift:${bit}@${e.f}${delta > 0 ? "+" : ""}${delta}`);
      const lo = Math.max(s0, Math.min(e.f, target[best].f));
      const hi = Math.min(s1, Math.max(e.f, target[best].f));
      for (let f = lo; f < hi; f++) work[f] = (work[f] & ~bit) | (human[f] & bit);
    }
    for (let f = s0; f < s1; f++) {
      if ((work[f] & bit) === (human[f] & bit)) continue;
      let e = f;
      while (e < s1 && (work[e] & bit) !== (human[e] & bit)) e++;
      const on = (work[f] & bit) !== 0;
      const wholePress = on && (f === s0 || !(work[f - 1] & bit)) && (e >= s1 || !(work[e] & bit));
      if (wholePress) ops.push(`remove:${bit}@${f}+${e - f}`);
      else if (e - f >= flipLo && e - f <= flipHi) ops.push(`flip:${bit}@${f}+${e - f}`);
      f = e - 1;
    }
  }
  return ops;
}
