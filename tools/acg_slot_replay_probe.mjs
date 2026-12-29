import {readFileSync} from "node:fs";
import assert from "node:assert/strict";
import {handoff, openJob, rollout} from "./acg_slot_replay_core.mjs";
import {recordBody} from "./acg_slot_replay_payload.mjs";

const job = await openJob(JSON.parse(readFileSync(0,"utf8")));
job.sim.snapshot = job.sim.restore = () => { throw new Error("unexpected state operation"); };
assert.equal(job.info.stream,280007000);
let first, template, firstBody;
const changes = [], lengths = new Set();
for (let i=0; i<129; i++) {
  const c = job.create();
  handoff(job,c);
  const buffer = new Uint8Array(c.state);
  const body = recordBody(c);
  first ??= buffer.slice();
  firstBody ??= body.slice();
  lengths.add(body.length + 4);
  const offsets = [];
  for (let pos=4; pos<buffer.length; pos++) if (buffer[pos] !== first[pos]) offsets.push(pos);
  if (offsets.length || firstBody.length !== body.length) {
    changes.push({i, offsets, decoded_equal:Buffer.compare(firstBody,body) === 0});
  }
  const result = rollout(job,c,i,job.stop+1000,job.stop+4000,template);
  template ??= result.segment;
  job.dispose(c);
}
console.log(JSON.stringify({ticks:job.ticks, length:first.length, ends:[...lengths], changes}));
