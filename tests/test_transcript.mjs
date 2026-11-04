// Transcript helpers (tools/polysim/transcript.mjs). Needs the gitignored game
// cache and the Summer 5 export, so it skips in CI.
import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync, readFileSync} from 'node:fs';
import {loadMessage, loadSim} from '../tools/polysim/polysim.mjs';
import {LEFT, fromRecording, toRecording, verifyTranscript} from '../tools/polysim/transcript.mjs';

const dir = new URL('../.cache/polytrack/0.6.3/', import.meta.url).pathname;
const exportPath = new URL('../runs/leaderboard/summer-5-top50.json', import.meta.url).pathname;
const available = existsSync(`${dir}/tracks/summer-5.json`) && existsSync(exportPath);

test('transcripts round-trip through the game recording format and verify', {skip: !available && 'game cache not present'}, async () => {
  const sim = await loadSim(dir);
  sim.init(loadMessage(`${dir}/init.json`));
  const track = loadMessage(`${dir}/tracks/summer-5.json`);
  const wr = JSON.parse(readFileSync(exportPath, 'utf8')).entries[0];
  const keys = fromRecording(sim, wr.recording, wr.frames);
  assert.equal(toRecording(sim, keys, wr.frames), wr.recording);
  assert.equal(verifyTranscript(sim, track, keys, wr.frames).ok, true);
  assert.equal(verifyTranscript(sim, track, keys, wr.frames - 1).ok, false);
  const broken = keys.slice();
  for (let f = 1000; f < 4000; f++) broken[f] |= LEFT;  // hold left for 3 s early in the lap
  assert.equal(verifyTranscript(sim, track, broken, wr.frames).ok, false);
});
