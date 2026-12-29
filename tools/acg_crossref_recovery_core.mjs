// Bounded width-one recovery helpers; fixed per-decision reserve.
import assert from "node:assert/strict";
import { proposalFor } from "./polysim/mechanism.mjs";
import { alignedReplay, drive } from "./polysim/repair.mjs";
import { endScore, G1_PARAMS, selectBeam } from "./polysim/search_g1.mjs";

export const CAP = 12_000_000;

export function decisionBound(a, limit) {
  assert(Number.isSafeInteger(a) && Number.isSafeInteger(limit) && a < limit);
  return 129 * Math.min(4000, limit - a) + Math.min(1000, limit - a);
}

export function canStart(used, a, limit) {
  assert(Number.isSafeInteger(used) && used >= 0);
  return used + decisionBound(a, limit) <= CAP;
}

export function sweep(sim, car, ref, applied, cpLimits, limit, random, draws) {
  const decisions = [], scratch = ref.keys.slice(), p = new Float64Array(3);
  const propose = proposalFor("pulse");
  let censored = false;
  while (car.frames < limit && !car.hasFinished) {
    const a = car.frames;
    if (!canStart(sim.ticks, a, limit)) {censored = true; break;}
    const startTicks = sim.ticks, b = Math.min(limit, a + 1000), end = Math.min(limit, b + 3000);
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
      pool.push({parent:0, index:i, score:endScore(car, ref, end, G1_PARAMS, p), keys});
    }
    const chosen = selectBeam(pool, 1)[0];
    sim.restore(save, car);
    if (chosen) drive(sim, car, f => chosen.keys[f - a], applied, b);
    decisions.push({a, steps:sim.ticks - startTicks, draws:draws(), index:chosen?.index ?? -1});
    assert(decisions.at(-1).steps <= decisionBound(a, limit));
    if (!chosen) break;
  }
  return {decisions, censored};
}
