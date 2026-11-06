// Provenance block on deterministic fixtures: no game files or live access.
import test from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { gameHashes, gitState, provenance, sha256File } from "../tools/polysim/provenance.mjs";

const hex = (text) => createHash("sha256").update(text).digest("hex");

function fixture() {
  const dir = mkdtempSync(join(tmpdir(), "prov-"));
  mkdirSync(join(dir, "tracks"));
  writeFileSync(join(dir, "b.wasm"), "wasm");
  writeFileSync(join(dir, "a.js"), "js");
  writeFileSync(join(dir, "tracks", "summer-5.json"), "track");
  return dir;
}

function repo() {
  const dir = mkdtempSync(join(tmpdir(), "prov-git-"));
  const git = (...args) => execFileSync("git", ["-c", "user.name=t", "-c", "user.email=t@example.invalid", ...args], { cwd: dir, stdio: "ignore" });
  git("init", "-q");
  writeFileSync(join(dir, "f.txt"), "1");
  git("add", "f.txt");
  git("commit", "-q", "-m", "c");
  return dir;
}

test("sha256File matches a known digest", () => {
  const path = join(fixture(), "a.js");
  assert.equal(sha256File(path), hex("js"));
  assert.equal(hex(""), "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
});

test("gameHashes covers top-level files sorted and only the track used", () => {
  const hashes = gameHashes(fixture(), "summer-5");
  assert.deepEqual(Object.keys(hashes.game_files), ["a.js", "b.wasm"]);
  assert.equal(hashes.game_files["b.wasm"], hex("wasm"));
  assert.deepEqual(hashes.track, { name: "summer-5", sha256: hex("track") });
});

test("gitState reports a clean commit, then dirty tracked changes only", () => {
  const dir = repo();
  const clean = gitState(dir);
  assert.match(clean.commit, /^[0-9a-f]{40}$/);
  assert.equal(clean.dirty, false);
  writeFileSync(join(dir, "untracked.txt"), "x");
  assert.equal(gitState(dir).dirty, false);
  writeFileSync(join(dir, "f.txt"), "2");
  assert.deepEqual(gitState(dir), { commit: clean.commit, dirty: true });
});

test("gitState is null outside a repository", () => {
  assert.deepEqual(gitState(mkdtempSync(join(tmpdir(), "prov-none-"))), { commit: null, dirty: null });
});

test("provenance has every field CLAUDE.md section 5 requires", () => {
  const block = provenance({ versionDir: fixture(), trackName: "summer-5", gameVersion: "0.6.3", seed: 8, config: { candidates: 128 }, argv: ["--seed", "8"], repoDir: repo() });
  assert.match(block.commit, /^[0-9a-f]{40}$/);
  assert.equal(block.seed, 8);
  assert.deepEqual(block.config, { candidates: 128 });
  assert.deepEqual(block.argv, ["--seed", "8"]);
  assert.equal(block.game_version, "0.6.3");
  assert.equal(block.game_files["a.js"], hex("js"));
  assert.equal(block.track.sha256, hex("track"));
});
