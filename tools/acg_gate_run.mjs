// Offline exploratory matched-cap pilot; no recordings emitted to stdout.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { config, development, environment, meter, sha } from './polysim/acg_penalty.mjs';
import { rng } from './polysim/edits.mjs';
import { alignedReplay, drive, referenceTrace } from './polysim/repair.mjs';
import { endScore, G1_PARAMS, selectBeam } from './polysim/search_g1.mjs';
import { expired } from './polysim/acg_release.mjs';
import { fromRecording, toRecording } from './polysim/transcript.mjs';

const {pair, receiver, policy} = JSON.parse(readFileSync(0, 'utf8'));
assert(['own','immediate','donor','gate'].includes(policy));
assert(['standard','once'].includes(receiver));
const {track:name,seed,worker,split,standard,once} = pair;
const {sim,track,keys,frames:T} = await environment(name);
const counter = meter(sim), cap = 20*T+30000, reserve = 2*(T+300);
const start = performance.now(), cpu = process.cpuUsage();
const decoded = {};
for (const [arm,r] of Object.entries({standard,once})) {
  decoded[arm] = fromRecording(sim,r.recording,r.finish_ms,0);
  assert.equal(sha(decoded[arm]),r.input_sha256);
}
const other = receiver === 'standard' ? 'once' : 'standard';
const b=split+1000;
assert(b+3000 < Math.min(standard.finish_ms,once.finish_ms));
const ref=referenceTrace(counter,track,keys,T), opts=config(ref);
const reference_ticks=counter.ticks;
const applied=keys.slice(), car=sim.createCar(track);
drive(counter,car,f=>decoded[receiver][f],applied,b,opts.cpLimits);
const prefix_ticks=counter.ticks-reference_ticks;
assert.equal(car.frames,b);
assert(!car.hasFinished && !expired(car,opts.cpLimits));
let gate_ticks=0, commit_ticks=0, search_ticks=0, accepted=null, gate_scores=null;
let terminal=null, decisions=0;
if (policy==='own') {
  const before=counter.ticks;
  drive(counter,car,f=>decoded[receiver][f],applied,opts.limit,opts.cpLimits);
  commit_ticks=counter.ticks-before;
  if(expired(car,opts.cpLimits)) terminal='deadline';
} else {
  let useDonor=policy==='donor';
  if(policy==='gate') {
    const before=counter.ticks, save=sim.snapshot(car), scratch=applied.slice();
    const scores=[];
    for(const mode of ['donor','reference']) {
      sim.restore(save,car);
      const follow=alignedReplay(ref);
      drive(counter,car,mode==='donor' ? f=>decoded[other][f] : follow,scratch,b+3000,opts.cpLimits);
      const incompleteDonor=mode==='donor' && (car.frames!==b+3000 || car.hasFinished);
      const score=expired(car,opts.cpLimits) || incompleteDonor ? Infinity : endScore(car,ref,b+3000,G1_PARAMS,new Float64Array(3));
      scores.push(score);
    }
    sim.restore(save,car);
    gate_ticks=counter.ticks-before;
    useDonor=Number.isFinite(scores[0]) && scores[0]<=scores[1];
    accepted=useDonor;
    gate_scores=scores.map(s=>Number.isFinite(s)?s:null);
  }
  if(useDonor) {
    const before=counter.ticks;
    drive(counter,car,f=>decoded[other][f],applied,b+3000,opts.cpLimits);
    commit_ticks=counter.ticks-before;
    if(expired(car,opts.cpLimits)) terminal='deadline';
  }
  const stream=280000000+100000*development.indexOf(name)+1000*seed+worker;
  const random=rng(stream), scratch=keys.slice(), p=new Float64Array(3);
  for(let a=0;a<car.frames;a+=1000)
    for(let i=0;i<2;i++){scratch.set(keys.subarray(a,a+1000),a); opts.propose(random,scratch,a,a+1000);}
  while(!terminal && !car.hasFinished && car.frames<opts.limit) {
    const a=car.frames, stop=Math.min(opts.limit,a+1000), end=Math.min(opts.limit,stop+3000);
    const maxStep=(stop-a)+3*(end-a);
    if(counter.ticks+maxStep+reserve>cap) {terminal='budget'; break;}
    const before=counter.ticks, save=sim.snapshot(car), pool=[];
    for(let i=0;i<=2;i++) {
      sim.restore(save,car); scratch.set(applied);
      const follow=alignedReplay(ref); let candidate;
      if(i===0) {
        drive(counter,car,follow,scratch,end,opts.cpLimits);
        candidate=scratch.slice(a,stop); applied.set(candidate,a);
      } else {
        opts.propose(random,scratch,a,stop); candidate=scratch.slice(a,stop);
        drive(counter,car,(f,state)=>f<stop?candidate[f-a]:follow(f,state),scratch,end,opts.cpLimits);
      }
      pool.push({parent:0,index:i,score:endScore(car,ref,end,G1_PARAMS,p),keys:candidate});
    }
    const chosen=selectBeam(pool,1)[0];
    sim.restore(save,car);
    if(chosen) drive(counter,car,f=>chosen.keys[f-a],applied,stop);
    search_ticks+=counter.ticks-before; decisions++;
    if(!chosen) terminal='no_candidate';
  }
}
const finish_ms=car.hasFinished && car.frames<=opts.limit ? car.frames : null;
if(!terminal) terminal=finish_ms!==null ? 'finish' : 'limit';
sim.deleteCar(car);
let replay_ticks=0, nominal_game_verify_ticks=0, verified=false, input_sha256=null;
if(finish_ms!==null) {
  assert(counter.ticks+2*finish_ms<=cap);
  const before=counter.ticks, verifyCar=sim.createCar(track);
  drive(counter,verifyCar,f=>applied[f],new Uint8Array(applied.length),finish_ms+1);
  assert(verifyCar.hasFinished && verifyCar.frames===finish_ms);
  sim.deleteCar(verifyCar); replay_ticks=counter.ticks-before;
  const recording=toRecording(sim,applied,finish_ms);
  assert(sim.verify(track,recording,finish_ms));
  nominal_game_verify_ticks=finish_ms;
  input_sha256=sha(applied.subarray(0,finish_ms));
  assert.equal(sha(fromRecording(sim,recording,finish_ms,0)),input_sha256);
  verified=true;
}
assert.equal(counter.ticks,reference_ticks+prefix_ticks+gate_ticks+commit_ticks+search_ticks+replay_ticks);
assert(counter.ticks+nominal_game_verify_ticks<=cap);
const use=process.cpuUsage(cpu);
console.log(JSON.stringify({track:name,seed,worker,receiver,policy,b,base_ms:T,cap,terminal,finish_ms,
  gain_ms:finish_ms===null?0:Math.max(0,T-finish_ms),verified,input_sha256,accepted,gate_scores,decisions,
  reference_ticks,prefix_ticks,gate_ticks,commit_ticks,search_ticks,replay_ticks,
  metered_ticks:counter.ticks,nominal_game_verify_ticks,charged_tick_equivalents:counter.ticks+nominal_game_verify_ticks,
  wall_ms:Math.round(performance.now()-start),cpu_us:use.user+use.system}));
