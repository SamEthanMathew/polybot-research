// Private conversion only. This command emits recordings to an anonymous pipe.
// The subsequent checks use an unmodified worker in a separate GJS process.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {pathToFileURL} from "node:url";
import {environment, sha} from "./acg_penalty.mjs";
import {fromRecording, toRecording} from "./transcript.mjs";

export function rebuild(receiver, donor, cut, finish) {
  assert(Number.isInteger(cut) && cut > 0 && cut < finish);
  assert(cut <= receiver.length && cut < donor.length);
  const keys = new Uint8Array(finish);
  keys.set(receiver.subarray(0, cut));
  keys.set(donor.subarray(cut, finish), cut);
  if (donor.length < finish) keys.fill(donor.at(-1), donor.length);
  return keys;
}

export function prepare(sim, rows) {
  const sources = new Map();
  const result = [];
  for (const row of rows) {
    const {id, digest, finish} = row;
    assert(!sources.has(id));
    let recording;
    if (row.replay !== undefined) {
      recording = row.replay;
    } else {
      const keys = rebuild(sources.get(row.receiver), sources.get(row.donor), row.cut, finish);
      assert.equal(sha(keys), digest);
      recording = toRecording(sim, keys, finish);
    }
    const keys = fromRecording(sim, recording, finish, 0);
    assert.equal(sha(keys), digest);
    sources.set(id, keys);
    result.push({id, recording});
  }
  return result;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const {sim} = await environment(process.argv[2]);
  const rows = JSON.parse(readFileSync(0, "utf8"));
  console.log(JSON.stringify(prepare(sim, rows)));
}
