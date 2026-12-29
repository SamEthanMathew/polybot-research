/* Read one extra score within a single uninterrupted long rollout. */
import assert from "node:assert/strict";

export function observeSegment(sim, endpoint, score, expired) {
  let value = null, called = false;
  return {
    step(car, controls) {
      const state = sim.step(car, controls);
      if (car.frames === endpoint || (car.hasFinished && car.frames < endpoint)) {
        assert(!called);
        called = true;
        // No source timeout occurs exactly on a decision boundary in this study.
        assert(car.hasFinished || !expired(car));
        const result = score(car);
        assert(Number.isFinite(result));
        value = result;
      }
      return state;
    },
    shortScore() { return value; },
  };
}

export function choose(pool) {
  let ordinary = -1, short = -1, longCount = 0, shortCount = 0;
  for (const [i, p] of pool.entries()) {
    if (Number.isFinite(p.score)) {
      assert(Number.isFinite(p.short));
      if (ordinary < 0 || p.score < pool[ordinary].score) ordinary = i;
      longCount++;
    }
    if (Number.isFinite(p.short)) {
      if (short < 0 || p.short < pool[short].short) short = i;
      shortCount++;
    }
  }
  return {ordinary, short, index:ordinary < 0 ? short : ordinary, longCount, shortCount};
}
