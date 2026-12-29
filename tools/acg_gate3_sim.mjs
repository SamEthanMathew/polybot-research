// Offline engine adapter. No network, search policy or study schedule.
import { createHash } from 'node:crypto';
import { performance } from 'node:perf_hooks';
import { CONTROLS, toRecording } from './polysim/transcript.mjs';
import { bindContext, requireContext } from './acg_gate3_guard.mjs';

export class InvalidTrajectory extends Error {}
export class BudgetExceeded extends Error {}
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const natural = (x, name) => { if (!Number.isSafeInteger(x) || x < 0) throw Error(`invalid ${name}`); };

export class Ledger {
  constructor(tickCap, verifierCap) {
    natural(tickCap, 'tick cap'); natural(verifierCap, 'verifier cap');
    Object.assign(this, {tickCap, verifierCap, ticks:0, verifierCalls:0, phase:null, verifierReserved:false,
      phases:[], verifications:[]});
  }
  reserve(name, max) {
    natural(max, 'reservation');
    if (!name || this.phase) throw Error('phase already active or name absent');
    if (this.ticks + max > this.tickCap) throw new BudgetExceeded('tick reservation');
    this.phase = {name, reserved:max, steps:0, status:'started'};
  }
  step(sim, car, controls) {
    if (!this.phase) throw Error('step without reservation');
    if (this.phase.steps >= this.phase.reserved) throw new BudgetExceeded('phase reservation');
    this.phase.steps++; this.ticks++; // Charge before entering the engine, even on exception.
    return sim.step(car,controls);
  }
  close(status) {
    if (!this.phase || !status) throw Error('no phase or status');
    this.phase.status=status; this.phases.push(this.phase); this.phase=null;
  }
  reserveVerifier() {
    if (this.phase || this.verifierReserved) throw Error('phase or verifier reservation active');
    if (this.verifierCalls >= this.verifierCap) throw new BudgetExceeded('verifier call reservation');
    this.verifierReserved=true;
  }
  cancelVerifier() {
    if (this.phase || !this.verifierReserved) throw Error('no idle verifier reservation');
    this.verifierReserved=false;
  }
  verify(sim,track,recording,frames) {
    if (this.phase || !this.verifierReserved) throw Error('verifier not reserved');
    this.verifierReserved=false; this.verifierCalls++;
    const cpu=process.cpuUsage(), started=performance.now(); let result=false, status='exception';
    try { result=sim.verify(track,recording,frames); status=result?'pass':'fail'; return result; }
    finally { const used=process.cpuUsage(cpu); this.verifications.push({frames,status,
      cpu_us:used.user+used.system,wall_ms:performance.now()-started}); }
  }
}

export function checkpoint(state) {
  const bytes = new Uint8Array(state), i=(bytes[11]&2) ? 15 : 12;
  return bytes[i] | (bytes[i+1] << 8);
}

export function strictAdvance(previous, frame, crossed, finished, deadlines, finalLimit) {
  if(!previous || !Array.isArray(deadlines) || typeof previous.finished!=='boolean' || typeof finished!=='boolean')
    throw Error('invalid state or deadlines');
  for (const [name,value] of Object.entries({frame,crossed,finalLimit,previousFrame:previous.frame,previousCrossed:previous.crossed})) natural(value,name);
  if(deadlines.some((d,i)=>!Number.isSafeInteger(d)||d<0||(i>0&&d<deadlines[i-1]))) throw Error('invalid deadlines');
  if (frame!==previous.frame+1 || crossed<previous.crossed || crossed>deadlines.length || previous.finished)
    throw Error('invalid state transition');
  if(previous.frame>finalLimit || (previous.crossed<deadlines.length && previous.frame>deadlines[previous.crossed]))
    throw new InvalidTrajectory('previous boundary already invalid');
  if (frame>finalLimit) throw new InvalidTrajectory('final limit exceeded');
  for(let i=previous.crossed;i<crossed;i++)
    if(frame>deadlines[i]) throw new InvalidTrajectory(`late crossing ${i}`);
  if(crossed<deadlines.length && frame>deadlines[crossed]) throw new InvalidTrajectory(`unpassed checkpoint ${crossed}`);
  if(finished && crossed!==deadlines.length) throw new InvalidTrajectory('missing required checkpoint');
  return {frame,crossed,finished};
}

/** All simulator steps use the supplied ledger. Strict verification is from tick zero. */
export function replay(sim,track,keys,frames,deadlines,finalLimit,ledger,name='replay') {
  natural(frames,'frames'); natural(finalLimit,'final limit');
  if (!(keys instanceof Uint8Array) || keys.length<frames || frames>finalLimit || !Array.isArray(deadlines) ||
      deadlines.some((d,i)=>!Number.isSafeInteger(d)||d<0||(i>0&&d<deadlines[i-1]))) throw Error('bad replay inputs');
  if(keys.subarray(0,frames).some(bits=>bits>15)) throw Error('invalid control bits');
  ledger.reserve(name,frames); let car=null; const crossings=[];
  let state={frame:0,crossed:0,finished:false}, status='error';
  try {
    car=sim.createCar(track);
    while(car.frames<frames && !car.hasFinished) {
      const buffer=ledger.step(sim,car,CONTROLS[keys[car.frames]]);
      const count=checkpoint(buffer);
      const next=strictAdvance(state,car.frames,count,car.hasFinished,deadlines,finalLimit);
      for(let i=state.crossed;i<next.crossed;i++) crossings.push(car.frames);
      state=next;
    }
    if (!car.hasFinished || car.frames!==frames) throw new InvalidTrajectory('finish mismatch');
    status='ok'; return {finish:car.frames,crossings,input_sha256:digest(keys.subarray(0,frames))};
  } finally { try { if(car) sim.deleteCar(car); } finally { ledger.close(status); } }
}

// Evidence objects originate only in this module after strict replay + the game's
// verifier both pass. This prevents treating a bare metadata flag as verification.
const evidence = new WeakMap();
export function incumbentKeys(incumbent,sim,track,deadlines,finalLimit) {
  if(!evidence.has(incumbent)) throw Error('incumbent has not been verified in this process');
  const prior=evidence.get(incumbent);
  requireContext(prior.binding,sim,track);
  if(JSON.stringify(deadlines)!==prior.deadlines || finalLimit!==prior.finalLimit)
    throw Error('incumbent belongs to different engine, track or deadlines');
  return prior.keys.slice();
}
export function verifyComplete(sim,track,keys,frames,deadlines,finalLimit,ledger) {
  const binding=bindContext(sim,track);
  ledger.reserveVerifier(); let replayed;
  try { replayed=replay(sim,track,keys,frames,deadlines,finalLimit,ledger); requireContext(binding,sim,track); }
  catch(e) { ledger.cancelVerifier(); throw e; }
  let recording;
  try { recording=toRecording(sim,keys,frames); requireContext(binding,sim,track); }
  catch(e) { ledger.cancelVerifier(); throw e; }
  const verified=ledger.verify(sim,track,recording,frames);
  requireContext(binding,sim,track);
  if(!verified) throw new InvalidTrajectory('game verifier rejected');
  const output=Object.freeze({...replayed,crossings:Object.freeze([...replayed.crossings])});
  evidence.set(output,{keys:keys.slice(0,frames),binding,deadlines:JSON.stringify(deadlines),finalLimit}); return output;
}

/** Candidate must share the exact prefix and be both strictly valid and game-verified.
 * A resource limit or invalid candidate preserves incumbent; infrastructure errors propagate. */
export function tryImprove(sim,track,incumbent,candidate,frames,cutoff,deadlines,finalLimit,ledger) {
  const ownKeys=incumbentKeys(incumbent,sim,track,deadlines,finalLimit);
  natural(cutoff,'cutoff'); natural(frames,'candidate frames');
  if(!(candidate instanceof Uint8Array) || cutoff>incumbent.finish || cutoff>frames || candidate.length<frames ||
      !Buffer.from(candidate.subarray(0,cutoff)).equals(Buffer.from(ownKeys.subarray(0,cutoff))))
    return {incumbent, reason:'prefix_mismatch'};
  if(frames>=incumbent.finish) return {incumbent,reason:'not_faster'};
  try {
    const replacement=verifyComplete(sim,track,candidate,frames,deadlines,finalLimit,ledger);
    incumbentKeys(incumbent,sim,track,deadlines,finalLimit);
    return {incumbent:replacement,reason:'improved'};
  } catch(e) {
    if(e instanceof InvalidTrajectory || e instanceof BudgetExceeded) {
      incumbentKeys(incumbent,sim,track,deadlines,finalLimit);
      return {incumbent,reason:e.message};
    }
    throw e;
  }
}
