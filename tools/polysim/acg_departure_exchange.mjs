// Play each successful continuation on both edited prefixes without checkpoint limits.
// This extra cross-check can run only in the private research tree. No controls are saved.
import assert from "node:assert/strict";
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { check, development, environment, meter, sha } from "./acg_penalty.mjs";
import { drive, stateHeading, statePosition } from "./repair.mjs";
import { fromRecording } from "./transcript.mjs";

const read = path => JSON.parse(readFileSync(path));
const ext = "results/research/acg-extension/";
const raw = "runs/research/acg-extension/";
const out = "results/research/acg-exchange/";
const filename = out + "departure.json";
const plan = sha(readFileSync("docs/paper/acg2027/exchange/departure-plan.md"));
assert.equal(plan, "ad1f98967d4a108e883703613c986a2dc1436b429193b86de964d4341128fa90");
const source = sha(readFileSync(ext + "development.json"));
assert.equal(source, "13e862f7c9b5b8a5f2f1b0fbd8b00f40f5c18748fcb90c22f6f8ee356f9361ce");
const departure = read(filename);
const original = read(ext + "development.json").rows;
const name = development[Number(process.argv[2])];
assert(name);
const {sim, track, frames:T} = await environment(name);
const counter = meter(sim), limit = T+2000;
const onTrack = r => r.track === name && r.scheme === "forced";
const forcedRows = departure.rows.filter(onTrack);
assert.equal(forcedRows.length,40);
const cases = [];
for (const forced of forcedRows) {
  const {seed, worker, first_split:a} = forced;
  const b = a+1000;
  const once = original.find(r=>r.track===name && r.seed===seed && r.worker===worker && r.scheme==="once");
  assert.equal(a,once.first_split);
  assert.notEqual(once.decisions[a/1000].choices[1],forced.selected.index);
  if (!once.verified || !forced.verified) continue;
  const id = name+"-"+seed+"-"+worker;
  const both = [
    read(raw+"dev/"+id+".json").rows.find(r=>r.scheme==="once"),
    read(raw+"departure/"+id+"-forced.json").row
  ].map(({recording,...row}, j)=>{
    assert.deepEqual(row,[once,forced][j]);
    assert(row.base_ms===T && row.finish_ms>b && row.finish_ms<=T+300);
    const keys = fromRecording(sim,recording,row.finish_ms,limit-row.finish_ms);
    assert.equal(sha(keys.subarray(0,row.finish_ms)),row.input_sha256);
    assert(sim.verify(track,recording,row.finish_ms));
    return {keys, row};
  });
  assert.deepEqual(both[0].keys.subarray(0,a),both[1].keys.subarray(0,a));
  assert.notDeepEqual(both[0].keys.subarray(a,b),both[1].keys.subarray(a,b));
  let distance, angle;
  const trials = {};
  for (let donor=0; donor<=1; donor++) {
    const {keys, row} = both[donor];
    const positions = [], headings = [];
    function play(receiver) {
      const chosen = both[receiver].keys;
      const car = sim.createCar(track);
      const applied = new Uint8Array(limit);
      drive(counter,car,i=>chosen[i],applied,b);
      assert.equal(car.frames,b);
      positions[receiver] = Array.from(statePosition(car.state));
      headings[receiver] = stateHeading(car.state);
      drive(counter,car,i=>keys[i],applied,limit);
      assert.deepEqual(applied.subarray(0,b),chosen.subarray(0,b));
      assert.deepEqual(applied.subarray(b,car.frames),keys.subarray(b,car.frames));
      const finish = car.hasFinished ? car.frames : null;
      const digest = sha(applied.subarray(0,car.frames));
      if (finish!==null) assert.equal(check(sim,track,applied,finish).input_sha256,digest);
      sim.deleteCar(car);
      return {finish, digest};
    }
    const self = play(donor);
    const cross = play(1-donor);
    assert.equal(self.finish,row.finish_ms);
    assert.equal(self.digest,row.input_sha256);
    const d = Math.hypot(...positions[0].map((v,i)=>v-positions[1][i]));
    const theta = Math.abs(((headings[0]-headings[1]+540)%360)-180);
    if (donor===0) { distance=d; angle=theta; }
    assert.equal(distance,d);
    assert.equal(angle,theta);
    trials[row.scheme] = {prefix:sha(keys.subarray(0,b)),suffix:sha(keys.subarray(b)),self,cross};
  }
  cases.push({seed,worker,b,distance,angle,...trials});
}
const path = (process.argv[3] || out)+"/edited-"+name+".json";
const script = sha(readFileSync(fileURLToPath(import.meta.url)));
writeFileSync(path,JSON.stringify({name,T,plan,script,source,departure:sha(readFileSync(filename)),ticks:counter.ticks,cases})+"\n");
console.log(name,cases.length,counter.ticks);
