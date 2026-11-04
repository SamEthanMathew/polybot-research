// Input transcripts: one byte per 1 ms frame with key bits, plus helpers to run,
// verify and serialise them through the game's own code.

export const UP = 1;
export const RIGHT = 2;
export const DOWN = 4;
export const LEFT = 8;
export const KEY_BITS = { up: UP, right: RIGHT, down: DOWN, left: LEFT };

export function controlsOf(bits) {
  return { up: (bits & UP) !== 0, right: (bits & RIGHT) !== 0, down: (bits & DOWN) !== 0,
    left: (bits & LEFT) !== 0, reset: false };
}

/** Transcript from a serialised game recording (frames + slack, extra frames hold the last input). */
export function fromRecording(sim, recording, frames, slack = 5000) {
  const controls = sim.recordingControls(recording);
  const keys = new Uint8Array(frames + slack);
  for (let f = 0; f < keys.length; f++) {
    const c = controls.getControls(Math.min(f, frames - 1));
    keys[f] = (c.up ? UP : 0) | (c.right ? RIGHT : 0) | (c.down ? DOWN : 0) | (c.left ? LEFT : 0);
  }
  controls.dispose?.();
  return keys;
}

/** Serialise the first ``frames`` frames as a game recording string (the game's own encoder). */
export function toRecording(sim, keys, frames) {
  const recording = new sim.api.Recording();
  for (let f = 0; f < frames; f++) recording.recordFrame(f, controlsOf(keys[f]));
  return recording.serialize();
}

/** Precomputed controls objects for all 16 key combinations (avoids per-tick allocation). */
export const CONTROLS = Array.from({ length: 16 }, (_, bits) => controlsOf(bits));

/**
 * Run a transcript on ``car`` from its current frame until finish or ``limit``.
 * ``checkpointLimits[k]`` (optional) aborts when checkpoint k is not reached by that frame.
 * Returns { finished, frames, ticks, checkpoints } where checkpoints[k] = frame of crossing k.
 */
export function runToFinish(sim, car, keys, limit, checkpointLimits = null, startCheckpoint = 0, lagMonitor = null) {
  let ticks = 0;
  let next = startCheckpoint;
  const checkpoints = [];
  let maxLag = -Infinity;
  while (!car.hasFinished && car.frames < limit) {
    const state = sim.step(car, CONTROLS[keys[car.frames] ?? 0]);
    ticks += 1;
    // next_checkpoint (uint16) sits after the flags byte; +3 bytes when finished.
    const bytes = new Uint8Array(state);
    const offset = (bytes[11] & 2) ? 15 : 12;
    const cp = bytes[offset] | (bytes[offset + 1] << 8);
    while (cp > next) { checkpoints[next] = car.frames; next += 1; }
    if (checkpointLimits && next < checkpointLimits.length && car.frames > checkpointLimits[next]) break;
    // Continuous lag monitor: time behind the reference at the car's current position.
    if (lagMonitor && car.frames % lagMonitor.everyMs === 0 && !car.hasFinished) {
      const lag = lagBehind(lagMonitor.ref, state, car.frames, lagMonitor.searchMs ?? 1000);
      if (lag > maxLag) maxLag = lag;
      if (lagMonitor.pruneMs > 0 && lag > lagMonitor.pruneMs) break;
    }
  }
  return { finished: car.hasFinished, frames: car.frames, ticks, checkpoints, maxLag };
}

/** Per-frame positions and checkpoint crossings of a transcript (reference for lag monitoring). */
export function tracePositions(sim, track, keys, frames) {
  const car = sim.createCar(track);
  const pos = new Float64Array(frames * 3);
  const crossings = [];
  let next = 0;
  while (!car.hasFinished && car.frames < frames + 10) {
    const state = sim.step(car, CONTROLS[keys[car.frames] ?? 0]);
    const view = new DataView(state);
    const bytes = new Uint8Array(state);
    const o = (bytes[11] & 2) ? 17 : 14;
    pos[(car.frames - 1) * 3] = view.getFloat32(o, true);
    pos[(car.frames - 1) * 3 + 1] = view.getFloat32(o + 4, true);
    pos[(car.frames - 1) * 3 + 2] = view.getFloat32(o + 8, true);
    const co = (bytes[11] & 2) ? 15 : 12;
    const cp = bytes[co] | (bytes[co + 1] << 8);
    while (cp > next) { crossings[next] = car.frames; next += 1; }
  }
  sim.deleteCar(car);
  return { pos, frames, crossings, finished: car.frames === frames };
}

/** Lag (ms) behind ``ref`` at the position in ``state``, searching ±searchMs around the current frame. */
export function lagBehind(ref, state, frame, searchMs) {
  const view = new DataView(state);
  const bytes = new Uint8Array(state);
  const o = (bytes[11] & 2) ? 17 : 14;
  const x = view.getFloat32(o, true), y = view.getFloat32(o + 4, true), z = view.getFloat32(o + 8, true);
  let best = frame - 1;
  let bestD = Infinity;
  const lo = Math.max(0, frame - 1 - searchMs);
  const hi = Math.min(ref.frames - 1, frame - 1 + searchMs);
  for (let j = lo; j <= hi; j++) {
    const dx = ref.pos[3 * j] - x, dy = ref.pos[3 * j + 1] - y, dz = ref.pos[3 * j + 2] - z;
    const d = dx * dx + dy * dy + dz * dz;
    if (d < bestD) { bestD = d; best = j; }
  }
  return frame - 1 - best;
}

/** Full replay from frame 0 without savestates, plus the game's own Verify on the serialised recording. */
export function verifyTranscript(sim, track, keys, frames) {
  const car = sim.createCar(track);
  const result = runToFinish(sim, car, keys, frames + 1);
  sim.deleteCar(car);
  const recording = toRecording(sim, keys, frames);
  const gameVerify = sim.verify(track, recording, frames);
  return { replay_finished: result.finished, replay_frames: result.frames, game_verify: gameVerify,
    ok: result.finished && result.frames === frames && gameVerify, recording };
}
