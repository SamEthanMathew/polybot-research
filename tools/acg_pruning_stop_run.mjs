// Offline fixed-playback pilot; recordings in stdin/stdout are private.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { check, config, development, environment, meter, sha } from './polysim/acg_penalty.mjs';
import { skipDecisions, splicePrefix, expired } from './polysim/acg_release.mjs';
import { rng } from './polysim/edits.mjs';
import { alignedReplay, drive, referenceTrace, stateCheckpoint } from './polysim/repair.mjs';
import { endScore, G1_PARAMS, selectBeam } from './polysim/search_g1.mjs';
import { fromRecording } from './polysim/transcript.mjs';
import { canStart } from './acg_pruning_contract.mjs';

const request = JSON.parse(readFileSync(0, 'utf8'));
const {pair,receiver,policy} = request;
assert(['standard','once'].includes(receiver) && policy==='short');
const {track:name,seed,worker,split,standard,once}=pair;
const b=split+1000, stop=b+8000, cap=8000000;
const job=development.indexOf(name);
assert(job>=0);
const stream=280000000+100000*job+1000*seed+worker;
const env=await environment(name), {sim,track,keys,frames:T}=env;
const counter=meter(sim), start=performance.now(), cpu=process.cpuUsage();
const arms={standard,once}, decoded={};
for(const arm of ['standard','once']) {
  assert(arms[arm].finish_ms>stop && arms[arm].finish_ms<=T+300);
  decoded[arm]=fromRecording(sim,arms[arm].recording,arms[arm].finish_ms,0);
  assert.equal(sha(decoded[arm]),arms[arm].input_sha256);
}
assert(T+10+stop<=cap);
const ref=referenceTrace(counter,track,keys,T), opts=config(ref);
assert.equal(opts.limit,T+300);
const donor=receiver==='standard'?'once':'standard';
const inputs=splicePrefix(keys,decoded[receiver],decoded[donor],b,8000), applied=keys.slice();
const car=sim.createCar(track);
drive(counter,car,i=>inputs[i],applied,stop,opts.cpLimits);
assert(!car.hasFinished && car.frames===stop && !expired(car,opts.cpLimits));
const prefixTicks=car.frames, random0=rng(stream);
let draws=0;
const random=()=>{draws++;return random0();};
skipDecisions(opts.propose,random,keys,stop);
const drawsAtRelease=draws, path=[], scratch=ref.keys.slice(), p=new Float64Array(3);
let finalPool=null;
let censored=false;
const horizon=policy==='original'?3000:0;
while(car.frames<opts.limit && !car.hasFinished) {
  const a=car.frames, endAction=Math.min(opts.limit,a+1000), end=Math.min(opts.limit,endAction+horizon);
  if(!canStart(counter.ticks,cap,a,opts.limit,horizon)){censored=true;break;}
  const startTicks=counter.ticks, save=sim.snapshot(car), pool=[], observed=[];
  let expiredAtHorizon=0;
  for(let i=0;i<=128;i++) {
    sim.restore(save,car); scratch.set(applied);
    const follow=alignedReplay(ref); let segment;
    if(i===0) {
      drive(counter,car,follow,scratch,end,opts.cpLimits);
      segment=scratch.slice(a,endAction); applied.set(segment,a);
    } else {
      opts.propose(random,scratch,a,endAction); segment=scratch.slice(a,endAction);
      drive(counter,car,(f,state)=>f<endAction?segment[f-a]:follow(f,state),scratch,end,opts.cpLimits);
    }
    const isExpired=!car.hasFinished && expired(car,opts.cpLimits);
    if(car.frames===end && isExpired) expiredAtHorizon++;
    const score=endScore(car,ref,end,G1_PARAMS,p), cp=stateCheckpoint(car.state);
    const deadline=cp<opts.cpLimits.length ? opts.cpLimits[cp] : null;
    const reason=car.hasFinished ? 'finish' : car.frames<end ? (isExpired?'checkpoint_timeout':'unexpected_early_stop') :
      (isExpired?'horizon_timeout':'horizon');
    if(reason==='unexpected_early_stop') throw new Error('unexplained early candidate stop');
    observed.push({index:i,stop_frame:car.frames,checkpoint:cp,deadline,reason,finite:Number.isFinite(score)});
    pool.push({parent:0,index:i,score,keys:segment});
  }
  const chosen=selectBeam(pool,1)[0], finite=pool.filter(x=>Number.isFinite(x.score)).length;
  sim.restore(save,car);
  if(chosen) drive(counter,car,f=>chosen.keys[f-a],applied,endAction);
  path.push({a,steps:counter.ticks-startTicks,draws,index:chosen?.index??-1,finite,
    expired_at_horizon:expiredAtHorizon});
  if(!chosen) {finalPool={start_frame:a,horizon_frame:end,candidates:observed};break;}
}
const time=car.hasFinished?car.frames:null, endFrame=car.frames;
const terminal=censored?'budget':time!==null?'finish':path.at(-1)?.index===-1?'no_candidate':'limit';
sim.deleteCar(car);
assert(counter.ticks<=cap && counter.ticks===T+prefixTicks+path.reduce((n,x)=>n+x.steps,0));
const used=process.cpuUsage(cpu);
const result={track:name,seed,worker,receiver,b,h:8000,mode:'exchange',policy,stream,
  base_ms:T,cap,terminal,end_frame:endFrame,prefix_ticks:prefixTicks,draws:drawsAtRelease,path,
  prefix_sha256:sha(applied.subarray(0,b)),lock_sha256:sha(inputs.subarray(b,stop)),
  ticks:counter.ticks,cpu_us:used.user+used.system,wall_ms:Math.round(performance.now()-start),
  finish_ms:time,verified:null,input_sha256:null};
if(time!==null) Object.assign(result,check(sim,track,applied,time),{verified:true});
assert.equal(terminal,'no_candidate');
assert(finalPool && finalPool.candidates.length===129 && finalPool.candidates.every(c=>!c.finite));
result.final_pool=finalPool;
console.log(JSON.stringify(result));
