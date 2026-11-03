// Headless simulator regression tests. They need the game files and captured
// tracks in the gitignored cache (tools/polysim/fetch_game.mjs and
// capture_tracks.py) plus a Summer 5 leaderboard export, so they skip in CI.
import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync, readFileSync} from 'node:fs';
import {loadMessage, loadSim, stateHash} from '../tools/polysim/polysim.mjs';

const dir = new URL('../.cache/polytrack/0.6.3/', import.meta.url).pathname;
const exportPath = new URL('../runs/leaderboard/summer-5-top50.json', import.meta.url).pathname;
const available = existsSync(`${dir}/tracks/summer-5.json`) && existsSync(exportPath);

test('headless world record finishes exactly and savestates are byte-exact', {skip: !available && 'game cache not present'}, async () => {
  const sim = await loadSim(dir);
  sim.init(loadMessage(`${dir}/init.json`));
  const track = loadMessage(`${dir}/tracks/summer-5.json`);
  const wr = JSON.parse(readFileSync(exportPath, 'utf8')).entries[0];
  assert.equal(sim.verify(track, wr.recording, wr.frames), true);

  const car = sim.createCar(track);
  const controls = sim.recordingControls(wr.recording);
  while (car.frames < 10000) sim.step(car, controls.getControls(car.frames));
  const snap = sim.snapshot(car);
  const reference = [];
  for (let i = 0; i < 1000; i++) reference.push(stateHash(sim.step(car, controls.getControls(car.frames))));
  sim.restore(snap, car);
  for (let i = 0; i < 1000; i++) sim.step(car, {up: false, right: false, down: true, left: true, reset: false});
  sim.restore(snap, car);
  for (let i = 0; i < 1000; i++) assert.equal(stateHash(sim.step(car, controls.getControls(car.frames))), reference[i]);
  while (!car.hasFinished && car.frames < wr.frames + 1000) sim.step(car, controls.getControls(car.frames));
  assert.equal(car.frames, wr.frames);
});
