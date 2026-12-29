// Dedicated offline re-run. No parent search path or success is passed to this process.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {pathToFileURL} from "node:url";
import {check, config, environment, meter, sha} from "./polysim/acg_penalty.mjs";
import {expired, skipDecisions, sweepFrom} from "./polysim/acg_release.mjs";
import {rng} from "./polysim/edits.mjs";
import {drive, referenceTrace, stateCheckpoint, stateHeading, statePosition} from "./polysim/repair.mjs";
import {fromRecording} from "./polysim/transcript.mjs";
import {COLUMNS, decodeRow} from "./polysim/record_states.mjs";
import {fieldDigest} from "./acg_finish_record.mjs";

const arms = ["standard", "once"];
export function regions(car) {
  const bytes = new Uint8Array(car.state);
  const row = decodeRow(car.state, new Float64Array(COLUMNS.length));
  // New offset computation from the decoded optional fields. Compare the
  // raw span with the original implementation which reads the packed flags.
  const contacts = row[18]+row[19]+row[20]+row[21];
  const end = 4+3+4+1+3*row[3]+2+3*4+4*4+1+4*row[13]+24*contacts+16*4+4+1;
  assert(Number.isInteger(end) && end<=bytes.length);
  const fields_sha256 = sha(bytes.subarray(4,end));
  assert.equal(fields_sha256,fieldDigest(car));
  const header_matches_id = new DataView(bytes.buffer,bytes.byteOffset,4).getUint32(0,true)===car.id;
  return {size:bytes.length, end, header_matches_id, header_sha256:sha(bytes.subarray(0,4)),
    fields_sha256, tail_sha256:sha(bytes.subarray(end)), numeric_sha256:sha(new Uint8Array(row.buffer))};
}

export function assign(source, tapes, receiver, order, b) {
  assert(arms.includes(receiver) && /^(OO|OB|BO|BB)$/.test(order));
  assert(Number.isInteger(b) && b>0 && b%1000===0);
  const other = arms.find(v=>v!==receiver);
  const keys = source.slice();
  keys.set(tapes[receiver].subarray(0,b));
  for (let i=0;i<2;i++) {
    const start = b+i*4000;
    const donor = order[i]==="O" ? receiver : other;
    assert(tapes[donor].length >= start+4000 && keys.length >= start+4000);
    keys.set(tapes[donor].subarray(start,start+4000),start);
  }
  return keys;
}

export function run(task,env) {
  assert.deepEqual(Object.keys(task).sort(),["b","order","pair","receiver","replicate","stream","traces","track"]);
  const {track:name,replicate,receiver,order,b,stream,pair,traces} = task;
  assert(traces===1 || traces===3);
  assert(Number.isSafeInteger(stream) && stream>=870_000_000 && stream<880_000_000);
  const {sim,track,keys:source,frames:T} = env;
  const stop=b+8000, limit=T+300, lengths={source:T}, tapes={source};
  const sourceHash=sha(source.subarray(0,T));
  for (const arm of arms) {
    const r=pair[arm];
    assert(r.arm===arm && r.track===name && r.replicate===replicate && r.base_ms===T);
    assert(r.first_split!==null && r.first_split+1000===b && r.source_sha256===sourceHash);
    assert(r.verified && r.finish_ms>stop && r.finish_ms<=limit);
    lengths[arm]=r.finish_ms;
    tapes[arm]=fromRecording(sim,r.recording,r.finish_ms,60000-r.finish_ms);
    assert.equal(sha(tapes[arm].subarray(0,r.finish_ms)),r.input_sha256);
  }
  const assigned=assign(source,tapes,receiver,order,b);
  const count=meter(sim), refs={};
  assert(9*limit+2*stop+517_000*Math.ceil((limit-stop)/1000)<20_000_000);
  for (const name of ["source",...arms].slice(0,traces)) {
    refs[name]=referenceTrace(count,track,tapes[name],lengths[name]);
  }
  const ref=refs.source, opts=config(ref), reference_ticks=count.ticks;
  assert.equal(reference_ticks,T+(traces===1?0:lengths.standard+lengths.once));
  assert.equal(opts.limit,limit);
  const car=count.createCar(track), applied=ref.keys.slice();
  drive(count,car,f=>assigned[f],applied,stop,opts.cpLimits);
  const locked=car.hasFinished, frame=car.frames, early=!locked && expired(car,opts.cpLimits);
  assert(frame>=b && frame<=stop && (early || locked || frame===stop));
  assert.deepEqual(applied.subarray(0,frame),assigned.subarray(0,frame));
  assert.deepEqual(applied.subarray(frame),ref.keys.subarray(frame));
  const handoff={frame,checkpoint:stateCheckpoint(car.state),early,finished_during_playback:locked,
    input_sha256:sha(applied.subarray(0,frame)),state_sha256:sha(new Uint8Array(car.state)),
    position_sha256:sha(new Uint8Array(statePosition(car.state).buffer)),heading_deg:stateHeading(car.state)};
  const record={track:name,replicate,receiver,order,b,stream,traces,base_ms:T,limit_ms:limit,guide_sha256:sourceHash,
    reference_ticks,checkpoint_limits:opts.cpLimits,prefix_sha256:sha(assigned.subarray(0,b)),
    lock_sha256:sha(assigned.subarray(b,stop)),handoff,regions:regions(car),ticks:count.ticks};
  assert.equal(record.ticks,reference_ticks+frame);
  if (traces===3) {
    count.deleteCar(car);
    return record;
  }
  const next=rng(stream);
  let n=0;
  const random=()=>{n++; return next();};
  skipDecisions(opts.propose,random,source,stop);
  const draws=n;
  const path=early||locked?[]:sweepFrom(count,car,ref,applied,opts,random,()=>n);
  const end_frame=car.frames, finish_ms=car.hasFinished?end_frame:null;
  const terminal=early?"deadline":finish_ms!==null?"finish":path.at(-1).index<0?"no_candidate":"limit";
  count.deleteCar(car);
  assert.equal(count.ticks,record.ticks+path.reduce((s,p)=>s+p.steps,0));
  assert.deepEqual(applied.subarray(0,frame),assigned.subarray(0,frame));
  assert(n<100_000 && draws>0 && count.ticks<=record.ticks+Math.ceil((limit-stop)/1000)*517_000);
  Object.assign(record,{draws,path,ticks:count.ticks,terminal,end_frame,finish_ms,input_sha256:null,verified:null});
  if (finish_ms!==null) Object.assign(record,check(sim,track,applied,finish_ms),{verified:true});
  return record;
}

if (process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  const task=JSON.parse(readFileSync(0,"utf8"));
  console.log(JSON.stringify(run(task,await environment(task.track))));
}
