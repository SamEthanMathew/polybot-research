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

// End-to-end checks on the game cache (skipped without it): the default path is unchanged and the S2 safe-set path
// charges every simulator tick and no lookup ticks.
import { createHash } from "node:crypto";
import { existsSync } from "node:fs";
import { join } from "node:path";
import { beamSweep, endScore } from "../tools/polysim/search_g1.mjs";
import { editWindow, rng } from "../tools/polysim/edits.mjs";
import { loadMessage, loadSim } from "../tools/polysim/polysim.mjs";
import { PULSE_PARAMS, pulseWindow } from "../tools/polysim/pulse.mjs";
import { referenceTrace } from "../tools/polysim/repair.mjs";
import { SafeSet, safeSetScore } from "../tools/polysim/safeset.mjs";
import { CONTROLS, fromRecording } from "../tools/polysim/transcript.mjs";

const root = new URL("..", import.meta.url).pathname;
const vdir = join(root, ".cache/polytrack/0.6.3");
const tasW5 = join(root, "runs/tas/winter-5.json");
const haveGame = existsSync(join(vdir, "tracks/winter-5.json")) && existsSync(tasW5);

async function winter5() {
  const sim = await loadSim(vdir);
  sim.init(loadMessage(join(vdir, "init.json")));
  const track = loadMessage(join(vdir, "tracks", "winter-5.json"));
  const e = JSON.parse(readFileSync(tasW5, "utf8")).entries.find((x) => x.position === 3);
  const ref = referenceTrace(sim, track, fromRecording(sim, e.recording, e.frames, 1000), e.frames);
  let steps = 0;
  let hash = createHash("sha256");
  const raw = sim.step.bind(sim);
  sim.step = (car, c) => { steps += 1; hash.update(JSON.stringify(c)); return raw(car, c); };
  const probe = { reset() { steps = 0; hash = createHash("sha256"); }, get steps() { return steps; }, digest: () => hash.digest("hex") };
  return { sim, track, ref, probe };
}
const sweepOpts = (ref, propose, extra) => ({ beam: 1, candidates: 4, segment: G1_PARAMS.segment, horizon: G1_PARAMS.horizon,
  opts: G1_PARAMS, propose, limit: ref.frames + 300, cpLimits: ref.crossings.map((c) => c + 2000), ...extra });
const PROPOSE = { pulse: (r, k, a, b) => pulseWindow(r, k, a, b, PULSE_PARAMS), random: (r, k, a, b) => editWindow(r, k, a, b) };

// Golden: one sweep (winter-5 PolyTAS position 3, beam 1, 4 candidates, rng(7)) produced by the unmodified S1 code at
// 826b894 (beamSweep exported for the check only). Every simulator step's input is hashed, so this is the full trajectory.
const GOLDEN_826B894 = {
  pulse: { ticks: 357191, frames: 18306, steps: "1aa24e5d254b2828fabcd673790d512dd7b9716758be41c0c88c6b51a608f5a7" },
  random: { ticks: 355970, frames: 18306, steps: "53de1a57d28ad35dd7c443b40f87cfb5ec2ba0ad975021dfbe3b2de3916b77cf" },
};

test("default path (--value none) reproduces the S1 code exactly", { skip: !haveGame && "game cache not present", timeout: 300000 }, async () => {
  const { sim, track, ref, probe } = await winter5();
  for (const name of ["pulse", "random"]) {
    probe.reset();
    let ticks = 0;
    const best = beamSweep(sim, track, ref, rng(7), sweepOpts(ref, PROPOSE[name], { onTicks: (n) => { ticks += n; } }));
    assert.deepEqual({ ticks, frames: best.frames, steps: probe.digest() }, GOLDEN_826B894[name], name);
  }
});

test("safe-set score: on-lap hit, fallback, every tick charged, stop at budget", { skip: !haveGame && "game cache not present", timeout: 300000 }, async () => {
  const { sim, track, ref, probe } = await winter5();
  const p = new Float64Array(3);
  // A car on the base lap at frame 5000: the safe-set score is the base lap's finish frame (speed deficit 0).
  const car = sim.createCar(track);
  for (let f = 0; f < 5000; f++) sim.step(car, CONTROLS[ref.keys[f]]);
  const safe = new SafeSet();
  safe.addLap(ref);
  const fb = () => endScore(car, ref, 5000, G1_PARAMS, p);
  assert.equal(safeSetScore(car, ref, 5000, G1_PARAMS, p, safe, fb), ref.frames);
  assert.equal(safeSetScore(car, ref, 5000, G1_PARAMS, p, new SafeSet(), fb), fb() + ref.frames + 1);
  sim.deleteCar(car);
  // Ticks: the sweep reports exactly the simulator steps it made; lookups add none. It stops at the budget.
  probe.reset();
  let ticks = 0;
  let lookups = 0;
  const budget = 100000;
  const score = (c, end, q) => { lookups += 1; return safeSetScore(c, ref, end, G1_PARAMS, q, safe, () => endScore(c, ref, end, G1_PARAMS, q)); };
  beamSweep(sim, track, ref, rng(7), sweepOpts(ref, PROPOSE.pulse, { score, onTicks: (n) => { ticks += n; }, shouldStop: () => ticks >= budget }));
  assert.equal(ticks, probe.steps);
  assert.ok(lookups > 0);
  // The stop check runs before a segment's ticks are reported (unchanged S1 behaviour), so the overshoot is < 2 segments.
  const segmentCost = 5 * (G1_PARAMS.segment + G1_PARAMS.horizon) + G1_PARAMS.segment;
  assert.ok(ticks >= budget && ticks < budget + 2 * segmentCost, String(ticks));
});

// Mechanism round (2026-11-26): the CLI now builds proposals through mechanism.proposalFor; "pulse" and "random" must still
// reproduce the 826b894 golden sweeps exactly, so the S1/S2 controls stay valid.
import { proposalFor } from "../tools/polysim/mechanism.mjs";
test("proposalFor(pulse|random) reproduces the S1 golden sweeps", { skip: !haveGame && "game cache not present", timeout: 300000 }, async () => {
  const { sim, track, ref, probe } = await winter5();
  for (const name of ["pulse", "random"]) {
    probe.reset();
    let ticks = 0;
    const best = beamSweep(sim, track, ref, rng(7), sweepOpts(ref, proposalFor(name), { onTicks: (n) => { ticks += n; } }));
    assert.deepEqual({ ticks, frames: best.frames, steps: probe.digest() }, GOLDEN_826B894[name], name);
  }
});
