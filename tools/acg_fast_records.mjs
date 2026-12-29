// Reproduce a complete 3-trace OO handoff and continue on common starting inputs.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {join} from "node:path";
import {fastestLap, mix} from "./acg_fast_reference.mjs";
import {regions} from "./acg_trace_control.mjs";
import {meter, sha} from "./polysim/acg_penalty.mjs";
import {loadMessage, loadSim} from "./polysim/polysim.mjs";
import {gameHashes} from "./polysim/provenance.mjs";
import {drive, referenceTrace, stateCheckpoint, stateHeading, statePosition} from "./polysim/repair.mjs";
import {CONTROLS,fromRecording} from "./polysim/transcript.mjs";
import {fieldDigest} from "./acg_finish_record.mjs";

const task=JSON.parse(readFileSync(0,"utf8"));
assert.deepEqual(Object.keys(task).sort(),["b","pair","replicate","track"]);
const {track:name,replicate,b,pair}=task;
const read=f=>JSON.parse(readFileSync(f,"utf8"));
const meta=read("results/research/acg-audit/replay.json");
const cache=join(".cache/polytrack",meta.game);
const hashes=gameHashes(cache,name);
assert.equal(meta.node,process.version);
assert.equal(meta.game,"0.6.3");
assert.deepEqual(hashes.game_files,meta.engine);
assert.equal(hashes.track.sha256,meta.tracks[name].sha256);
const lap=fastestLap(read(join("runs/tas",name+".json")),meta,name);
const sim=await loadSim(cache);
sim.init(loadMessage(join(cache,"init.json")));
const track=loadMessage(join(cache,"tracks",name+".json"));
const source=fromRecording(sim,lap.recording,lap.frames,60000-lap.frames);
const stop=b+8000, lengths={source:lap.frames}, tapes={source};
assert(lap.frames>=stop+1000);
for(const a of ["standard","once"]){
  const r=pair[a];
  assert(r.track===name && r.replicate===replicate && r.arm===a && r.base_ms===lap.frames);
  assert(r.first_split!==null && r.first_split+1000===b && r.verified && r.finish_ms>stop);
  assert.equal(r.source_sha256,sha(source.subarray(0,lap.frames)));
  lengths[a]=r.finish_ms;
  tapes[a]=fromRecording(sim,r.recording,r.finish_ms,60000-r.finish_ms);
  assert.equal(r.input_sha256,sha(tapes[a].subarray(0,r.finish_ms)));
}
const {assigned}=mix(tapes,"standard","OO",b);
const m=meter(sim),refs={};
const reserve=Object.values(lengths).reduce((a,b)=>a+b,0)+stop+1000;
assert(reserve<=159136);
for (const a of ["source","standard","once"]) refs[a]=referenceTrace(m,track,tapes[a],lengths[a]);
const refTicks=m.ticks, played=source.slice(), car=m.createCar(track);
const limits=refs.source.crossings.map(t=>t+2000);
drive(m,car,t=>assigned[t],played,stop,limits);
const frame=car.frames;
const handoff={frame,checkpoint:stateCheckpoint(car.state),early:frame<stop&&!car.hasFinished,
  finished_during_playback:car.hasFinished,input_sha256:sha(played.subarray(0,frame)),
  state_sha256:sha(new Uint8Array(car.state)),position_sha256:sha(new Uint8Array(statePosition(car.state).buffer)),
  heading_deg:stateHeading(car.state)};
const header=regions(car), parts=[];
while (car.frames<frame+1000 && !car.hasFinished){
  m.step(car,CONTROLS[source[car.frames]]);
  parts.push(Buffer.from(fieldDigest(car),"hex"));
}
const next={ticks:parts.length,finished:car.hasFinished,
  input_sha256:sha(source.subarray(frame,car.frames)),fields_sha256:sha(Buffer.concat(parts))};
m.deleteCar(car);
assert.equal(m.ticks,refTicks+frame+next.ticks);
assert(m.ticks<=reserve);
console.log(JSON.stringify({track:name,replicate,b,reference_ticks:refTicks,lengths,
  handoff,regions:header,next,reserve,ticks:m.ticks}));
