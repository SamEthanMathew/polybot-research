"""Seal and run a two-process reference-only gate3 engineering smoke."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NODE = Path.home() / ".local/node/bin/node"
META = ROOT / "results/research/acg-audit/replay.json"
PLAN = ROOT / "docs/research/acg-followup/gate3/PROTOCOL.md"
SCRIPT = ROOT / "tools/acg_gate3_smoke.mjs"
PRIVATE = ROOT / "runs/research/acg-followup/gate3"
OUT = ROOT / "results/research/acg-followup/gate3/smoke.json"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fingerprint():
    meta = json.loads(META.read_text())
    cache = ROOT / ".cache/polytrack" / meta["game"]
    files = [Path(__file__).resolve(), SCRIPT, PLAN, META, NODE, ROOT / "runs/tas/desert-1.json"]
    files += sorted((ROOT / "tools").glob("acg_gate3_*.mjs"))
    files += sorted((ROOT / "tools/polysim").glob("*.mjs"))
    files += sorted(path for path in cache.iterdir() if path.is_file())
    files += [cache / "tracks/desert-1.json"]
    return {
        "kind": "reference-only engineering smoke, not a research outcome",
        "node": subprocess.check_output([str(NODE), "--version"], text=True).strip(),
        "python": sys.version.split()[0],
        "git_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "files": {str(path): digest(path) for path in files},
    }


def main():
    PRIVATE.mkdir(parents=True, mode=0o700, exist_ok=True)
    PRIVATE.chmod(0o700)
    manifest = fingerprint()
    if manifest["node"] != "v24.11.1":
        raise ValueError("unexpected Node version")
    directory = Path(tempfile.mkdtemp(prefix="gate3-smoke-", dir=PRIVATE))
    directory.chmod(0o700)
    manifest_path = directory / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    manifest_path.chmod(0o600)
    seal = digest(manifest_path)
    rows = []
    try:
        for _ in range(2):
            if fingerprint() != manifest or digest(manifest_path) != seal:
                raise ValueError("sealed inputs changed")
            proc = subprocess.run(
                ["nice", "-n", "8", str(NODE), str(SCRIPT)],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=True,
                timeout=600,
            )
            rows.append(json.loads(proc.stdout))
        if rows[0] != rows[1]:
            raise ValueError("fresh-process outputs disagree")
        if fingerprint() != manifest or digest(manifest_path) != seal:
            raise ValueError("sealed inputs changed after smoke")
    except Exception as exc:
        (directory / "technical-failure.json").write_text(json.dumps({"error_type": type(exc).__name__}) + "\n")
        raise
    result = {"manifest_sha256": seal, "fresh_processes": 2, "result": rows[0]}
    (directory / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    temp = OUT.with_suffix(".json.part")
    temp.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    os.replace(temp, OUT)
    print("Two fresh reference-only processes passed the gate3 guard smoke.")


if __name__ == "__main__":
    main()
