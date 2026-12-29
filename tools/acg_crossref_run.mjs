// Adaptive crossed-reference pilot; offline, private recordings flow over stdin.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { check, environment, meter, sha } from "./acg_independent_pair.mjs";
import { skipDecisions, splicePrefix, expired } from "./acg_independent_recovery.mjs";
import { rng } from "./polysim/edits.mjs";
import { proposalFor } from "./polysim/mechanism.mjs";
import { alignedReplay, drive, referenceTrace, stateCheckpoint } from "./polysim/repair.mjs";
import { endScore, G1_PARAMS, selectBeam } from "./polysim/search_g1.mjs";
import { fromRecording } from "./polysim/transcript.mjs";

export const CAP = 8_000_000;
export const MAX_FRAMES = 60_000;
export const STREAM = 610_000_000;

export function decisionBound(a, limit) {
  assert(Number.isSafeInteger(a) && Number.isSafeInteger(limit) && a < limit);
  return 129 * Math.min(4_000, limit - a) + Math.min(1_000, limit - a);
}

export function canStart(used, a, limit) {
  assert(Number.isSafeInteger(used) && used >= 0);
  return used + decisionBound(a, limit) <= CAP;
}

/** Search unchanged candidate pools while reserving a worst-case decision bound. */
function sweep(sim, car, ref, applied, cpLimits, limit, random, draws, branchStart, setupTicks) {
  const decisions = [], scratch = ref.keys.slice(), p = new Float64Array(3);
  const propose = proposalFor("pulse");
  let censored = false;
  while (car.frames < limit && !car.hasFinished) {
    const a = car.frames;
    const used = setupTicks + sim.ticks - branchStart;
    if (!canStart(used, a, limit)) { censored = true; break; }
    const startTicks = sim.ticks;
    const b = Math.min(limit, a + 1_000), end = Math.min(limit, b + 3_000);
    const save = sim.snapshot(car), pool = [];
    for (let i = 0; i <= 128; i++) {
      sim.restore(save, car);
      scratch.set(applied);
      const follow = alignedReplay(ref);
      let keys;
      if (i === 0) {
        drive(sim, car, follow, scratch, end, cpLimits);
        keys = scratch.slice(a, b);
        applied.set(keys, a);
      } else {
        propose(random, scratch, a, b);
        keys = scratch.slice(a, b);
        drive(sim, car, (f, state) => f < b ? keys[f - a] : follow(f, state), scratch, end, cpLimits);
      }
      pool.push({ parent: 0, index: i, score: endScore(car, ref, end, G1_PARAMS, p), keys });
    }
    const chosen = selectBeam(pool, 1)[0];
    sim.restore(save, car);
    if (chosen) drive(sim, car, f => chosen.keys[f - a], applied, b);
    decisions.push({ a, steps: sim.ticks - startTicks, draws: draws(), index: chosen?.index ?? -1 });
    assert(decisions.at(-1).steps <= decisionBound(a, limit));
    if (!chosen) break;
  }
  return { decisions, censored };
}

export async function run({ pair, receiver, mode }) {
  assert.equal(pair.track, "winter-1");
  assert.equal(pair.seed, 510001);
  assert.equal(pair.worker, 0);
  assert.equal(pair.split, 1000);
  assert(["standard", "once"].includes(receiver));
  assert(["own", "exchange"].includes(mode));
  const env = await environment(pair.track);
  const { sim, track, keys: sourceKeys, frames: T } = env;
  assert.equal(T, 16_977);
  const decoded = {};
  for (const name of ["standard", "once"]) {
    const input = pair[name];
    decoded[name] = fromRecording(sim, input.recording, input.finish_ms, MAX_FRAMES - input.finish_ms);
    assert.equal(sha(decoded[name].subarray(0, input.finish_ms)), input.input_sha256);
  }
  assert.equal(pair.once.finish_ms, 17_195);
  const other = receiver === "standard" ? "once" : "standard";
  const donor = mode === "own" ? receiver : other;
  const b = 2_000, h = 3_000, stop = b + h, limit = T + 300;
  const inputs = splicePrefix(sourceKeys, decoded[receiver], decoded[donor], b, h);
  const start = performance.now(), cpu = process.cpuUsage();
  const metered = meter(sim);
  let branchStart = 0, setupTicks = null;
  const counter = {
    get ticks() { return metered.ticks; },
    createCar: metered.createCar, deleteCar: metered.deleteCar,
    snapshot: metered.snapshot, restore: metered.restore,
    step(car, controls) {
      const charged = setupTicks === null ? metered.ticks : setupTicks + metered.ticks - branchStart;
      if (charged >= CAP) throw new Error("hard simulator-step cap exceeded");
      return metered.step(car, controls);
    },
  };
  const sourceRef = referenceTrace(counter, track, sourceKeys, T);
  const onceRef = referenceTrace(counter, track, decoded.once, pair.once.finish_ms);
  const checkpointLimits = sourceRef.crossings.map(t => t + 2_000);
  assert(sourceRef.crossings.length > 0);
  const appliedPrefix = sourceKeys.slice();
  const car = counter.createCar(track);
  drive(counter, car, f => inputs[f], appliedPrefix, stop, checkpointLimits);
  assert(!car.hasFinished);
  const early = expired(car, checkpointLimits);
  assert(early || car.frames === stop);
  const handoffFrame = car.frames;
  const prefixTicks = handoffFrame;
  setupTicks = counter.ticks;
  assert.equal(setupTicks, T + pair.once.finish_ms + prefixTicks);
  assert(setupTicks < CAP);
  const snapshot = counter.snapshot(car);
  const handoff = {
    frame: handoffFrame,
    checkpoint: stateCheckpoint(car.state),
    state_sha256: sha(new Uint8Array(car.state)),
    memory_sha256: sha(snapshot.memory),
    prefix_sha256: sha(inputs.subarray(0, b)),
    lock_sha256: sha(inputs.subarray(b, stop)),
  };
  const setupCpu = process.cpuUsage(cpu);
  const setupWall = Math.round(performance.now() - start);
  const arms = [];
  const candidateKeys = [];
  for (const [reference, ref] of [["original", sourceRef], ["once", onceRef]]) {
    counter.restore(snapshot, car);
    assert.equal(car.frames, handoff.frame);
    assert.equal(sha(new Uint8Array(car.state)), handoff.state_sha256);
    assert.equal(sha(counter.snapshot(car).memory), handoff.memory_sha256);
    const applied = appliedPrefix.slice();
    // Only the selected reference supplies unplayed controls after the handoff.
    applied.set(ref.keys.subarray(handoffFrame), handoffFrame);
    branchStart = counter.ticks;
    const armStart = performance.now(), armCpu = process.cpuUsage();
    const random0 = rng(STREAM);
    let draws = 0;
    const random = () => { draws++; return random0(); };
    const propose = proposalFor("pulse");
    skipDecisions(propose, random, ref.keys, stop);
    const atRelease = draws;
    const result = early ? { decisions: [], censored: false }
      : sweep(counter, car, ref, applied, checkpointLimits, limit, random, () => draws, branchStart, setupTicks);
    const finish = car.hasFinished ? car.frames : null;
    const terminal = early ? "deadline" : finish !== null ? "finish" : result.censored ? "budget"
      : result.decisions.at(-1)?.index === -1 ? "no_candidate" : "limit";
    const endFrame = car.frames;
    const armCost = process.cpuUsage(armCpu);
    const searchTicks = counter.ticks - branchStart;
    assert(setupTicks + searchTicks <= CAP);
    assert.equal(searchTicks, result.decisions.reduce((n, d) => n + d.steps, 0));
    const row = { reference, reference_ms: ref.frames, terminal, finish_ms: finish, end_frame: endFrame,
      budget: CAP, setup_ticks: setupTicks, reference_ticks: T + pair.once.finish_ms, prefix_ticks: prefixTicks,
      search_ticks: searchTicks, ticks: setupTicks + searchTicks, draws_at_release: atRelease,
      path: result.decisions, cpu_us: armCost.user + armCost.system,
      wall_ms: Math.round(performance.now() - armStart), verified: null, input_sha256: null };
    arms.push(row);
    candidateKeys.push(finish === null ? null : applied.slice(0, finish));
  }
  counter.deleteCar(car);
  for (let i = 0; i < arms.length; i++) {
    if (candidateKeys[i]) Object.assign(arms[i], check(sim, track, candidateKeys[i], arms[i].finish_ms), { verified: true });
  }
  return { track: pair.track, seed: pair.seed, worker: pair.worker, b, h, receiver, mode, donor,
    stream: STREAM, base_ms: T, deadline_ms: limit, checkpoint_limits: checkpointLimits,
    handoff, setup_ticks: setupTicks, setup_cpu_us: setupCpu.user + setupCpu.system,
    setup_wall_ms: setupWall, arms };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href)
  console.log(JSON.stringify(await run(JSON.parse(readFileSync(0, "utf8")))));
