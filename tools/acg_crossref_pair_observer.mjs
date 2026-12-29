// Records the same Standard/Relaxed pool decisions used in the previous pair pilot.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { same, values, winner } from "./acg_independent_pair.mjs";
import { proposalFor } from "./polysim/mechanism.mjs";
import { SafeSet, SAFESET_PARAMS, safeSetScore } from "./polysim/safeset.mjs";
import { endScore, G1_PARAMS as g } from "./polysim/search_g1.mjs";

export function observer(ref, scheme, drawCount, injected = {}) {
  assert(["standard", "once"].includes(scheme));
  const safe = injected.safe ?? new SafeSet(SAFESET_PARAMS);
  safe.addLap(ref, "initial");
  const pulse = injected.pulse ?? proposalFor("pulse");
  const getValues = injected.values ?? values, getStandard = injected.endScore ?? endScore;
  const getSafe = injected.safeScore ?? safeSetScore;
  const decisions = [], hash = createHash("sha256");
  let keys = [], scores = [], first = null, through = null;
  function propose(random, scratch, start, stop) {
    assert.equal(start, decisions.length * g.segment);
    if (keys.length === 0) keys.push(scratch.slice(start, stop));
    assert.equal(keys.length, scores.length);
    pulse(random, scratch, start, stop);
    keys.push(scratch.slice(start, stop));
  }
  function score(car, end, p) {
    const v = getValues(car, ref, end, p), standard = getStandard(car, ref, end, g, p);
    assert.equal(v[0], standard);
    const single = getSafe(car, ref, end, g, p, safe, () => standard);
    const useStandard = scheme === "standard" || first !== null;
    const active = useStandard ? v[0] : v[1];
    scores.push([...v, single]);
    hash.update(JSON.stringify([car.frames, car.hasFinished, end, v, single]));
    if (car.state) hash.update(new Uint8Array(car.state));
    if (scores.length === 129) {
      assert.equal(keys.length, 129);
      for (const k of keys) hash.update(k);
      const [a,b,c,d,e] = [0,1,5,2,3].map(i => winner(scores, i));
      const shared = {s:decisions.length * g.segment, draws:drawCount(), gated:scores.filter(x=>x[4]).length,
        winners:[a,b,c,d,e], choices:[a,b,c,d,e].map(i=>i<0?-1:keys.findIndex((_,j)=>same(keys,i,j)))};
      decisions.push({...shared, selected:useStandard?a:b});
      hash.update(JSON.stringify(shared));
      if (first === null && !same(keys, a, b)) { first = shared.s; through = hash.copy().digest("hex"); }
      keys = []; scores = [];
    }
    return active;
  }
  function finish() {
    assert.equal(keys.length + scores.length, 0);
    const full = hash.digest("hex");
    return {decisions, first_split:first, prefix_sha256:through ?? full, path_sha256:full};
  }
  return {propose, score, finish};
}
