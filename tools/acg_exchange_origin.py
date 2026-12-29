"""Join the single frozen TAS revision, the imported inputs, and all historical runtime checks."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

if __package__:
    from . import acg_runtime_checks as r
else:
    import acg_runtime_checks as r

s = r.s
SOURCE = "439b8e2900706a1cf65c934ca7898828f819648d"
FILE = r.OUT / "provenance/tas.json"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def from_tree(repo, check_import):
    """Read committed blobs. No checkout, running foreign scripts or external lookups."""

    def git(*args):
        return subprocess.check_output(["git", "-C", repo, "--no-replace-objects", *args])

    result = {}
    meta = s.read(r.AUDIT)
    assert meta["tas_commit"] == SOURCE
    for name, track in sorted(meta["tracks"].items()):
        tag = name.replace("-", "")
        folder = f"runs/{tag}/"
        names = git("ls-tree", "-r", "--name-only", "-z", SOURCE, "--", folder).decode().split("\0")
        records = []
        for path in names:
            if path.endswith(".json"):
                blob = git("show", SOURCE + ":" + path)
                row = json.loads(blob)
                assert row["track"] == tag and int(row["frames"]) > 0
                records.append((row, sha(blob)))
        records.sort(key=lambda q: (int(q[0]["frames"]), q[0].get("date", "")))
        assert [int(q["frames"]) for q, _ in records] == [e["frames"] for e in track["tas"]]
        if check_import:
            path = s.ROOT / "runs" / "tas" / (name + ".json")
            imported = s.read(path)
            assert imported["source_commit"] == SOURCE and imported["track_name"] == name
            for (raw, _), local in zip(records, imported["entries"], strict=True):
                assert raw["recording"] == local["recording"] and int(raw["frames"]) == local["frames"]
            if name != "summer-4":
                manifest = "dev" if name in s.DEV else "transfer"
                originals = s.read(r.OUT / "provenance" / (manifest + "-manifest.json"))
                assert s.digest(path) == originals["conditions"]["sha256"][str(path.relative_to(s.ROOT))]
        result[name] = [
            dict(frames=int(q["frames"]), source_sha256=h, encoding=sha(q["recording"].encode())) for q, h in records
        ]
    return dict(source_commit=SOURCE, tracks=result)


def check(source, runtime):
    meta = s.read(r.AUDIT)
    assert source["source_commit"] == meta["tas_commit"] == SOURCE
    assert len(source["tracks"]) == 17 and source["tracks"].keys() == meta["tracks"].keys()
    observed = {q["id"]: q["encoding"] for q in runtime["results"] if q["id"].startswith("tas/")}
    expected = {}
    for track, items in source["tracks"].items():
        assert [q["frames"] for q in items] == [e["frames"] for e in meta["tracks"][track]["tas"]]
        for ordinal, item in enumerate(items):
            assert len(bytes.fromhex(item["source_sha256"])) == len(bytes.fromhex(item["encoding"])) == 32
            for delta in (-1, 0, 1):
                expected[r.join("tas", track, ordinal, delta)] = item["encoding"]
    assert len(expected) == 111 and expected == observed
    print("Verified 37 original encoding digests across 17 tracks and all 111 target requests.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, help="Optional local copy of the PolyTrack TAS Git repository")
    parser.add_argument("--capture", action="store_true", help="Record digests using the private imported copies too")
    args = parser.parse_args()
    path = r.OUT / "runtime.json"
    if args.capture:
        assert args.repo
        if not path.is_file():
            path = r.LOCAL / "initial.json"
        source = from_tree(args.repo, True)
        check(source, s.read(path))
        s.write(FILE, source)
    else:
        source = s.read(FILE)
        if args.repo:
            assert from_tree(args.repo, False) == source
        check(source, s.read(path))


if __name__ == "__main__":
    main()
