"""Count verified finishes across interventions without counting duplicate tapes as distinct solutions."""

from __future__ import annotations

import argparse
import csv
import itertools
import re
from collections import Counter

import acg_stock_replays as replay
import acg_tail_validation as tail
from acg_report_io import DOC, HISTORY, OUT, TEX, emit, json_text, md_table, read, require, sha, tex_table

LABELS = {
    "short": "Short scoring",
    "fallback": "Fallback",
    "placement": "Order",
    "layouts": "Other layouts",
    "restarts": "Retries",
    "extension": "Extensions",
}


def historical():
    data = Counter()
    for file in ("runtime_cases", "runtime_additions"):
        with (HISTORY / (file + ".csv")).open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                if row["group"] == "tas":
                    continue
                t, tick, digest = row["check"].split("/")
                require(
                    row["track"] == t and row["target"] == tick and re.fullmatch("[a-f0-9]{64}", digest),
                    "archived identity",
                )
                require(row["accepted"] == "1" and row["offset"] == "0", "archived verdict")
                data[t, int(tick), digest] += 1
    require((data.total(), len(data)) == (3733, 2587), "earlier checks")
    return data


def extension():
    # Both extension policies start from the same fixed historical limit. Count late finishes only.
    report = tail.verify()
    rows = Counter()
    for entry in read(tail.checks.PHASE_B)["jobs"]:
        for arm in tail.checks.ARMS:
            r = entry[arm]["endpoint"]
            if r["finished"]:
                rows[entry["job"][0], r["frame"], r["input_sha256"]] += 1
    jobs = [e for e in read(tail.OUTPUT)["jobs"] if e["job"][0] == "stock"]
    require(report["accepted"] == len(rows) and report["rejected_off_by_one"] == 2 * len(rows), "extension counts")
    return jobs, rows, sha(tail.OUTPUT)


def check_group(jobs, counts, digest):
    checked = Counter()
    for e in jobs:
        track = e["track"] if e["job"][0] == "stock" else e["job"][0]
        require(e["requests"] == 3 * len(e["verdicts"]), "requests per tape")
        for v in e["verdicts"]:
            require(
                all(type(k) is bool for k in v["answers"]) and v["answers"] == [True, False, False], "stock verdicts"
            )
            key = (track, v["frame"], v["input_sha256"])
            checked[key] += 1
    require(checked.keys() == counts.keys() and checked <= counts, "stock identity coverage")
    return dict(
        successes=counts.total(),
        groups=len(counts),
        encodings=checked.total(),
        multiple_encodings=sum(n > 1 for n in checked.values()),
        accepted=checked.total(),
        rejected_off_by_one=checked.total() * 2,
        requests=sum(e["requests"] for e in jobs),
        worker_ms=sum(e["worker_ms"] for e in jobs),
        sha256=digest,
    )


def collect():
    for group in replay.SOURCES:
        r = replay.verify_group(group)
        ledger = OUT / "stock-replay" / group / "results.json"
        _, counts, _, _, _ = replay.inventory(group)
        observed = check_group(read(ledger)["jobs"], counts, sha(ledger))
        require(all(observed[k] == v for k, v in r.items()), "batch accounting")
        yield group, counts, observed
    jobs, counts, digest = extension()
    yield "extension", counts, check_group(jobs, counts, digest)


def summarize(archived, batches):
    results = {}
    pools = {}
    for name, counts, observed in batches:
        require(name not in results, "duplicate batch")
        pools[name] = set(counts)
        results[name] = {**observed, "previously_checked": len(pools[name].intersection(archived))}
    total = {
        k: sum(value[k] for value in results.values())
        for k in ("successes", "encodings", "accepted", "rejected_off_by_one", "requests", "worker_ms")
    }
    union = set().union(*pools.values())
    total.update(
        sum_groups=sum(map(len, pools.values())),
        groups=len(union),
        previously_checked=len(union.intersection(archived)),
        additional=len(union.difference(archived)),
        historical_and_new=len(union.union(archived)),
    )
    pairwise = {a + " and " + b: len(pools[a] & pools[b]) for a, b in itertools.combinations(pools, 2)}
    require(
        total["accepted"] * 3 == total["requests"] and total["rejected_off_by_one"] == total["accepted"] * 2,
        "total verdicts",
    )
    return dict(groups=results, combined=total, pairwise=pairwise)


def files(summary):
    t = summary["combined"]
    fields = ["Batch", "Finishes", "Distinct", "Earlier", "Targets", "Offsets"]

    def line(group, r):
        return [
            group,
            *(f"{r[k]:,}" for k in ("successes", "groups", "previously_checked", "accepted", "rejected_off_by_one")),
        ]

    rows = [line(LABELS[group], r) for group, r in summary["groups"].items()]
    rows.append(line("Combined", t))
    text = f"""# Playback of successful outputs in the original worker

All {t["accepted"]:,} requests at the recorded time were accepted. All {t["rejected_off_by_one"]:,}
requests one millisecond earlier or later were rejected. The verifier ran offline in GJS with the
original game logic.

{md_table(fields, rows)}

Finishes count successful outputs of the new executions, including reproducibility controls. Fallback
excludes carried results. The layout row includes pair generation, whole continuations and recovery.
Extensions include both policies following the original limit. They exclude the earlier reconstructions.
No extra outcomes are added to any experimental comparison.

Distinct counts identify a track, tick and digest of the controls through the finish. Earlier counts the
intersection with the 2,587 identities checked at the recorded time in the historical studies, excluding
the 37 source recordings. The combined row takes the union for both of these columns. The sum of the
distinct counts across batches is {t["sum_groups"]:,}. The union adds {t["additional"]:,} identities,
giving {t["historical_and_new"]:,} across the historical and new output checks.

Targets and offsets count requests. Within each batch every distinct encoding of each identity was
checked, subject to the restricted input comparison. The same encoding can be tested again in a different
batch. Summed request counts do not imply different solutions. The public check recomputes identities,
coverage and Boolean responses from reduced records. It cannot repeat the comparison with the original
recordings.

Successful playback checks a claimed time. The same game code is used in both runtimes. The check gives
no evidence about whether any rejected proposal could succeed.
"""
    return {
        OUT / "stock-replay/summary.json": json_text(summary),
        DOC / "stock-replay/report.md": text,
        TEX / "stock-replay.tex": tex_table("lrrrrr", fields, rows, small=True),
    }


def verify(write=False):
    if not __debug__:
        raise RuntimeError("Run without -O.")
    summary = summarize(historical(), collect())
    require(summary["groups"].keys() == LABELS.keys(), "batch set")
    emit(files(summary), write)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    print(verify(parser.parse_args().write)["combined"])
