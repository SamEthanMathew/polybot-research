"""Public, stdlib-only audit of both offline verifiers on the three extra rounds.

Reconstruct all successful input identities from the reduced stream ledger and
bind each occurrence to a batch. The recording digests distinguish different
encodings of the same inputs. Recomputing those digests requires the private
inventory. No recordings, browser, game, or private runner are imported here.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from itertools import product

if __package__:
    from . import acg_fast_verifiers_audit as base
else:
    import acg_fast_verifiers_audit as base

ROOT, OUT = base.ROOT, base.OUT
PLAN = ROOT / "docs/research/acg-followup/fast/streams-plan.md"
PLAN_SHA = "b020c4baf4c92e09252695a8aaab354989f511273f51c2099f6fcc9d8b0150e0"
PLAY_SHA = "32d911671a49a8376ae71cd186b454044aca5b6d082f2eb1944f5e5e0554ca22"
LABEL_SHA = "29ff301ae25757cd1b316cadf8170b198c654e49984a55b3dc1fa8f6396e8f2e"
PHASE = "fast/verify-streams"
TARGET = OUT / "verify-streams/results.json"
ROUNDS = (1, 2, 3)
PAIRS = 69
CELLS = PAIRS * len(base.ARMS) * len(base.ORDERS)
ROWS = CELLS * len(ROUNDS)
EARLY = 34
STREAM_FIELDS = {
    "job",
    "status",
    "wall_ms",
    "row",
    "verification",
    "acquisition_verifier_calls",
    "acquisition_verification_replay_ticks",
}
VARIABLE = {
    "stream",
    "draws",
    "path",
    "terminal",
    "ticks",
    "end_frame",
    "cpu_us",
    "wall_ms",
    "finish_ms",
    "verified",
    "input_sha256",
}
require = base.require


def sources():
    """Read only the closed public ledgers used to reconstruct the source labels."""
    require(base.sha(PLAN) == PLAN_SHA, "changed stream plan")
    raw = (OUT / "play/results.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == PLAY_SHA, "changed original play ledger")
    play = json.loads(raw, object_pairs_hook=base.public_object)
    raw = (OUT / "streams/results.json").read_bytes()
    streams = json.loads(raw, object_pairs_hook=base.public_object)
    return play, streams, hashlib.sha256(raw).hexdigest()


def _header(data, study):
    require(data.keys() == {"study", "completed", "parameters", "manifest_sha256", "jobs"}, "ledger fields")
    require(data["study"] == study and data["completed"] is True, "wrong or incomplete verification phase")
    require(base.is_digest(data["manifest_sha256"]), "missing manifest digest")
    require(data["parameters"]["plan_sha256"] == PLAN_SHA, "incorrect stream plan")
    require(all(e["status"] == "completed" for e in data["jobs"]), "unfinished job")


def _fixed(row):
    # Include the full handoff, state digest, choice and all input/guide identities.
    return base.fingerprint({k: v for k, v in row.items() if k not in VARIABLE})


def successful(play, streams):
    """Return every streams/<row number> success, including repeat occurrences."""
    base.header(play, "play")
    _header(streams, "fast/streams")
    params = streams["parameters"]
    require(params["parent_sha256"] == PLAY_SHA, "incorrect parent play hash")
    for field in ("generation_sha256", "decisions_sha256"):
        require(params[field] == play["parameters"][field], "changed original inputs")
    starts = params["streams"]
    raw = (json.dumps(starts, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    require(hashlib.sha256(raw).hexdigest() == LABEL_SHA, "wrong stream assignments")
    labels = {(s["track"], s["replicate"], s["round"]): s["stream"] for s in starts}
    originals = {tuple(e["job"]): e["row"] for e in play["jobs"]}
    require(len(play["jobs"]) == len(originals) == CELLS, "incomplete original play grid")
    bases = {key[:2]: row["base_ms"] for key, row in originals.items()}
    pairs = sorted(bases, key=lambda p: (-bases[p], p))
    require(len(pairs) == PAIRS and set(pairs) <= set(base.PAIRS), "incorrect pair coverage")
    require(set(originals) == {(*p, a, o) for p, a, o in product(pairs, base.ARMS, base.ORDERS)}, "play coverage")
    require(set(labels) == {(*p, k) for p, k in product(pairs, ROUNDS)}, "stream coverage")
    require(len(set(labels.values())) == len(starts) == PAIRS * len(ROUNDS), "repeated stream label")
    require(sum(r["handoff"]["early"] for r in originals.values()) == EARLY, "missing playback exits")
    require(len(streams["jobs"]) == ROWS, "incomplete repeated play grid")
    identities = {key: _fixed(row) for key, row in originals.items()}
    schedule = product(pairs, ROUNDS, base.ARMS, base.ORDERS)
    successes = {}
    for i, ((pair, k, arm, order), entry) in enumerate(zip(schedule, streams["jobs"], strict=True)):
        key = (*pair, arm, order)
        require(entry.keys() == STREAM_FIELDS, "incorrect source entry fields")
        require(
            entry["job"] == [*key, k] and all(type(entry["job"][j]) is int for j in (1, 4)),
            "changed repeated job order",
        )
        require(type(entry["wall_ms"]) is int and entry["wall_ms"] >= 0, "invalid parent duration")
        require(
            type(entry["acquisition_verifier_calls"]) is int
            and type(entry["acquisition_verification_replay_ticks"]) is int,
            "invalid verifier charges",
        )
        row = entry["row"]
        require(row.keys() == originals[key].keys() and _fixed(row) == identities[key], "changed fixed inputs")
        require(tuple(row[f] for f in ("track", "replicate", "receiver", "order")) == key, "incorrect row label")
        require(
            type(row["stream"]) is int and row["stream"] == labels[*pair, k] != originals[key]["stream"],
            "incorrect search stream",
        )
        require(row["base_ms"] == bases[pair] and row["guide"] == "source" and row["h"] == 8000, "wrong guide")
        require(row["handoff"]["early"] is (row["terminal"] == "deadline"), "incorrect early exit")
        base.check_saved(entry, bases[pair] + 300)
        if row["finish_ms"] is not None:
            crossings = entry["verification"]["reference_crossings"]
            require([t + 2000 for t in crossings] == row["checkpoint_limits"], "incorrect verification reference")
            successes[f"streams/{i}"] = (pair[0], row["finish_ms"], row["input_sha256"])
    return successes


def parameters(parent_sha256, labels, schedule):
    """Use the streams ledger directly as parent and the original runtime pins."""
    count = sum(map(len, schedule.values()))
    require(base.is_digest(parent_sha256), "missing streams digest")
    require(count <= len(labels) <= ROWS - len(ROUNDS) * EARLY, "unexpected successful recording count")
    # Each pair has 24 rows on one track, an exact multiple of the batch size.
    require(len(schedule) <= ROWS // base.BATCH, "unexpected verifier batch count")
    return dict(
        plan_sha256=PLAN_SHA,
        parent_sha256=parent_sha256,
        max_workers=base.MAX_WORKERS,
        batch=base.BATCH,
        offsets=list(base.OFFSETS),
        timeout_seconds=base.TIMEOUT,
        chrome=base.CHROME,
        playwright=base.PLAYWRIGHT,
        gjs=base.GJS,
        labels=len(labels),
        distinct=len(set(labels.values())),
        encodings=count,
        inventory_sha256=base.fingerprint(list(schedule.items())),
    )


def verify_responses(data, labels, parent_sha256):
    """Rebuild batches from identities, retaining each unexpected Boolean reply."""
    _header(data, PHASE)
    encoded = {}
    for entry in data["jobs"]:
        for item in entry["encodings"]:
            require(
                item.keys() == {"frame", "input_sha256", "encoding_sha256", "labels"} and item["labels"],
                "invalid encoding identity",
            )
            for name in item["labels"]:
                require(name in labels and name not in encoded, "unknown or repeated source occurrence")
                encoded[name] = item["encoding_sha256"]
    schedule = base.batches(labels, encoded)
    params = parameters(parent_sha256, labels, schedule)
    require(base.fingerprint(data["parameters"]) == base.fingerprint(params), "changed inputs or runtime settings")
    require(len(data["jobs"]) == len(schedule), "incorrect batch count")
    totals = {name: [0] * len(base.OFFSETS) for name in base.RUNTIMES}
    elapsed, mismatches, nominal = Counter(), [], 0
    for (job, items), entry in zip(schedule.items(), data["jobs"], strict=True):
        require(type(entry["wall_ms"]) is int and entry["wall_ms"] >= 0, "invalid batch duration")
        checked = base.checked(items, {k: entry[k] for k in base.RUNTIMES})
        expected = dict(job=list(job), status="completed", wall_ms=entry["wall_ms"], **checked)
        require(base.fingerprint(entry) == base.fingerprint(expected), "wrong batch order, sources or identities")
        elapsed["coordinator"] += entry["wall_ms"]
        for backend in base.RUNTIMES:
            elapsed[backend] += checked[backend]["elapsed_ms"]
            for i, value in enumerate(checked[backend]["answers"]):
                j, slot = divmod(i, len(base.OFFSETS))
                offset = base.OFFSETS[slot]
                totals[backend][slot] += int(value)
                if value is not (offset == 0):
                    mismatches.append(dict(backend=backend, id=checked["ids"][j], offset=offset, accepted=value))
        nominal += sum(item["frame"] + offset for item in items for offset in base.OFFSETS)
    return dict(
        total=len(labels),
        distinct=params["distinct"],
        encodings=params["encodings"],
        by_phase={"streams": len(labels)},
        batches=len(schedule),
        offsets=list(base.OFFSETS),
        requests_per_runtime=len(base.OFFSETS) * params["encodings"],
        nominal_ticks_per_runtime=nominal,
        responses=totals,
        mismatches=mismatches,
        elapsed_ms=dict(elapsed),
    )


def verify():
    play, streams, parent_sha256 = sources()
    labels = successful(play, streams)
    return verify_responses(base.read(TARGET), labels, parent_sha256)


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True, indent=2))
