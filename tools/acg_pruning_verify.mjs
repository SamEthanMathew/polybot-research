// Fresh-process success replay and strict crossing audit; payload stays private.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { check, environment, sha } from './polysim/acg_penalty.mjs';
import { fromRecording, tracePositions } from './polysim/transcript.mjs';
const row=JSON.parse(readFileSync(0,'utf8')), start=performance.now(), cpu=process.cpuUsage();
assert(row.verified===true && row.finish_ms!==null);
const {sim,track,keys,frames}=await environment(row.track);
const reference=tracePositions(sim,track,keys,frames);
assert(reference.finished);
const input=fromRecording(sim,row.recording,row.finish_ms,0);
assert.equal(sha(input),row.input_sha256);
assert.equal(check(sim,track,input,row.finish_ms).input_sha256,row.input_sha256);
const trace=tracePositions(sim,track,input,row.finish_ms);
assert(trace.finished && trace.crossings.length===reference.crossings.length);
const violations=trace.crossings.map((frame,i)=>({checkpoint:i,frame,limit:reference.crossings[i]+2000}))
  .filter(x=>x.frame>x.limit);
const cost=process.cpuUsage(cpu);
console.log(JSON.stringify({fresh_process_verified:true, strict_violations:violations,
  candidate_crossings:trace.crossings,reference_crossings:reference.crossings,
  verification_replay_ticks:2*row.finish_ms+frames, verifier_calls:1,
  cpu_us:cost.user+cost.system,wall_ms:Math.round(performance.now()-start)}));
