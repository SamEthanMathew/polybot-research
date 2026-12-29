// Offline, incumbent-preserving one-pass search; no donor acquisition or networking.
import { createHash } from 'node:crypto';
import { referenceTrace, alignedReplay } from './polysim/repair.mjs';
import { rng } from './polysim/edits.mjs';
import { proposalFor } from './polysim/mechanism.mjs';
import { endScore, selectBeam, G1_PARAMS } from './polysim/search_g1.mjs';
import { CONTROLS } from './polysim/transcript.mjs';
import { BudgetExceeded, InvalidTrajectory, checkpoint, incumbentKeys, strictAdvance, tryImprove } from './acg_gate3_sim.mjs';

const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const isCount = x => Number.isSafeInteger(x) && x>=0;

/** Validate a supplied, absolute-frame donor tape; acquisition work is external.
 * A verified/successful donor is NOT assumed. Never read from a remote source. */
export function validateDonor(donor,trackId,cutoff) {
  if(donor===null) return null;
  if(!donor || donor.track_id!==trackId || donor.alignment!=='absolute' ||
      typeof donor.source_id!=='string' || !donor.source_id.trim() ||
      typeof donor.provenance!=='string' || !donor.provenance.trim() ||
      !['yes','no','unknown'].includes(donor.independent) ||
      !(donor.keys instanceof Uint8Array) || donor.keys.length<cutoff+3000 ||
      !/^[0-9a-f]{64}$/.test(donor.input_sha256 || '') || sha(donor.keys)!==donor.input_sha256 ||
      !Object.hasOwn(donor,'acquisition_ticks') || !Object.hasOwn(donor,'verifier_calls') ||
      (donor.acquisition_ticks!==null && !isCount(donor.acquisition_ticks)) ||
      (donor.verifier_calls!==null && !isCount(donor.verifier_calls)) || donor.keys.some(x=>x>15))
    throw Error('invalid supplied donor contract');
  return {keys:donor.keys.slice(), acquisition_ticks:donor.acquisition_ticks,verifier_calls:donor.verifier_calls};
}

function phase(ledger,name,upper,run) {
  ledger.reserve(name,upper); let status='exception';
  try { const result=run(); status='ok'; return result; }
  finally { ledger.close(status); }
}

function driveStrict(sim,car,policy,applied,end,deadlines,limit,ledger) {
  let state={frame:car.frames,crossed:car.state?checkpoint(car.state):0,finished:car.hasFinished};
  while(!car.hasFinished && car.frames<end) {
    const bits=policy(car.frames,car.state);
    if(!Number.isInteger(bits) || bits<0 || bits>15) throw Error('invalid control');
    applied[car.frames]=bits;
    const next=ledger.step(sim,car,CONTROLS[bits]);
    state=strictAdvance(state,car.frames,checkpoint(next),car.hasFinished,deadlines,limit);
  }
}

/** One bounded width-one sweep using two Pulse edits plus an aligned candidate.
 * The returned handle is always the verified incumbent or a verified improvement. */
function runOnePass({sim,track,trackId,incumbent,referenceKeys,referenceFrames,cutoff,deadlines,limit,
                     ledger,seed,mode,donor=null}) {
  const own=incumbentKeys(incumbent,sim,track,deadlines,limit);
  if(typeof trackId!=='string' || !trackId || !isCount(seed) || !isCount(referenceFrames) ||
     !isCount(cutoff) || cutoff===0 || cutoff%1000!==0 || cutoff>=incumbent.finish ||
     !['immediate','donor','gate'].includes(mode) || !(referenceKeys instanceof Uint8Array) ||
     referenceKeys.length<limit || referenceKeys.some(x=>x>15) ||
     limit!==referenceFrames+300 || cutoff+3000>=limit)
    throw Error('invalid one-pass inputs');
  // Immediate search does not access or charge a donor.
  const supplied=mode==='immediate' ? null : validateDonor(donor,trackId,cutoff);
  const result={incumbent,mode,donor_available:supplied!==null,accepted:null,decisions:0,reason:'not_started',
    donor_cost:mode==='immediate'?null:(supplied?{acquisition_ticks:supplied.acquisition_ticks,
                                                verifier_calls:supplied.verifier_calls}:null)};
  let car=null;
  try {
    const proxy={createCar:sim.createCar.bind(sim),deleteCar:sim.deleteCar.bind(sim),
                 step:(car,controls)=>ledger.step(sim,car,controls)};
    const ref=phase(ledger,'reference',referenceFrames+10,()=>referenceTrace(proxy,track,referenceKeys,referenceFrames));
    if(JSON.stringify(ref.crossings.map(t=>t+2000))!==JSON.stringify(deadlines)) throw Error('reference deadline mismatch');
    const applied=referenceKeys.slice();
    car=sim.createCar(track);
    phase(ledger,'prefix',cutoff,()=>driveStrict(sim,car,f=>own[f],applied,cutoff,deadlines,limit,ledger));
    if(car.hasFinished || car.frames!==cutoff) throw new InvalidTrajectory('invalid prefix');
    let useDonor=mode==='donor' && supplied!==null;
    if(mode==='gate' && supplied!==null) {
      const save=sim.snapshot(car), scratch=applied.slice(), scores=[];
      phase(ledger,'gate',6000,()=>{
        for(const arm of ['donor','reference']) {
          sim.restore(save,car);
          try {
            const follow=alignedReplay(ref);
            driveStrict(sim,car,arm==='donor'?f=>supplied.keys[f]:follow,scratch,cutoff+3000,deadlines,limit,ledger);
            // A strictly valid finish inside the rollout is a completed
            // outcome; it must be scored as a finish, not as an incomplete rollout.
            const completeDonor=arm!=='donor'||car.hasFinished||car.frames===cutoff+3000;
            scores.push(completeDonor ? endScore(car,ref,cutoff+3000,G1_PARAMS,new Float64Array(3)) : Infinity);
          } catch(e) { if(e instanceof InvalidTrajectory) scores.push(Infinity); else throw e; }
        }
      });
      sim.restore(save,car);
      useDonor=Number.isFinite(scores[0]) && scores[0]<=scores[1];
      result.accepted=useDonor;
    }
    if(useDonor) phase(ledger,'donor_commit',3000,()=>
      driveStrict(sim,car,f=>supplied.keys[f],applied,cutoff+3000,deadlines,limit,ledger));
    const propose=proposalFor('pulse'), p=new Float64Array(3);
    while(!car.hasFinished && car.frames<limit) {
      const a=car.frames, stop=Math.min(limit,a+1000), end=Math.min(limit,stop+3000);
      const random=rng(createHash('sha256').update(`${seed}:${a}`).digest().readUInt32BE(0));
      const save=sim.snapshot(car), scratch=referenceKeys.slice(), pool=[];
      const winner=phase(ledger,'search',3*(end-a)+(stop-a),()=>{
        for(let i=0;i<3;i++) {
          sim.restore(save,car); scratch.set(applied);
          const follow=alignedReplay(ref); let keys, score=Infinity;
          try {
            if(i===0) {
              driveStrict(sim,car,follow,scratch,end,deadlines,limit,ledger);
              keys=scratch.slice(a,stop); applied.set(keys,a);
            } else {
              propose(random,scratch,a,stop); keys=scratch.slice(a,stop);
              driveStrict(sim,car,(f,s)=>f<stop?keys[f-a]:follow(f,s),scratch,end,deadlines,limit,ledger);
            }
            score=endScore(car,ref,end,G1_PARAMS,p);
          } catch(e) {
            if(!(e instanceof InvalidTrajectory)) throw e;
            keys=scratch.slice(a,stop);
            if(i===0) applied.set(keys,a);
          }
          pool.push({parent:0,index:i,score,keys});
        }
        const chosen=selectBeam(pool,1)[0]; sim.restore(save,car);
        if(chosen) driveStrict(sim,car,f=>chosen.keys[f-a],applied,stop,deadlines,limit,ledger);
        return chosen;
      });
      result.decisions++;
      if(!winner) {result.reason='no_candidate'; return result;}
    }
    if(!car.hasFinished) {result.reason='limit'; return result;}
    const outcome=tryImprove(sim,track,incumbent,applied,car.frames,cutoff,deadlines,limit,ledger);
    result.incumbent=outcome.incumbent; result.reason=outcome.reason; return result;
  } catch(e) {
    if(e instanceof InvalidTrajectory || e instanceof BudgetExceeded) {result.reason=e.message; return result;}
    throw e;
  } finally { if(car) sim.deleteCar(car); }
}

// Never return a verified handle without rechecking its track and selected interface.
export function onePass(args) {
  const result=runOnePass(args);
  incumbentKeys(result.incumbent,args.sim,args.track,args.deadlines,args.limit);
  return result;
}
