// Headless PolyTrack physics: runs the game's own simulation worker code in a
// Node vm context, exposes per-tick stepping, and provides memory savestates.
//
// The worker bundle, physics loader and WASM come from the gitignored cache
// (tools/polysim/fetch_game.mjs); track messages from tools/polysim/capture_tracks.py.

import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import vm from "node:vm";

// Expose the worker's internals right before it drains its message queue.
// All names are in scope at this point of the 0.6.3 bundle.
const PATCH_ANCHOR = "for(const t of $o)r(t);";
const PATCH = "globalThis.__polysim={mod:t,handle:r,createCar:s,update:n,hasFinished:Xo," +
  "Recording:Qa,RecordingControls:tr,Track:Ko,Vector:R};";

function decodeTyped(value) {
  if (value && typeof value === "object") {
    if (value.__f32 !== undefined) {
      const bytes = Buffer.from(value.__f32, "base64");
      return new Float32Array(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength));
    }
    if (Array.isArray(value)) return value.map(decodeTyped);
    const out = {};
    for (const [key, item] of Object.entries(value)) out[key] = decodeTyped(item);
    return out;
  }
  return value;
}

export function loadMessage(path) {
  return decodeTyped(JSON.parse(readFileSync(path, "utf8")));
}

export async function loadSim(versionDir) {
  let worker = readFileSync(join(versionDir, "simulation_worker.bundle.js"), "utf8");
  if (worker.split(PATCH_ANCHOR).length !== 2) throw new Error("worker patch anchor not found exactly once");
  worker = worker.replace(PATCH_ANCHOR, PATCH + PATCH_ANCHOR);
  const physics = readFileSync(join(versionDir, "polytrack_physics.js"), "utf8");
  const wasm = readFileSync(join(versionDir, "polytrack_physics.wasm"));
  const posted = [];
  // The physics loader logs a harmless notice when it falls back from streaming compile.
  const quiet = (...args) => {
    if (!/wasm streaming compile failed|falling back to ArrayBuffer/.test(String(args[0]))) console.warn(...args);
  };
  const context = {
    console: { ...console, log: console.log, warn: quiet, error: quiet }, atob, btoa, performance, TextDecoder, TextEncoder, URL,
    setTimeout, clearTimeout, setInterval: () => 0, clearInterval: () => {},
    postMessage: (message) => posted.push(message),
    location: { href: "https://app-polytrack.kodub.com/0.6.3/simulation_worker.bundle.js" },
    addEventListener: () => {},
    fetch: async (url) => {
      if (!String(url).endsWith("polytrack_physics.wasm")) throw new Error(`unexpected fetch ${url}`);
      return { ok: true, arrayBuffer: async () => wasm.buffer.slice(wasm.byteOffset, wasm.byteOffset + wasm.byteLength) };
    },
  };
  context.self = context;
  vm.createContext(context);
  // Force the ArrayBuffer instantiation path (no cross-realm Response streaming).
  vm.runInContext("delete WebAssembly.instantiateStreaming;", context);
  context.importScripts = () => vm.runInContext(physics, context, { filename: "polytrack_physics.js" });
  vm.runInContext(worker, context, { filename: "simulation_worker.bundle.js" });
  for (let i = 0; i < 500 && !context.__polysim; i++) await new Promise((resolve) => setTimeout(resolve, 10));
  if (!context.__polysim) throw new Error("simulation worker did not initialise");
  return new Sim(context, posted);
}

export class Sim {
  constructor(context, posted) {
    this.context = context;
    this.api = context.__polysim;
    this.posted = posted;
    this.nextCarId = 1000;
  }

  init(initMessage) {
    this.api.handle({ data: { ...initMessage, isRealtime: false } });
  }

  testDeterminism() {
    this.api.handle({ data: { messageType: 2 } });
    return this.posted.at(-1);
  }

  /** The game's own verification path (what the leaderboard server runs). */
  verify(trackMessage, recording, targetFrames) {
    const carId = this.nextCarId++;
    this.api.handle({ data: { messageType: 1, carId, trackData: trackMessage.trackData, carRecording: recording,
      mountainVertices: trackMessage.mountainVertices, mountainOffset: trackMessage.mountainOffset, targetFrames } });
    const result = this.posted.at(-1);
    if (result?.carId !== carId) throw new Error("verify did not respond");
    return result.result;
  }

  createCar(trackMessage) {
    const { Track, Vector } = this.api;
    const track = Track.fromSaveString(trackMessage.trackData);
    if (!track) throw new Error("failed to load track");
    const start = track.getStartTransform();
    const id = this.nextCarId++;
    const offset = trackMessage.mountainOffset;
    this.api.createCar(id, trackMessage.mountainVertices, new Vector(offset.x, offset.y, offset.z), track, start);
    return { id, frames: 0, hasFinished: false, state: null };
  }

  deleteCar(car) {
    this.api.mod.ccall("deleteCarModel", "void", ["number"], [car.id]);
  }

  /** Advance one 1 ms tick; controls = {up, right, down, left, reset}. Returns the 227-byte state. */
  step(car, controls) {
    const state = this.api.update(car, controls);
    car.state = state;
    car.hasFinished = this.api.hasFinished(new Uint8Array(state));
    car.frames += 1;
    return state;
  }

  recordingControls(serialized) {
    const recording = this.api.Recording.deserialize(serialized);
    if (!recording) throw new Error("failed to deserialize recording");
    return new this.api.RecordingControls(recording);
  }

  /** Savestate = copy of WASM linear memory plus the JS car record. */
  snapshot(car) {
    return { memory: this.api.mod.HEAPU8.slice(), car: { ...car } };
  }

  restore(snapshot, car) {
    const heap = this.api.mod.HEAPU8;
    heap.set(snapshot.memory);
    if (heap.length > snapshot.memory.length) heap.fill(0, snapshot.memory.length);
    Object.assign(car, snapshot.car);
  }

  memoryBytes() {
    return this.api.mod.HEAPU8.length;
  }
}

export function stateHash(state) {
  return createHash("sha256").update(new Uint8Array(state)).digest("hex").slice(0, 16);
}

/** Minimal decode of the state record (frames, speed, flags, checkpoint, position). */
export function decodeBasic(state) {
  const bytes = new Uint8Array(state);
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  let offset = 4;
  const frames = bytes[offset] | (bytes[offset + 1] << 8) | (bytes[offset + 2] << 16);
  offset += 3;
  const speedKmh = view.getFloat32(offset, true);
  offset += 4;
  const flags = bytes[offset];
  offset += 1;
  const hasFinished = Boolean(flags & 2);
  let finishFrames = null;
  if (hasFinished) {
    finishFrames = bytes[offset] | (bytes[offset + 1] << 8) | (bytes[offset + 2] << 16);
    offset += 3;
  }
  const nextCheckpointIndex = view.getUint16(offset, true);
  offset += 2;
  const position = [0, 4, 8].map((k) => view.getFloat32(offset + k, true));
  return { frames, speedKmh, hasFinished, finishFrames, nextCheckpointIndex, position,
    wheelContacts: [8, 16, 32, 64].map((mask) => Boolean(flags & mask)) };
}
