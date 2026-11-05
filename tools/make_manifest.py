"""Provenance manifest for paper runs (CLAUDE.md section 5): game hashes, result hashes, arm, seed, config, commit.

Result files predate commit logging, so the commit is the one the queue ran at, as recorded in docs/research/log.md.
Fails if a search source changed since that commit for a running study.

Usage: .venv/bin/python tools/make_manifest.py --out runs/research/summer-5/paper/manifest.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

GAME = Path(".cache/polytrack/0.6.3")
STUDIES = {"runs/research/summer-5/phase3/study": "dc88add", "runs/research/summer-5/phase4/p4b": "97cf395"}
SOURCES = (
    "search_m1.mjs", "repair.mjs", "edits.mjs", "proposer.mjs", "controller.mjs", "polysim.mjs", "transcript.mjs",
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_entry(path: Path, commit: str) -> dict:
    report = json.loads(path.read_text())
    commit = "pre-queue, see log 2026-11-04" if "seed1." in path.name else commit
    return {"file": path.name, "sha256": sha256(path), "commit": commit, "arm": report.get("arm"),
            "seed": report.get("seed"),
            "threads": report.get("threads"), "budget_ticks": report.get("budget_ticks"), "ticks": report.get("ticks"),
            "final_frames": report.get("final_frames"), "verified": report.get("final_verification", {}).get("ok"),
            "params": report.get("params")}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    command = ["git", "diff", "--name-only", "97cf395", "HEAD", "--", *[f"tools/polysim/{name}" for name in SOURCES]]
    changed = subprocess.run(command, capture_output=True, text=True, check=True).stdout.split()
    if changed:
        raise SystemExit(f"search sources changed since the P4b queue started: {changed}")
    manifest = {"game_version": "0.6.3",
                "game_files": {p.name: sha256(p) for p in sorted(GAME.iterdir()) if p.is_file()},
                "tracks": {p.name: sha256(p) for p in sorted((GAME / "tracks").glob("*.json"))},
                "studies": {study: [run_entry(p, commit) for p in sorted(Path(study).glob("*.json"))
                                    if p.name not in ("p4b_score.json",)]
                            for study, commit in STUDIES.items()}}
    args.out.write_text(json.dumps(manifest, indent=1))
    print({study: len(rows) for study, rows in manifest["studies"].items()}, "game files", len(manifest["game_files"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
