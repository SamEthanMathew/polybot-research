// Starting lap for a search: a leaderboard export entry by position, or the verified final lap of an earlier result JSON.

import { readFileSync } from "node:fs";

export function loadBaseLap({ exportPath, position, baseJson }) {
  if (!baseJson) return JSON.parse(readFileSync(exportPath, "utf8")).entries.find((e) => e.position === position);
  const run = JSON.parse(readFileSync(baseJson, "utf8"));
  if (run.final_verification?.ok !== true) throw new Error(`${baseJson}: final lap is not verified`);
  return { position: null, frames: run.final_verification.replay_frames, recording: run.final_recording, source: baseJson };
}
