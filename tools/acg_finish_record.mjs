// Same exposed fields as polysim/record_states.mjs::decodeRow. Two traces
// used in one acquisition are absent in the other, so object IDs differ.
import assert from "node:assert/strict";
import { sha } from "./polysim/acg_penalty.mjs";

export function fieldDigest(car) {
  const bytes = new Uint8Array(car.state), flags = bytes[11];
  const countAt = 42 + (flags & 2 ? 3 : 0);
  const contacts = [8, 16, 32, 64].filter(bit => flags & bit).length;
  const end = countAt + 1 + 4 * bytes[countAt] + 24 * contacts + 16 * 4 + 4 + 1;
  assert(end <= bytes.length);
  return sha(bytes.subarray(4, end));
}
