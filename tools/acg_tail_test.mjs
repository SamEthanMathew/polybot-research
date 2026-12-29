import assert from "node:assert/strict";
import test from "node:test";
import { config } from "./polysim/acg_penalty.mjs";
import { skipDecisions, sweepFrom } from "./polysim/acg_deadline.mjs";
import { alignedReplay, drive } from "./polysim/repair.mjs";
import { endpoint, reconstruct, standardTail, stream, SEARCH_BOUND } from "./acg_tail_core.mjs";

const T = 4143, L = T+300, U = T+2000, label = 183;

// A synthetic, deterministic progress model whose controls affect the state.
// The last historical decision ends at a nonintegral number of seconds.
function fixture(finishAt, stop) {
  const car = {frames:0,hasFinished:false,state:null,offset:0};
  const sim = {
    ticks:0,
    step(c,input) {
      c.frames += 1;
      c.offset += Number(input.up)-Number(input.down)+0.4*Number(input.right)-0.1*Number(input.left);
      c.hasFinished = c.frames === finishAt;
      c.state = new ArrayBuffer(227);
      const v = new DataView(c.state);
      const p = c.hasFinished ? 17 : 14;
      v.setUint8(11,c.hasFinished ? 2 : 0);
      v.setFloat32(p,(c.frames+c.offset/8)/1000,true);
      v.setFloat32(p+24,1,true);
      ++this.ticks;
      return c.state;
    },
    snapshot:c=>({...c}),
    restore:(s,c)=>Object.assign(c,s),
  };
  const keys = Uint8Array.from({length:8000},(_,i)=>(13*i+Math.floor(i/7))%16);
  const pos = new Float64Array(3*T);
  for (let i=0; i<T; ++i) pos[i*3]=(i+1)/1000;
  const ref = {keys,frames:T,heading:new Float64Array(T),speed:new Float64Array(T),pos,crossings:[]};
  const applied = keys.slice();
  drive(sim,car,f=>keys[f],applied,stop,[]);
  return {sim,car,ref,applied};
}

function historical(finishAt) {
  const stop = 3000;
  const {sim,car,ref,applied} = fixture(finishAt,stop);
  const options = {...config(ref),cpLimits:[]}, gen = stream(label);
  skipDecisions(options.propose,gen.random,ref.keys,stop);
  const first = gen.draws;
  const path = sweepFrom(sim,car,ref,applied,options,gen.random,()=>gen.draws);
  const row = {path,stream:label,prefix_ticks:stop,draws:first,base_ms:T,end_frame:car.frames,
    terminal:car.hasFinished ? "finish" : "limit",finish_ms:car.hasFinished ? car.frames : null};
  return {row,tape:applied.slice(0,car.frames),end:endpoint(car,applied)};
}

test("logged commitments reproduce the original no-cutoff sweep on a truncated final segment", () => {
  for (const t of [Infinity,4200,3444,L]) {
    const {row,tape,end} = historical(t);
    const {sim,car,ref,applied} = fixture(t,row.prefix_ticks);
    const stats = reconstruct(sim,car,ref,applied,row);
    assert.deepEqual(endpoint(car,applied),end);
    assert.deepEqual(applied.slice(0,car.frames),tape);
    assert.equal(stats.end_draws,row.path.at(-1).draws);
    if (t===Infinity) assert(row.path.some(d=>d.index>0));
  }
});

test("a shifted stream counter stops reconstruction", () => {
  const {row} = historical(Infinity);
  const {sim,car,ref,applied} = fixture(Infinity,row.prefix_ticks);
  row.path[0].draws++;
  assert.throws(()=>reconstruct(sim,car,ref,applied,row));
});

test("tail policies respect the locked prefix, exact cap and early stops", () => {
  for (const t of [L+1,L+1000,L+1001,U,Infinity]) {
    const {sim,car,ref,applied} = fixture(t,L);
    const prefix = applied.slice(0,L), saved = sim.snapshot(car), continuous = applied.slice();
    drive(sim,car,alignedReplay(ref),continuous,U,[]);
    const aligned = endpoint(car,continuous);
    sim.restore(saved,car);
    const before = sim.ticks;
    const out = standardTail(sim,car,ref,applied,label,5014,aligned);
    assert.deepEqual(out.first_unedited,aligned);
    assert.equal(out.path.length,t <= L+1000 ? 1 : 2);
    assert.deepEqual(applied.slice(0,L),prefix);
    assert.equal(car.frames,Math.min(t,U));
    assert.equal(car.hasFinished,t<=U);
    assert.equal(out.path.reduce((s,d)=>s+d.commit+d.rollout,0),sim.ticks-before);
    assert(sim.ticks-before <= SEARCH_BOUND);
    if (t === Infinity) assert.equal(sim.ticks-before,311300);
  }
});
