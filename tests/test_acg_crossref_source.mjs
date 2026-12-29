import assert from "node:assert/strict";
import test from "node:test";
import { decisionBound, forcedPrefix } from "../tools/acg_crossref_source_core.mjs";

test("forced prefix changes exactly accelerator bits 500 through 519", () => {
  const keys = Uint8Array.from({length: 1100}, (_, i) => i % 16);
  const before = keys.slice(), forced = forcedPrefix(keys);
  assert.deepEqual(keys, before);
  for (let i = 0; i < keys.length; i++) assert.equal(forced[i] ^ keys[i], i >= 500 && i < 520 ? 1 : 0);
  assert.throws(() => forcedPrefix(new Uint8Array(999)));
});

test("source generator reserves every candidate and committed tick", () => {
  assert.equal(decisionBound(1000, 22000), 129 * 4000 + 1000);
  assert.equal(decisionBound(21900, 22000), 130 * 100);
  assert.throws(() => decisionBound(22000, 22000));
});
