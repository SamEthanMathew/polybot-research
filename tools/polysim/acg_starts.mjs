// Compare earlier study inputs under neutral source labels. No controls are exported.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync, writeFileSync} from "node:fs";
import {gameHashes} from "./provenance.mjs";
import {loadMessage, loadSim} from "./polysim.mjs";
import {fromRecording} from "./transcript.mjs";

const read = f => JSON.parse(readFileSync(f, "utf8"));
const hash = buffer => createHash("sha256").update(buffer).digest("hex");
const output = "results/research/acg-audit/";
const meta = read(output + "replay.json");
const cache = ".cache/polytrack/" + meta.game;
assert.equal(process.version, meta.node);
const sim = await loadSim(cache);
sim.init(loadMessage(cache + "/init.json"));
const pairs = [];

function compare(track, a, b, nameA, nameB) {
  const left = fromRecording(sim, a.recording, a.frames, 0);
  const right = fromRecording(sim, b.recording, b.frames, 0);
  const n = left.findIndex((v, k) => v !== right[k]);
  assert(n >= 0 && n < Math.min(a.frames, b.frames));
  const prefix = hash(left.subarray(0, n));
  assert.equal(prefix, hash(right.subarray(0, n)));
  const leftNext = hash(left.subarray(0, n + 1)), rightNext = hash(right.subarray(0, n + 1));
  assert.notEqual(leftNext, rightNext);
  pairs.push({track, left: nameA, right: nameB, left_ms: a.frames, right_ms: b.frames, shared_ms: n,
    shared_sha256: prefix, left_next_sha256: leftNext, right_next_sha256: rightNext});
}

for (const [track, data] of Object.entries(meta.tracks)) {
  if (Object.keys(data.finals).length === 0) continue;
  assert.deepEqual(gameHashes(cache, track).game_files, meta.engine);
  const tas = read("runs/tas/" + track + ".json");
  assert.equal(tas.source_commit, meta.tas_commit);
  const base = tas.entries.at(-1), target = tas.entries[0];
  assert.equal(base.frames, data.tas.at(-1).frames);
  assert.equal(target.frames, data.tas[0].frames);
  compare(track, base, target, "tas-start", "tas-target");
  if (track === "summer-5") {
    const lap = read("runs/leaderboard/summer-5-top50.json").entries.find(e => e.position === 1);
    assert.equal(lap.frames, data.human[0].frames);
    compare(track, lap, base, "leaderboard", "tas-start");
  }
}
assert.equal(pairs.length, 6);
writeFileSync(process.argv[2] ?? output + "start_overlap.json", JSON.stringify(pairs, null, 1) + "\n");
