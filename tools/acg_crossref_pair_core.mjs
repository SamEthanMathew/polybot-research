import assert from "node:assert/strict";

export const CAP = 12_000_000;
export const BOUND = 129 * 4_000 + 1_000;

export function canStart(used) {
  assert(Number.isSafeInteger(used) && used >= 0);
  return used + BOUND <= CAP;
}
