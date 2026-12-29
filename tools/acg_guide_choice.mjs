// Before search, choose a single trace by estimated penalized finishing time.
import assert from "node:assert/strict";
import {alignIndex, stateCheckpoint, stateHeading, statePosition, stateSpeed} from "./polysim/repair.mjs";
import {endScore, G1_PARAMS} from "./polysim/search_g1.mjs";

export const order = Object.freeze(["source", "standard", "once"]);

export function rank(scores, key) {
  const values = order.map(name => scores[name][key]);
  assert(values.every(Number.isFinite));
  const best = Math.min(...values);
  return {guide:order[values.indexOf(best)], ties:values.filter(v => v===best).length};
}

export function recommend(car, refs, noSearch) {
  if (noSearch) return null;
  assert(!car.hasFinished && car.state && car.frames > 0);
  const checkpoint = stateCheckpoint(car.state);
  const position = statePosition(car.state), heading = stateHeading(car.state), speed = stateSpeed(car.state);
  const t = car.frames - 1;
  const scores = {};
  for (const name of order) {
    const ref = refs[name];
    const {j,dist} = alignIndex(ref,position,t,4000);
    assert(j>=0 && j<ref.frames && Math.abs(t-j)<=4000 && Number.isFinite(dist));
    const theta = Math.abs(((heading-ref.heading[j]+540)%360)-180);
    const deficit = ref.speed[j]-speed;
    const at = ref.crossings.filter(f => f<=j+1).length;
    const value = endScore(car,ref,car.frames,G1_PARAMS,new Float64Array(3));
    assert.equal(value, t-j+100*dist+20*Math.max(0,deficit)+5*theta);
    scores[name] = {duration:ref.frames, matched_tick:j+1, lag:t-j, checkpoint:at,
      same_checkpoint:at===checkpoint, distance_m:dist, heading_deg:theta,
      signed_deficit_mps:deficit, value, estimate:ref.frames+value};
  }
  return {scores, by_score:rank(scores,"estimate"), by_time:rank(scores,"duration")};
}
