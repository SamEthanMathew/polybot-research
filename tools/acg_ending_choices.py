"""Record one donor per pair using only the saved laps and two pre-search measurements."""

import argparse
import csv
import math
from itertools import product
from pathlib import Path

from acg_report_io import DOC, HISTORY, OUT, json_text, read, require, sha

PLAN = DOC / "layouts/ending-plan.md"
PLAN_SHA = "f090902b45597f49ae603fdf5b88c53920d0e23e8c5a7a36cebd147e06000538"
SELECTION = OUT / "layouts/ending-choices.json"
SOURCES = (
    HISTORY / "late_cases.csv",
    OUT / "placement/switches/results.json",
    OUT / "layouts/generation/results.json",
    OUT / "layouts/blocks/results.json",
)
ARMS = ("standard", "once")


def select(saved_a, saved_b, score_a, score_b):
    """A is Standard. If A borrows more successfully on the probe, B must supply the ending."""
    require(all(type(t) is int and 0 < t <= 50100 for t in (saved_a, saved_b)), "bad saved time")
    require(all(type(v) in (float, int) and math.isfinite(v) for v in (score_a, score_b)), "bad probe")
    fast = "A" if saved_a <= saved_b else "B"
    return dict(fast=fast, probe=fast if score_a == score_b else "B" if score_a < score_b else "A")


def saved(old):
    if old:
        with SOURCES[0].open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                if row["stage"] == "opening":
                    yield (row["track"], int(row["seed"]), int(row["worker"]), row["receiver"]), int(row["own_ms"])
    else:
        doc = read(SOURCES[2])
        require(doc["completed"] and doc["study"] == "layouts/generation", "incomplete generation")
        for entry in doc["jobs"]:
            if entry["row"]["verified"]:
                yield tuple(entry["job"]), entry["row"]["finish_ms"]


def estimate(info, old):
    if old:
        lag, distance, deficit, angle = (info[k] for k in ("lag", "distance", "speed_deficit", "heading"))
    else:
        lag, distance, deficit, angle = (info[k] for k in ("lag", "distance_m", "signed_deficit_mps", "heading_deg"))
    require(distance >= 0 and 0 <= angle <= 180 and abs(lag) <= 4000, "bad measurement")
    score = lag + 100 * distance + 20 * max(0, deficit) + 5 * angle
    require(score == info["value"] and math.isfinite(score), "wrong starting score")
    return score


def probes(old):
    origin = SOURCES[1 if old else 3]
    doc = read(origin)
    require(doc["completed"] and doc["study"] == ("placement/switches" if old else "layouts/blocks"), "wrong source")
    for e in doc["jobs"]:
        job, row = tuple(e["job"]), e["row"]
        if job[-1] == "OB":
            require(e["status"] == "completed" and (row["receiver"], row["order"]) == job[-2:], "wrong receiver")
            require(row["actual_borrowed_ticks"] == 4000, "incomplete borrow")
            if old:
                frame, value = row["prefix_ticks"], row["release"]
            else:
                frame, value = row["handoff"]["frame"], row["choice"]["scores"]["source"]
            require(row["b"] + 8000 == frame and value is not None, "incomplete handoff")
            yield job[:-1], (row["b"], row["base_ms"], estimate(value, old))


def assemble(old):
    original, scores = list(saved(old)), list(probes(old))
    times, inputs = dict(original), dict(scores)
    require(len(times) == len(original) and len(inputs) == len(scores), "duplicate records")
    keys = sorted({k[:-1] for k in inputs})
    require(len(keys) == (122 if old else 54), "pair coverage")
    require(set(inputs) == {(*k, a) for k, a in product(keys, ARMS)} <= set(times), "missing arm")
    output = []
    for k in keys:
        a, b = inputs[*k, "standard"], inputs[*k, "once"]
        require(a[:2] == b[:2], "different timing")
        t1, t2 = times[*k, "standard"], times[*k, "once"]
        require(min(t1, t2) > a[0] + 8000 and max(t1, t2) <= a[1] + 300, "incompatible saved lap")
        output.append(
            dict(
                pair=list(k),
                cut=a[0],
                starting=a[1],
                saved_A=t1,
                saved_B=t2,
                borrow_A=a[2],
                borrow_B=b[2],
                **select(t1, t2, a[2], b[2]),
            )
        )
    return output


def verify(freeze=False):
    require(sha(PLAN) == PLAN_SHA, "changed plan")
    data = dict(
        plan_sha256=PLAN_SHA,
        program_sha256=sha(Path(__file__)),
        input_sha256=[sha(p) for p in SOURCES],
        original=assemble(True),
        additional=assemble(False),
    )
    raw = json_text(data).encode()
    if freeze:
        with SELECTION.open("xb") as f:
            f.write(raw)
    require(SELECTION.read_bytes() == raw, "changed donor selection")
    return data


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--freeze", action="store_true", help="Save the decisions once, refusing to overwrite.")
    info = verify(cli.parse_args().freeze)
    print(len(info["original"]), len(info["additional"]), "pair decisions confirmed", sha(SELECTION))
