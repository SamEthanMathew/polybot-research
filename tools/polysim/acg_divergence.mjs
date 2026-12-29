// Reconstruct the two prefixes again and step each under identical future inputs.
import assert from "node:assert/strict";
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { development, environment, sha } from "./acg_penalty.mjs";
import { stateCheckpoint, stateHeading, statePosition } from "./repair.mjs";
import { CONTROLS, fromRecording } from "./transcript.mjs";
import { rng } from "./edits.mjs";
import { proposalFor } from "./mechanism.mjs";

const plan = sha(readFileSync("docs/paper/acg2027/dec24/divergence-plan.md"));
assert.equal(plan,"6a3e88dc85f7b2217b53d9a5a95cfda0698bb2f8cac74d7720b315106949f3bc");
const name = development[Number(process.argv[2])];
const {sim,track,keys} = await environment(name);
const pulse = proposalFor("pulse");
const logs = JSON.parse(readFileSync("results/research/acg-extension/development.json")).rows;
const results = [];
let ticks = 0;
for(const log of logs.filter(x=>x.track===name && x.worker<8 && x.scheme==="once")) {
  const {seed,worker,stream,first_split:a} = log;
  const b = a+1000, choose = log.decisions[a/1000].winners[1];
  const random = rng(stream);
  const left = keys.slice(0,b), right = left.slice();
  for(let start=0;start<=a;start+=1000) {
    for(let i=1;i<=128;i++) {
      const proposal = keys.slice();
      pulse(random,proposal,start,start+1000);
      if(start===a && i===choose) right.set(proposal.subarray(a,b),a);
    }
  }
  const {rows} = JSON.parse(readFileSync("runs/research/acg-extension/dev/"+name+"-"+seed+"-"+worker+".json"));
  for(const donor of rows.filter(x=>x.scheme!=="relaxed" && x.verified)) {
    const input = fromRecording(sim,donor.recording,donor.finish_ms,0);
    assert.equal(sha(input),donor.input_sha256);
    assert.deepEqual(input.subarray(0,b),donor.scheme==="standard"?left:right);
    assert(input.length>b+8000);
    const cars = [sim.createCar(track),sim.createCar(track)];
    const item = {seed,worker,donor:donor.scheme,prefix:[sha(left),sha(right)],cp:[null,null],samples:[]};
    for(let f=0;f<b+8000;f++) {
      for (const j of [0,1]) {
        const car = cars[j];
        const action = f<b ? (j?right:left)[f] : input[f];
        const state = sim.step(car,CONTROLS[action]);
        ticks++;
        assert(!car.hasFinished);
        if(item.cp[j]===null && stateCheckpoint(state)>0) item.cp[j]=f+1;
      }
      const elapsed = f+1-b;
      if([0,1000,3000,5000,8000].includes(elapsed)) {
        const [x,y] = cars.map(c=>c.state);
        const other = statePosition(y);
        const d = Math.hypot(...statePosition(x).map((z,i)=>z-other[i]));
        const angle = Math.abs(((stateHeading(x)-stateHeading(y)+540)%360)-180);
        item.samples.push({elapsed,d,angle});
      }
    }
    for(const car of cars) sim.deleteCar(car);
    results.push(item);
  }
}
const target = (process.argv[3] || "results/research/acg-dec24")+"/distance-"+name+".json";
writeFileSync(target,JSON.stringify({name,plan,script:sha(readFileSync(fileURLToPath(import.meta.url))),ticks,results})+"\n");
console.log(name,ticks);
