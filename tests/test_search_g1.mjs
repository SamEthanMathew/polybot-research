// S1 gated beam search helpers (tools/polysim/search_g1.mjs).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { G1_PARAMS, selectBeam, splitCandidates } from "../tools/polysim/search_g1.mjs";

test("G1 sweep parameters equal M1's", () => {
  const src = readFileSync(new URL("../tools/polysim/search_m1.mjs", import.meta.url), "utf8");
  const m = src.match(/export const M1_PARAMS = \{([^}]*)\}/s)[1];
  for (const k of ["segment", "horizon", "metrePenaltyMs", "speedPenaltyMs", "headingPenaltyMs"]) {
    assert.equal(Number(m.match(new RegExp(`${k}: (\\d+)`))[1]), G1_PARAMS[k], k);
  }
});

test("candidates split equally over the beam, total preserved", () => {
  assert.deepEqual(splitCandidates(128, 8), Array(8).fill(16));
  const s = splitCandidates(128, 3);
  assert.equal(s.reduce((a, b) => a + b, 0), 128);
  assert.deepEqual(s, [43, 43, 42]);
  assert.deepEqual(splitCandidates(128, 1), [128]);
});

test("beam keeps the best finite distinct entries", () => {
  const k = (v) => Uint8Array.from([v]);
  const pool = [{ parent: 0, keys: k(1), score: 5 }, { parent: 0, keys: k(1), score: 5 }, { parent: 1, keys: k(1), score: 3 },
    { parent: 0, keys: k(2), score: Infinity }, { parent: 2, keys: k(3), score: 4 }, { parent: 0, keys: k(4), score: 9 }];
  const b = selectBeam(pool, 3);
  assert.deepEqual(b.map((x) => x.score), [3, 4, 5]);
  assert.equal(selectBeam(pool, 10).length, 4);
});
