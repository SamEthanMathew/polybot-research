// Deterministic shorter searches under the pre-specified transfer protocol.
// No engine server calls. Only the coordinator below can advance the incumbent.
// Stdout contains a private final transcript. Run via tools/acg_transfer_runs.py.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { rng } from "./edits.mjs";
import { referenceTrace } from "./repair.mjs";
import { beamSweep, endScore, G1_PARAMS } from "./search_g1.mjs";
import { check, config, environment, meter, sha, transfer, values } from "./acg_penalty.mjs";

export const jobBudget = initialMs => 2000000 * Math.round(300 * initialMs / 49815);
export function streamLabel(track, rep, pass) {
  const i = transfer.indexOf(track);
  assert(i >= 0 && Number.isInteger(rep) && rep >= 0 && rep < 5);
  assert(Number.isInteger(pass) && pass >= 0 && pass < 1000000);
  return 1000000 + i * 10000000 + rep * 1000000 + pass;
}
export function segmentBudget(limit, start) {
  const remaining = limit - start;
  assert(remaining > 0);
  return Math.min(remaining, 1000) + 129 * Math.min(remaining, 4000);
}
export function nextKeys(result) {
  // The original coordinator retains up to ten lookahead bytes after finish.
  // Those bytes need not equal the last applied control.
  const keys = new Uint8Array(60000);
  keys.set(result.keys);
  keys.fill(result.keys.at(-1) ?? 0, result.keys.length);
  return keys;
}

export function attempt(counter, track, ref, budget, stream, arm) {
  assert(arm === "standard" || arm === "relaxed");
  const start = counter.ticks;
  const options = config(ref);
  let reported = 0, scored = 0, interrupted = false;
  const result = beamSweep(counter, track, ref, rng(stream), {
    ...options,
    onTicks(n) { reported += n; },
    shouldStop() {
      assert.equal(scored % 129, 0);
      const cost = segmentBudget(options.limit, scored / 129 * 1000);
      interrupted = counter.ticks + cost > budget;
      return interrupted;
    },
    score(car, end, p) {
      scored++;
      return arm === "standard" ? endScore(car, ref, end, G1_PARAMS, p) : values(car, ref, end, p)[1];
    },
  });
  assert.equal(counter.ticks - start, reported);
  assert(counter.ticks <= budget);
  assert(!interrupted || result === null);
  assert.equal(scored % 129, 0);
  return { result, interrupted, steps: reported, segments: scored / 129 };
}

export function run(env, rep, arm) {
  const { name, track, sim, frames } = env;
  const counter = meter(sim);
  const budget = jobBudget(frames);
  const passes = [];
  let ref = null, best = frames, keys = env.keys;
  let verificationMs = 0;
  const start = performance.now(), cpu = process.cpuUsage();
  function verify(k, t) {
    const begin = performance.now();
    const checked = check(sim, track, k, t);
    verificationMs += performance.now() - begin;
    return checked;
  }
  for (;;) {
    const before = counter.ticks;
    const trace = ref === null || ref.frames !== best ? best : 0;
    if (before + trace + segmentBudget(best + 300, 0) > budget) break;
    if (trace > 0) ref = referenceTrace(counter, track, keys.slice(), best);
    assert.equal(counter.ticks, before + trace);
    const stream = streamLabel(name, rep, passes.length);
    const { result, interrupted, steps, segments } = attempt(counter, track, ref, budget, stream, arm);
    assert(segments > 0);
    let checked = null;
    if (result !== null) {
      checked = verify(result.keys, result.frames);
      if (result.frames < best) {
        keys = nextKeys(result);
        best = result.frames;
      }
    }
    passes.push({
      stream, ref_ms: ref.frames, trace, steps, spent: counter.ticks, segments,
      interrupted, finish_ms: result?.frames ?? null, verified: checked?.input_sha256 ? true : null,
      input_sha256: checked?.input_sha256 ?? null, retained_ms: best,
      elapsed_ms: Math.round(performance.now() - start),
    });
    if (interrupted) break;
  }
  const output = verify(keys, best);
  assert.equal(output.input_sha256, sha(keys.subarray(0, best)));
  const time = process.cpuUsage(cpu);
  return { track: name, rep, scheme: arm, base_ms: frames, finish_ms: best, verified: true, ...output,
    budget, ticks: counter.ticks, unused: budget - counter.ticks, passes,
    wall_ms: Math.round(performance.now() - start), verification_ms: Math.round(verificationMs),
    cpu_us: time.user + time.system };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [name, replicate, scheme] = process.argv.slice(2);
  assert(transfer.includes(name));
  const gate = JSON.parse(readFileSync("results/research/acg-extension/gate.json", "utf8"));
  assert.equal(gate.proceed, true, "transfer is conditional on the complete development check");
  assert.equal(gate.protocol_sha256, sha(readFileSync("docs/paper/acg2027/extension/protocol.md")));
  console.log(JSON.stringify(run(await environment(name), Number(replicate), scheme)));
}
