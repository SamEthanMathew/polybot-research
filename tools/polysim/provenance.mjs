// Provenance block for result JSONs (CLAUDE.md section 5): commit, config, game version and game hashes.
// Runs once in the main thread before any worker starts, and draws no randomness, so it cannot change search behaviour.

import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";

export function sha256File(path) {
  return createHash("sha256").update(readFileSync(path)).digest("hex");
}

function git(args, cwd) {
  return execFileSync("git", args, { cwd, encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).trim();
}

/** Commit of `repoDir`, and whether tracked files differ from it. Null outside a git repository. */
export function gitState(repoDir = process.cwd()) {
  try {
    return { commit: git(["rev-parse", "HEAD"], repoDir), dirty: git(["status", "--porcelain", "--untracked-files=no"], repoDir) !== "" };
  } catch {
    return { commit: null, dirty: null };
  }
}

/** Hashes of the regular files directly in `versionDir`, sorted by name, and of the one track used. */
export function gameHashes(versionDir, trackName) {
  const files = {};
  for (const name of readdirSync(versionDir).sort()) {
    if (statSync(join(versionDir, name)).isFile()) files[name] = sha256File(join(versionDir, name));
  }
  return { game_files: files, track: { name: trackName, sha256: sha256File(join(versionDir, "tracks", `${trackName}.json`)) } };
}

export function provenance({ versionDir, trackName, gameVersion, seed, config, argv = process.argv.slice(2), repoDir = process.cwd() }) {
  return { ...gitState(repoDir), node: process.version, argv, seed, config, game_version: gameVersion, ...gameHashes(versionDir, trackName) };
}
