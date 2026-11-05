// Phase 4 (P4b): learned proposal for M1 via resampling of random edits.
//
// Per segment: draw ``pool`` random edits of the base segment with the Phase 2 operators (generation costs no
// simulator ticks), score each with the distilled ranker f(state, edit) (tools/phase4_ranker.py, lower = better),
// keep the ``top`` best-ranked and fill the rest of the ``count`` candidates uniformly at random from the remaining
// pool (exploration mixture). The candidate count, and therefore the tick cost per segment, equals plain M1.
// The encoding below must match tools/phase4_ranker.py exactly (edit_descriptor, progress, rounding).

import { FEATURE_SIZE, FEATURE_VERSION, controllerFeatures } from "./controller.mjs";
import { editWindow } from "./edits.mjs";
import { alignIndex, statePosition } from "./repair.mjs";

const OPS = ["flip", "shift", "remove"];
const KEY_BITS = [1, 2, 4, 8];
const MAX_EDITS = 3;
const SEGMENT_MS = 1000;
const OP_RE = /^(flip|shift|remove):(\d+)@(\d+)([+-]\d+)$/;
export const INPUT_SIZE = FEATURE_SIZE + 1 + 1 + MAX_EDITS * (OPS.length + KEY_BITS.length + 2);

export function editDescriptor(ops, s0, out, offset) {
  out.fill(0, offset, offset + 1 + MAX_EDITS * (OPS.length + KEY_BITS.length + 2));
  out[offset] = ops.length;
  ops.slice(0, MAX_EDITS).forEach((text, i) => {
    const m = OP_RE.exec(text);
    if (!m) throw new Error(`unparsed edit ${text}`);
    const op = m[1], bit = Number(m[2]), frame = Number(m[3]), size = Number(m[4]);
    const base = offset + 1 + i * (OPS.length + KEY_BITS.length + 2);
    out[base + OPS.indexOf(op)] = 1;
    out[base + OPS.length + KEY_BITS.indexOf(bit)] = 1;
    out[base + OPS.length + KEY_BITS.length] = (frame - s0) / SEGMENT_MS;
    out[base + OPS.length + KEY_BITS.length + 1] = size / (op === "shift" ? 20 : 100);
  });
}

export function loadRanker(json) {
  if (json.schema !== "polybot.phase4-ranker.v1" || json.feature_version !== FEATURE_VERSION) {
    throw new Error("ranker schema/feature version mismatch");
  }
  const mean = Float32Array.from(json.input_mean);
  const std = Float32Array.from(json.input_std);
  if (mean.length !== INPUT_SIZE) throw new Error(`ranker input size ${mean.length} != ${INPUT_SIZE}`);
  const layers = json.layers.map((l) => ({ w: l.w.map((row) => Float32Array.from(row)), b: Float32Array.from(l.b) }));
  const x = new Float32Array(INPUT_SIZE);
  const bufs = layers.map((l) => new Float32Array(l.b.length));
  const stateFree = Boolean(json.state_free);
  return (raw) => {
    for (let k = 0; k < INPUT_SIZE; k++) {
      const v = stateFree && k <= FEATURE_SIZE ? 0 : raw[k];
      x[k] = (v - mean[k]) / std[k];
    }
    let input = x;
    layers.forEach((l, li) => {
      const out = bufs[li];
      for (let o = 0; o < l.b.length; o++) {
        let s = l.b[o];
        const row = l.w[o];
        for (let k = 0; k < row.length; k++) s += row[k] * input[k];
        out[o] = li < layers.length - 1 ? Math.max(0, s) : s;
      }
      input = out;
    });
    return input[0];
  };
}

/**
 * Returns a proposer for rollingRepair: ({s0, s1, base, state, ref, random, count}) -> [{keys, ops}] or null
 * (null = fall back to plain random edits, used when the segment has no start state, i.e. frame 0).
 */
export function makeProposer(rank, { pool = 512, top = 64, stats = null } = {}) {
  const raw = new Float32Array(INPUT_SIZE);
  const feats = new Float32Array(FEATURE_SIZE);
  const p = new Float64Array(3);
  return ({ s0, s1, base, state, ref, random, count }) => {
    if (!state) return null;
    const t0 = performance.now();
    const guess = alignIndex(ref, statePosition(state, p), s0 - 1, 4000).j;
    const recent = Array.from(base.subarray(Math.max(0, s0 - 100), s0));
    controllerFeatures(state, ref, s0, guess, recent, feats);
    for (let k = 0; k < FEATURE_SIZE; k++) raw[k] = Math.round(feats[k] * 1e4) / 1e4; // as logged for training
    raw[FEATURE_SIZE] = s0 / 50000;
    const scratch = new Uint8Array(base.length);
    const cands = [];
    for (let i = 0; i < pool; i++) {
      scratch.set(base);
      const ops = editWindow(random, scratch, s0, s1);
      editDescriptor(ops, s0, raw, FEATURE_SIZE + 1);
      cands.push({ keys: scratch.slice(s0, s1), ops, pred: rank(raw) });
    }
    const order = cands.map((_, i) => i).sort((a, b) => cands[a].pred - cands[b].pred);
    const chosen = order.slice(0, top).map((i) => cands[i]);
    const rest = order.slice(top);
    for (let k = 0; k < count - top && rest.length; k++) {
      const j = Math.floor(random() * rest.length);
      chosen.push(cands[rest[j]]);
      rest.splice(j, 1);
    }
    if (stats) { stats.proposer_ms += performance.now() - t0; stats.proposer_segments += 1; }
    return chosen;
  };
}
