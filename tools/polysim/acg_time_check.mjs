// Local sensitivity audit. Refine time only on existing pools, without rolling out a new policy.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { config, development, environment, meter, values } from "./acg_penalty.mjs";
import { rng } from "./edits.mjs";
import { alignIndex, referenceTrace, statePosition } from "./repair.mjs";
import { SafeSet, SAFESET_PARAMS, safeSetScore } from "./safeset.mjs";
import { beamSweep, endScore, G1_PARAMS, selectBeam } from "./search_g1.mjs";

export function refinement(ref, point, t) {
  const { j } = alignIndex(ref, point, t, 4000);
  const lo = Math.max(0, t-4000), hi = Math.min(ref.frames-1, t+4000);
  const r = [0,1,2].map(h => point[h] - ref.pos[3*j+h]);
  const dot = (x,y) => x[0]*y[0]+x[1]*y[1]+x[2]*y[2];
  let best = dot(r,r), shift = 0;
  for (const dir of [-1,1]) {
    const k = j+dir;
    if (k<lo || k>hi) continue;
    const v = [0,1,2].map(h => ref.pos[3*k+h]-ref.pos[3*j+h]);
    const len2 = dot(v,v);
    if (!len2) continue;
    const scale = Math.max(0,Math.min(1,dot(r,v)/len2));
    assert(scale <= 0.5+1e-9);
    const residual = r.map((value,h) => value-scale*v[h]);
    const d2 = dot(residual,residual);
    if (d2 < best) { best = d2; shift = dir*scale; }
  }
  return shift;
}

async function replay({frozen, measured}) {
  const {track:name, seed, worker, first_split: split} = frozen;
  assert(development.includes(name) && frozen.scheme==="relaxed");
  assert.equal(measured.prefix_sha256,frozen.prefix_sha256);
  const start = performance.now(), cpu=process.cpuUsage();
  const {sim,track,keys,frames}=await environment(name);
  const counter=meter(sim);
  const ref=referenceTrace(counter,track,keys.slice(),frames);
  const opts=config(ref);
  const safe = new SafeSet(SAFESET_PARAMS);
  safe.addLap(ref,"initial");
  const hash = createHash("sha256");
  let costs=[], inputs=[], shifts=[], draws=0, s=0, steps=frames, out=null;
  const random=rng(frozen.stream);
  function propose(prng,k,a,b) {
    assert.equal(s,a);
    if (!inputs.length) inputs.push(k.slice(a,b));
    opts.propose(prng,k,a,b);
    inputs.push(k.slice(a,b));
  }
  function score(car,end,p) {
    const v=values(car,ref,end,p);
    const ordinary=endScore(car,ref,end,G1_PARAMS,p);
    assert.equal(v[0],ordinary);
    const single=safeSetScore(car,ref,end,G1_PARAMS,p,safe,()=>ordinary);
    costs.push([...v,single]);
    hash.update(JSON.stringify([car.frames,car.hasFinished,end,v,single]));
    if (car.state) hash.update(new Uint8Array(car.state));
    // Elapsed time is in ticks, lookup indices are zero-based.
    if (s===split) {
      assert(!car.hasFinished);
      shifts.push(Number.isFinite(ordinary) ? refinement(ref,statePosition(car.state,p),car.frames-1) : null);
    }
    if (costs.length===129) {
      for (const k of inputs) hash.update(k);
      const classes = inputs.map(k => inputs.findIndex(x=> Buffer.compare(k,x)===0));
      const winner = (column,changes=false) => {
        const pool=inputs.map((k,i)=>({parent:0,index:i,keys:k,
          score:costs[i][column]-(changes ? (shifts[i] ?? 0) : 0)}));
        return selectBeam(pool,1)[0].index;
      };
      const winners=[0,1,5,2,3].map(i=>winner(i));
      const choices=winners.map(i=>classes[i]);
      const decision={s,draws,gated:costs.filter(row=>row[4]).length,winners,choices};
      assert.deepEqual(decision,frozen.decisions[s/1000]);
      hash.update(JSON.stringify(decision));
      if (s===split) {
        assert.equal(shifts.length,129);
        assert.deepEqual(costs.map(v=>v.slice(0,2).map(z=>Number.isFinite(z) ? z : null)),measured.scores);
        out = {shifts,classes,refined_winners:[winner(0,true),winner(1,true)]};
      }
      costs=[]; inputs=[]; shifts=[]; s+=1000;
    }
    // The executed search is the recorded Relaxed path; the shadow choices have no effect.
    return v[1];
  }
  const result = beamSweep(counter,track,ref,()=>{draws++;return random();},{
    ...opts,propose,score,onTicks:n=>{steps+=n;},shouldStop:()=>s>split,
  });
  assert.equal(result,null);
  assert(out);
  assert.equal(hash.digest("hex"),frozen.prefix_sha256);
  assert.equal(steps,counter.ticks);
  assert.equal(steps+2*(split+1000),measured.ticks);
  const timing=process.cpuUsage(cpu);
  return {track:name, seed, worker, ...out, prefix_sha256:frozen.prefix_sha256, ticks:steps,
          wall_ms:Math.round(performance.now()-start),cpu_us:timing.user+timing.system};
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  console.log(JSON.stringify(await replay(JSON.parse(readFileSync(0,"utf8")))));
}
