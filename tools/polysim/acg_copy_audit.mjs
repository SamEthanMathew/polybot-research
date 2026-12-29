// Provide digests alone for the classification of unchanged incumbent laps.
import assert from "node:assert/strict";
import { readFileSync,writeFileSync } from "node:fs";
import { environment,transfer,sha } from "./acg_penalty.mjs";
const data = {};
for (const name of transfer) {
  const {keys,frames} = await environment(name);
  data[name] = sha(keys.subarray(0,frames));
  const entries = JSON.parse(readFileSync("runs/tas/"+name+".json")).entries;
  const times = entries.map(r=>r.frames);
  assert.equal(Math.min(...times),times[0]);
  assert.equal(Math.max(...times),frames);
}
const target = (process.argv[2] || "results/research/acg-dec24")+"/start_hashes.json";
const payload = JSON.stringify(data)+"\n";
if (process.argv[2]) writeFileSync(target,payload);
else assert.equal(readFileSync(target,"utf8"),payload);
