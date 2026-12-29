"""Choose one editing attempt per retained prefix using pre-search measurements only."""

from __future__ import annotations

import argparse
from itertools import product
from math import isfinite
from pathlib import Path

from acg_report_io import DOC, OUT, ROOT, json_text, read, require, sha

FOLDER = OUT / "layouts"
PLAN = DOC / "layouts/incumbent-plan.md"
INTENT = FOLDER / "incumbent-intent.json"
POLICY = FOLDER / "incumbent-policy.json"
ARMS = ("standard", "once")
DURATIONS = (3000, 8000)
MODES = ("own", "exchange")


def choose(incumbent, own, exchange):
    """An absent estimate cannot win. Exact ties go to Now, then Own."""
    require(0 < incumbent <= 50100, "no feasible saved lap")
    for estimate in (own, exchange):
        require(estimate is None or isfinite(estimate), "non-finite probe score")
    solo = "own" if own is not None and own < incumbent else "now"
    best = own if solo == "own" else incumbent
    both = "exchange" if exchange is not None and exchange < best else solo
    return {"solo": solo, "both": both}


def estimate(row):
    hand = row["handoff"]
    require(hand["frame"] <= row["b"] + row["h"], "invalid probe cost")
    if hand["early"] or hand["finished_during_playback"]:
        require(row["choice"] is None, "choice after stopped probe")
        return None if hand["early"] else hand["frame"]
    require(hand["frame"] == row["b"] + row["h"], "incomplete probe")
    return row["base_ms"] + row["choice"]["scores"]["source"]["value"]


def ledger(phase):
    path = FOLDER / phase / "results.json"
    doc = read(path)
    require(doc["completed"] and doc["study"] == "layouts/" + phase, "wrong phase")
    rows = {tuple(x["job"]): x for x in doc["jobs"]}
    require(len(rows) == len(doc["jobs"]) and all(r["status"] == "completed" for r in rows.values()), "incomplete")
    return rows


def calculate():
    require(sha(INTENT) == "6b24ccce3f2654c949048b741b64611d0896fd55b70653238cfd4cd973e79379", "changed intent")
    intent = read(INTENT)
    require(intent["plan_sha256"] == sha(PLAN), "changed plan")
    require(not any(intent[k + "_started"] for k in ("recovery", "qualification", "prediction")), "late decision")
    generation = ledger("generation")
    qualification = ledger("qualification")
    preds = ledger("prediction")
    require(len(generation) == 144 and len(qualification) == 72, "wrong generation count")
    rows = []
    for (track, rep), entry in qualification.items():
        q = entry["qualification"]
        if not q["eligible"]:
            continue
        for receiver, h in product(ARMS, DURATIONS):
            a = generation[track, rep, receiver]["row"]
            base = q["base_ms"]
            saved = a["finish_ms"]
            prefix = q["geometry"]["cut"][receiver]
            matches = prefix["prefix_sha256"] == q["geometry"]["source_prefix_sha256"]
            require(matches == prefix["matches_source"] and a["verified"], "invalid incumbent")
            require(saved > q["b"] + 8000 and saved <= base + 300, "invalid incumbent time")
            inc = min(saved, base) if matches else saved
            choices, cost = [], []
            for mode in MODES:
                key = (track, rep, receiver, mode, h)
                p = preds[key]["row"]
                require(tuple(p[x] for x in ("track", "replicate", "receiver", "mode", "h")) == key, "mismatched case")
                require(p["b"] == q["b"] and p["base_ms"] == base, "different reference")
                require(p["prefix_sha256"] == prefix["prefix_sha256"], "wrong receiver")
                choices.append(estimate(p))
                cost.append(p["handoff"]["frame"])
            rows.append(
                dict(
                    key=[track, rep, receiver, h],
                    remaining_ms=inc - q["b"],
                    incumbent_ms=inc,
                    receiver_ms=saved,
                    source_matches=matches,
                    own_estimate=choices[0],
                    exchange_estimate=choices[1],
                    own_probe_steps=cost[0],
                    exchange_probe_steps=cost[1],
                    **choose(inc, *choices),
                )
            )
    require(2 * len(rows) == len(preds), "wrong number of choices")
    inputs = [PLAN, INTENT, Path(__file__).resolve(), ROOT / "tools/acg_report_io.py"]
    inputs += [FOLDER / p / "results.json" for p in ("generation", "qualification", "prediction")]
    return dict(inputs={f.relative_to(ROOT).as_posix(): sha(f) for f in inputs}, rows=rows)


def confirm():
    expected = calculate()
    require(POLICY.read_text(encoding="utf-8") == json_text(expected), "wrong saved choices")
    return expected


def freeze():
    for phase in ("immediate", "recovery"):
        require(not (FOLDER / phase / "results.json").exists(), "outcomes already known")
        require(not (ROOT / "runs/research/acg-followup/layouts" / phase / "manifest.json").exists(), "pre-seal only")
    body = json_text(calculate())
    with POLICY.open("x", encoding="utf-8") as f:
        f.write(body)
    return confirm()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", action="store_true")
    args = parser.parse_args()
    data = freeze() if args.freeze else confirm()
    print(len(data["rows"]), "pre-search choices", sha(POLICY))
