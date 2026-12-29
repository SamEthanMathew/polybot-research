// Cross-check exclusively from the two saved recordings. No regenerated prefixes.
import assert from "node:assert/strict";
import { readFileSync,writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { development, environment, meter, sha } from "./acg_penalty.mjs";
import { alignedReplay, drive, referenceTrace, stateHeading, statePosition } from "./repair.mjs";
import { fromRecording,toRecording } from "./transcript.mjs";
import { SafeSet,SAFESET_PARAMS } from "./safeset.mjs";

const read = p=>JSON.parse(readFileSync(p));
const plan = sha(readFileSync("docs/paper/acg2027/dec24/retime-plan.md"));
assert.equal(plan,"ececb364e6ea791f1e53dd75a94d97e6c96118f28f8aa47f1cadae0154341566");
const part = Number(process.argv[2]);
const name = development[Math.floor(part/2)];
const {sim,track,frames:T} = await environment(name);
const count = meter(sim), limit = T+2000, results = [];
const pairs = read("results/research/acg-dec24/swap-"+name+".json").cases;
for(const x of pairs.filter(x=>x.standard && x.once && x.worker%2===part%2)) {
  const b = x.b;
  const data = read("runs/research/acg-extension/dev/"+name+"-"+x.seed+"-"+x.worker+".json").rows;
  const pair = ["standard","once"].map((method,j)=>{
    const r = data.find(d=>d.scheme===method);
    assert.equal(b,r.first_split+1000);
    assert.equal(r.finish_ms,x[method].self);
    const keys = fromRecording(sim,r.recording,r.finish_ms,limit-r.finish_ms);
    assert.equal(sha(keys.subarray(0,b)),x.prefix[j]);
    assert.equal(sha(keys.subarray(0,r.finish_ms)),r.input_sha256);
    assert(sim.verify(track,r.recording,r.finish_ms));
    return {keys,frames:r.finish_ms,method};
  });
  for(const j of [0,1]) {
    const donor = pair[j], receiver = pair[1-j];
    const ref = referenceTrace(count,track,donor.keys,donor.frames);
    const gate = new SafeSet(SAFESET_PARAMS);
    assert(gate.addLap(ref));
    let u;
    function run(kind) {
      const car = sim.createCar(track), applied = new Uint8Array(limit);
      drive(count,car,i=>receiver.keys[i],applied,b);
      assert.deepEqual(applied.subarray(0,b),receiver.keys.subarray(0,b));
      const hit = gate.nearest(statePosition(car.state),stateHeading(car.state));
      assert(hit);
      if(u!==undefined) assert.equal(hit.row+1,u);
      u = hit.row+1;
      const offset = kind==="match" ? u-b : 0;
      const policy = kind==="aligned" ? alignedReplay(ref) : i=>donor.keys[Math.min(i+offset,limit-1)];
      drive(count,car,policy,applied,limit);
      const time = car.hasFinished?car.frames:null;
      if(time!==null) assert(sim.verify(track,toRecording(sim,applied,time),time));
      const changed = Buffer.compare(applied.subarray(b,car.frames),donor.keys.subarray(b,car.frames))!==0;
      sim.deleteCar(car);
      return {time,changed};
    }
    const clock = run("clock");
    assert.equal(clock.time,x[donor.method].cross);
    assert(!clock.changed);
    const match = u===b?clock:run("match");
    const aligned = run("aligned");
    results.push({seed:x.seed,worker:x.worker,donor:donor.method,b,u,clock,match,aligned,
      key:sha(Buffer.concat([receiver.keys.subarray(0,b),donor.keys.subarray(b)]))});
  }
}
const file = (process.argv[3] || "results/research/acg-dec24")+"/check-"+part+".json";
writeFileSync(file,JSON.stringify({name,plan,script:sha(readFileSync(fileURLToPath(import.meta.url))),T,ticks:count.ticks,results})+"\n");
console.log(part,count.ticks);
