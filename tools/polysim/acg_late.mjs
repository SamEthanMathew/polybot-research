// Change the stage of the whole-continuation exchange within the same 122 pairs.
import assert from "node:assert/strict";
import { readFileSync,writeFileSync } from "node:fs";
import { fileURLToPath, pathToFileURL } from "node:url";
import { check, development, environment, meter, sha } from "./acg_penalty.mjs";
import { drive, stateCheckpoint, stateHeading, statePosition, stateSpeed } from "./repair.mjs";
import { fromRecording } from "./transcript.mjs";

const read = path => JSON.parse(readFileSync(path));
export function firstEdit(used, original, cut, originalFinish, stop) {
  assert(0<=cut && cut<Math.min(originalFinish,stop));
  for (let i=cut; i<Math.min(originalFinish,stop); i++)
    if (used[i]!==original[i]) return i-cut;
  return null;
}

async function main(index,dir) {
  const plan = sha(readFileSync("docs/paper/acg2027/exchange/late-plan.md"));
  assert.equal(plan, "394579d0378808d622dfe6d63e8a80f7b854a92b6085423feebcb30e1abdb8fb");
  const name = development[index];
  const {sim,track,frames:T} = await environment(name);
  const count = meter(sim), limit=T+2000;
  const filename = "results/research/acg-dec24/swap-"+name+".json";
  const cases = read(filename).cases.filter(x=>x.standard && x.once);
  const original = "results/research/acg-extension/development.json";
  const developmentHash = sha(readFileSync(original));
  assert.equal(developmentHash, "13e862f7c9b5b8a5f2f1b0fbd8b00f40f5c18748fcb90c22f6f8ee356f9361ce");
  const logs = read(original).rows.filter(r=>r.track===name);
  const results=[];
  for (const x of cases) {
    const {seed,worker,b}=x;
    const arms=["standard","once"];
    const path="runs/research/acg-extension/dev/"+name+"-"+seed+"-"+worker+".json";
    const pair=arms.map((arm,i)=>{
      const {recording,...r}=read(path).rows.find(y=>y.scheme===arm);
      assert.deepEqual(r,logs.find(y=>y.scheme===arm && y.seed===seed && y.worker===worker));
      assert.equal(r.finish_ms,x[arm].self);
      assert.equal(b,r.first_split+1000);
      assert(r.finish_ms>T-1000 && T-8000>b && r.finish_ms>b+8000);
      const keys=fromRecording(sim,recording,r.finish_ms,limit-r.finish_ms);
      assert.equal(sha(keys.subarray(0,r.finish_ms)),r.input_sha256);
      assert.equal(sha(keys.subarray(0,b)),x.prefix[i]);
      assert(sim.verify(track,recording,r.finish_ms));
      const locks=Object.fromEntries([1,3,8].map(h=>[h,sha(keys.subarray(b,b+1000*h))]));
      return {arm,keys,locks,t:r.finish_ms,hash:r.input_sha256};
    });
    const stages=[];
    for (const cut of [b,T-8000,T-3000,T-1000]) {
      const states=[];
      const trials=[];
      for (let i=0;i<2;i++) {
        const receiver=pair[i];
        for (const donor of [receiver,pair[1-i]]) {
          const car=sim.createCar(track), keys=new Uint8Array(limit);
          drive(count,car,j=>receiver.keys[j],keys,cut);
          assert.equal(car.frames,cut);
          assert(!car.hasFinished);
          const state={p:Array.from(statePosition(car.state)),v:stateSpeed(car.state),
                       cp:stateCheckpoint(car.state),heading:stateHeading(car.state)};
          if (receiver===donor) states.push(state);
          else assert.deepEqual(states[i],state);
          drive(count,car,j=>donor.keys[j],keys,limit);
          assert.deepEqual(keys.subarray(0,cut),receiver.keys.subarray(0,cut));
          assert.deepEqual(keys.subarray(cut,car.frames),donor.keys.subarray(cut,car.frames));
          const finish=car.hasFinished ? car.frames : null;
          const digest=sha(keys.subarray(0,car.frames));
          if (finish!==null) assert.equal(check(sim,track,keys,finish).input_sha256,digest);
          else assert.equal(car.frames,limit);
          const change=firstEdit(keys,receiver.keys,cut,receiver.t,car.frames);
          if (receiver===donor || change===null) {
            assert.equal(change,null);
            assert.equal(finish,receiver.t);
            assert.equal(digest,receiver.hash);
          } else assert.notEqual(digest,receiver.hash);
          if (cut===b) assert.equal(finish, x[donor.arm][receiver===donor?"self":"cross"]);
          trials.push({receiver:receiver.arm,donor:donor.arm,finish,digest,change});
          sim.deleteCar(car);
        }
      }
      const [u,v]=states;
      const d=Math.hypot(...u.p.map((a,j)=>a-v.p[j]));
      const angle=Math.abs(((u.heading-v.heading+540)%360)-180);
      if (cut===b) {
        assert.equal(d,x.position);
        assert.equal(angle,x.heading);
      }
      stages.push({cut,d,angle,speed:Math.abs(u.v-v.v),cp:[u.cp,v.cp],trials});
    }
    results.push({seed,worker,b,locks:pair.map(p=>p.locks),stages});
  }
  const script=sha(readFileSync(fileURLToPath(import.meta.url)));
  const info={name,T,plan,script,developmentHash,archive:sha(readFileSync(filename)),ticks:count.ticks,results};
  writeFileSync(dir+"/late-"+name+".json",JSON.stringify(info)+"\n");
  console.log(name,results.length,count.ticks);
}

if (process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href)
  await main(Number(process.argv[2]),process.argv[3] || "results/research/acg-exchange");
