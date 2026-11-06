// Base-lap selection on deterministic JSON fixtures.
import test from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { loadBaseLap } from "../tools/polysim/base_lap.mjs";

const dir = mkdtempSync(join(tmpdir(), "base-lap-"));
const write = (name, value) => { const path = join(dir, name); writeFileSync(path, JSON.stringify(value)); return path; };
const exportPath = write("export.json", { entries: [{ position: 1, frames: 100, recording: "a" }, { position: 2, frames: 101, recording: "b" }] });

test("without a result file the lap comes from the export by position", () => {
  assert.equal(loadBaseLap({ exportPath, position: 2 }).recording, "b");
});

test("a result file gives its verified final lap, overriding the export", () => {
  const baseJson = write("run.json", { final_recording: "c", final_frames: 90, final_verification: { replay_frames: 90, ok: true } });
  assert.deepEqual(loadBaseLap({ exportPath, position: 1, baseJson }), { position: null, frames: 90, recording: "c", source: baseJson });
});

test("an unverified result is refused", () => {
  const baseJson = write("bad.json", { final_recording: "d", final_verification: { replay_frames: 90, ok: false } });
  assert.throws(() => loadBaseLap({ exportPath, position: 1, baseJson }), /not verified/);
});
