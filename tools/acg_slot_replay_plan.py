"""Reconstruct the two fixed schedules and absolute simulator-step ceilings."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "results/research/acg-followup/slot-replay"
HISTORY = ROOT / "results/research/acg-exchange"
PLAN = ROOT / "docs/research/acg-followup/slot-replay/protocol.md"
PANEL = PUBLIC.parent / "short-panel/results.json"
TRACKS = ("desert-1", "summer-5", "summer-7", "winter-3", "winter-5")
FIELDS = ("track", "seed", "worker", "receiver", "h", "mode")
HISTORICAL = {
    "release.json": "55e96c7432a82038f25a91cdc8bd1e2b5c036d66b8ce6802cb6979e758f3946e",
    "stops.json": "f85a9ac4e4931d467efbd415ae0910558f15ffa3853386aed6af2491c8ad3a51",
}
MAXIMUM = {"positive": 17_187_430, "early": 276_653, "miss": 240_176_779, "short": 288_076_920}


def require(test, message):
    if not test:
        raise ValueError(message)


def read(file):
    return json.loads(file.read_bytes())


def digest(file):
    with file.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def key(r):
    return tuple(r[k] for k in FIELDS)


def bound(row, kind):
    t, h = row["base_ms"], row["b"] + 8000
    if kind == "early":
        return t + h
    if kind == "short":
        limit = t + 300
        return t + h + 130 * (limit - h) + 130 * limit
    require(kind in ("positive", "miss"), "unknown replay class")
    return t + 129 * (h + 4000) + (h + 1000 if kind == "positive" else 0)


def schedules():
    for file, expected in HISTORICAL.items():
        require(digest(HISTORY / file) == expected, "changed original ledger")
    cases = [r for r in read(HISTORY / "release.json")["rows"] if r["h"] == 8000 and not r["control"]]
    rows = {key(r): r for r in cases}
    require(len(cases) == len(rows) == 488, "eight-second cohort differs")
    first = [min(k[:3] for k in rows if k[0] == track) for track in TRACKS]
    require([p[1:] for p in first] == [(7, 0), (7, 1), (7, 0), (7, 0), (7, 2)], "wrong first pairs")
    positive = sorted(k for k in rows if k[:3] in first and k[-1] == "own")
    require(len(positive) == 10 and all(rows[k]["path"][0]["index"] >= 0 for k in positive), "control set")
    early = sorted(k for k, r in rows.items() if k[-1] == "exchange" and not r["path"])
    missed = sorted(k for k, r in rows.items() if k[-1] == "exchange" and r["path"] and r["path"][0]["index"] < 0)
    require(len(early) == 6 and len(missed) == 140, "missed-release cohort")
    require(all(rows[k]["terminal"] == "deadline" for k in early), "early stop expected")
    require(all(rows[k]["terminal"] == "no_candidate" and len(rows[k]["path"]) == 1 for k in missed), "empty pool")
    stops = read(HISTORY / "stops.json")["rows"]
    prior = {key(r): r for r in stops}
    require(set(prior) == set(early + missed) and len(stops) == 146, "stop archive coverage")
    phase1 = [k + (label,) for label, group in (("positive", positive), ("early", early), ("miss", missed))
              for k in group]
    phase2 = [p + (r, 8000, mode, guard) for p in first for r in ("standard", "once")
              for mode in ("own", "exchange") for guard in ("legacy", "disabled")]
    require(len(phase2) == len(set(phase2)) == 40, "incorrect replication panel")
    work = Counter()
    for job in phase1:
        work[job[-1]] += bound(rows[job[:6]], job[-1])
    work["short"] = sum(bound(rows[job[:6]], "short") for job in phase2)
    require(work == MAXIMUM and sum(work.values()) == 545_717_782, "step bounds changed")
    return phase1, phase2, rows, prior
