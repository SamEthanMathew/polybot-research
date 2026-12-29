// Independent sampled reconstruction for the handoff review. Recordings arrive
// only through stdin; stdout consists entirely of derived state values.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {environment, sha} from './polysim/acg_penalty.mjs';
import {CONTROLS, fromRecording} from './polysim/transcript.mjs';
const {name, cases} = JSON.parse(readFileSync(0,'utf8'));
const {sim,track} = await environment(name);
const result=[];
for (const c of cases) {
  const inputs={};
  for (const arm of ['standard','once']) {
    const record=c.arms[arm];
    inputs[arm]=fromRecording(sim,record.recording,record.finish_ms,0);
    assert.equal(sha(inputs[arm]),record.input_sha256);
  }
  const states=[];
  for (const arm of ['standard','once']) {
    const car=sim.createCar(track), end=c.b+3000;
    let old;
    for (let i=0;i<end;i++) {
      const tape=i<c.b?inputs[arm]:inputs[c.donor];
      sim.step(car,CONTROLS[tape[i]]);
      assert(!car.hasFinished);
      if (car.frames===end-10) old=position(car.state);
    }
    const bytes=new Uint8Array(car.state), data=new DataView(car.state);
    assert(!(bytes[11]&2));
    const p=position(car.state), q=[0,1,2,3].map(i=>data.getFloat32(26+i*4,true));
    const heading=Math.atan2(2*(q[0]*q[2]+q[3]*q[1]),1-2*(q[0]*q[0]+q[1]*q[1]))*180/Math.PI;
    states.push({p, speed:data.getFloat32(7,true)/3.6,
      v:p.map((x,i)=>(x-old[i])*100),
      contacts:[8,16,32,64].map(mask=>Number(Boolean(bytes[11]&mask))).join(''),
      cp:data.getUint16(12,true), heading});
    sim.deleteCar(car);
  }
  const [a,b]=states, diff=(x,y)=>Math.sqrt(x.reduce((s,v,i)=>s+(v-y[i])**2,0));
  result.push({seed:c.seed,worker:c.worker,donor:c.donor,
    separation_m:diff(a.p,b.p),heading_deg:Math.abs(((a.heading-b.heading+540)%360)-180),
    speed_standard_mps:a.speed,speed_once_mps:b.speed,
    speed_gap_mps:Math.abs(a.speed-b.speed),velocity_gap_10ms_mps:diff(a.v,b.v),
    contacts_standard:a.contacts,contacts_once:b.contacts,
    checkpoint_standard:a.cp,checkpoint_once:b.cp});
}
function position(state) {
  const view=new DataView(state);
  return [14,18,22].map(offset=>view.getFloat32(offset,true));
}
console.log(JSON.stringify(result));
