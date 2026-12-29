import assert from "node:assert/strict";
import {hash} from "./acg_slot_replay_core.mjs";

// Layout in tools/polysim/record_states.mjs::decodeRow. Return every field
// after the car identifier through the final control byte, without padding.
export function recordBody(car) {
  const data = new Uint8Array(car.state);
  const flags = data[11];
  const countAt = 42 + ((flags & 2) ? 3 : 0);
  const pickups = data[countAt];
  const contacts = [8,16,32,64].filter(mask => flags & mask).length;
  const end = countAt + 1 + 4*pickups + 24*contacts + 16*4 + 4 + 1;
  assert(end <= data.length, "record field layout exceeds allocation");
  return data.subarray(4, end);
}

export const recordHash = car => hash(recordBody(car));
