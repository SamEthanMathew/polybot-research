import assert from "node:assert/strict";

export function forcedPrefix(keys) {
  assert(keys instanceof Uint8Array && keys.length >= 1000);
  const forced = keys.slice();
  for (let f = 500; f < 520; f++) forced[f] ^= 1;
  return forced;
}

export function decisionBound(a, limit) {
  assert(Number.isSafeInteger(a) && Number.isSafeInteger(limit) && a < limit);
  return 129 * Math.min(4000, limit - a) + Math.min(1000, limit - a);
}
