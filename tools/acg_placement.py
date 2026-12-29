"""Control and new schedules for the early-versus-late four-second test."""

import argparse
import os
from collections import defaultdict
from itertools import product
from pathlib import Path

import acg_fixed_runs as x
import acg_release_runs as release

BASE = "placement"
SCRIPT = x.ROOT / "tools/acg_placement.mjs"
VERIFY = x.ROOT / "tools/acg_pruning_verify.mjs"
PLAN = x.DOC / BASE / "protocol.md"
ORIGINAL = release.OUT / "release.json"
CAP = 24000000
SAME = (
    "b",
    "base_ms",
    "control",
    "stream",
    "finish_ms",
    "input_sha256",
    "terminal",
    "ticks",
    "draws",
    "path",
    "lock_sha256",
    "prefix_sha256",
    "prefix_ticks",
    "release",
    "verified",
    "end_frame",
)
CUTS = ("OO", "BB")
SWITCHES = ("BO", "OB")


def prepare():
    if not __debug__:
        raise RuntimeError("Integrity checks require Python in normal mode")
    pairs, arms = release.source()
    tracks = release.study.DEV
    first = [min(key for key in pairs if key[0] == t) for t in tracks]
    controls = [(*key, receiver, order) for key in first for receiver, order in product(release.RECEIVERS, CUTS)]
    follow = [
        (*key, receiver, order)
        for key in sorted(pairs, key=lambda j: (-arms[*j, "standard"]["base_ms"], j))
        for receiver, order in product(release.RECEIVERS, SWITCHES)
    ]
    assert len(controls) == 20 and len(follow) == 488
    old = {}
    for row in x.read(ORIGINAL)["rows"]:
        if row["control"] or row["h"] != 8000:
            continue
        key = tuple(row[k] for k in ("track", "seed", "worker", "receiver"))
        release.verify(row, (*key, 8000, row["mode"]), pairs, arms)
        ident = (*key, "OO" if row["mode"] == "own" else "BB")
        assert ident not in old
        old[ident] = row
    assert len(old) == 488 and x.sha(ORIGINAL) == "55e96c7432a82038f25a91cdc8bd1e2b5c036d66b8ce6802cb6979e758f3946e"
    files = [
        *x.baseline_files(tracks),
        PLAN,
        SCRIPT,
        VERIFY,
        Path(__file__),
        x.ROOT / "tests/test_acg_placement.mjs",
        Path(release.__file__),
        Path(release.study.__file__),
        *release.EXTRA,
        ORIGINAL,
        *[release.study.path_for("dev", *key) for key in pairs],
    ]
    result = {}
    for tag, jobs in [("controls", controls), ("switches", follow)]:
        folder = f"{BASE}/{tag}"
        manifest = x.make_manifest(
            folder, jobs, files, max_workers=8, step_cap=CAP, plan_sha256=x.sha(PLAN), original_sha256=x.sha(ORIGINAL)
        )
        result[tag] = x.FixedStudy(folder, manifest)
    return result, arms, old


def acquire(job, arms):
    payload = release.payload((*job[:4], 8000, "own"), arms)
    payload["order"] = job[-1]
    row = x.node(SCRIPT, payload, timeout=3600)
    verification = None
    if row["finish_ms"] is not None:
        verification = x.node(VERIFY, row, timeout=300)
    return dict(row=row, verification=verification)


def compare_history(row, history):
    for k in SAME:
        if k == "control":
            assert not history[k]
        else:
            assert row[k] == history[k], f"historical control differs: {k}"


def validate(job, data, old):
    row, check = data["row"], data["verification"]
    assert tuple(row[k] for k in ("track", "seed", "worker", "receiver", "order")) == job
    key, order = job[:4], job[-1]
    prior = old[*key, "OO"]
    assert row["h"] == 8000 and row["cap"] == CAP
    assert all(row[k] == prior[k] for k in ("base_ms", "b", "stream", "draws", "prefix_sha256"))
    for cond in CUTS:
        history = old[*key, cond]
        if row["lock_sha256"] == history["lock_sha256"] or order == cond:
            compare_history(row, history)
        for a, b in zip(row["path"], history["path"], strict=False):
            assert (a["a"], a["draws"]) == (b["a"], b["draws"])
    limit = row["base_ms"] + 300
    stop = row["b"] + 8000
    elapsed = row["prefix_ticks"] - row["b"]
    assert 0 <= elapsed <= 8000
    assert row["actual_borrowed_ticks"] == (min(elapsed, 4000) if order[0] == "B" else 0) + (
        max(0, elapsed - 4000) if order[1] == "B" else 0
    )
    assert 0 <= row["actual_changed_ticks"] <= row["actual_borrowed_ticks"]
    changes = row["between_tape_changes"]
    assert len(changes) == 2 and all(0 <= n <= 4000 for n in changes)
    if elapsed == 8000:
        assert row["actual_changed_ticks"] == sum(c for c, letter in zip(changes, order, strict=True) if letter == "B")
    assert (
        (row["release"] is None)
        == (not row["path"])
        == (row["terminal"] == "deadline" or row["finished_during_playback"])
    )
    if row["path"]:
        assert row["prefix_ticks"] == stop
    else:
        assert row["end_frame"] == row["prefix_ticks"]
    draws, ticks = row["draws"], row["base_ms"] + row["prefix_ticks"]
    for i, d in enumerate(row["path"]):
        assert d["a"] == stop + 1000 * i < limit and draws < d["draws"]
        assert -1 <= d["index"] <= 128 and (d["index"] >= 0 or i + 1 == len(row["path"]))
        remaining = limit - d["a"]
        assert 0 < d["steps"] <= 129 * min(remaining, 4000) + min(remaining, 1000)
        ticks += d["steps"]
        draws = d["draws"]
    assert ticks == row["ticks"] <= CAP
    assert row["terminal"] in {"deadline", "no_candidate", "limit", "finish"}
    if row["terminal"] == "limit":
        assert row["end_frame"] == limit and row["path"][-1]["index"] >= 0
    if row["terminal"] == "no_candidate":
        assert row["path"][-1]["index"] == -1 and row["path"][-1]["a"] == row["end_frame"]
    assert (row["terminal"] == "finish") == (row["finish_ms"] is not None) == (check is not None)
    assert (row["verified"] is True) == ("recording" in row) == (check is not None) == (row["input_sha256"] is not None)
    if check:
        assert row["finish_ms"] == row["end_frame"] <= limit and check["fresh_process_verified"]
        assert not check["strict_violations"], "strict checkpoint crossing requires inspection"
    return dict(
        row={k: v for k, v in row.items() if k != "recording"},
        verification=check,
        acquisition_verifier_calls=int(check is not None),
        acquisition_verification_replay_ticks=row["finish_ms"] or 0,
    )


def audit(entries):
    blocks, differences, draws = {}, {}, {}
    groups = defaultdict(set)
    for e in entries:
        key, r = tuple(e["job"][:3]), e["row"]
        groups[key].add((r["receiver"], r["order"]))
        assert differences.setdefault(key, r["between_tape_changes"]) == r["between_tape_changes"]
        for i, c in enumerate(r["order"]):
            source = r["receiver"] if c == "O" else ("standard" if r["receiver"] == "once" else "once")
            value = (r["block_sha256"][i], r["block_matches_source"][i])
            assert blocks.setdefault((*key, source, i), value) == value
        for d in r["path"]:
            assert draws.setdefault((*key, d["a"]), d["draws"]) == d["draws"]
    for key, cells in groups.items():
        assert len(cells) == 4
        for i in range(2):
            assert (blocks[*key, "standard", i] == blocks[*key, "once", i]) == (differences[key][i] == 0)


def check_private(study, old):
    seal = study.check(full=True)
    output, dispatch = x.read(study.target), x.read(study.ledger)
    assert dispatch["completed"] and output["completed"]
    assert dispatch["manifest_sha256"] == output["manifest_sha256"] == seal
    assert x.sha(study.target) == dispatch["result_sha256"]
    assert output["parameters"] == study.manifest["parameters"]
    for i, (job, e, s) in enumerate(zip(study.jobs, output["jobs"], dispatch["jobs"], strict=True)):
        private = x.read(study.row_path(i))
        assert s["private_sha256"] == x.sha(study.row_path(i))
        assert s["job"] == list(job) == private["job"] and private["manifest_sha256"] == seal
        assert e == dict(job=list(job), status="completed", wall_ms=s["wall_ms"], **validate(job, private["data"], old))
    audit(output["jobs"])
    print("Verified", len(study.jobs), "private and reduced records.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["seal", "controls", "switches", "audit"])
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    os.chdir(x.ROOT)
    studies, arms, old = prepare()
    if args.action == "seal":
        for study in studies.values():
            study.seal()
        return
    for study in studies.values():
        study.check(full=True)
    if args.action in ("switches", "audit"):
        check_private(studies["controls"], old)
    if args.action == "audit":
        check_private(studies["switches"], old)
        return
    studies[args.action].run(
        lambda job: acquire(job, arms), lambda job, data: validate(job, data, old), audit, args.workers
    )


if __name__ == "__main__":
    main()
