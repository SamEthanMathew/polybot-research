"""Coverage of the native Chrome worker validation, including timing controls."""

from __future__ import annotations

import argparse
from collections import Counter

import acg_browser_inventory as browser
import acg_stock_report as gjs
from acg_report_io import DOC, OUT, TEX, emit, json_text, md_table, read, require, tex_table

NAMES = {"tas": "Source laps", "prior": "Earlier outputs", "bridge": "Bridge controls", **gjs.LABELS}


def summary():
    groups = {g: browser.verify_group(g) for g in browser.GROUPS}
    old = set(gjs.historical())
    follow = read(OUT / "stock-replay/summary.json")
    common = Counter()
    prior = Counter()
    verdicts = {name: Counter() for name in NAMES}
    for g, meta in groups.items():
        labels, _, _, _ = browser.inventory(g)
        if g != "history":
            require(meta["encodings"] == follow["groups"][g]["encodings"], "wrong new batch coverage")
        ledger = read(OUT / "browser" / g / "results.json")
        for job in ledger["jobs"]:
            for i, k in enumerate(job["identifiers"]):
                name = g
                t, frame = labels[k]
                if g == "history":
                    if k.startswith("tas/"):
                        name = "tas"
                    elif k.startswith("bridge/"):
                        name = "bridge"
                    else:
                        name = "prior"
                        prior[t, frame, k.split("/")[2]] += 1
                else:
                    common[t, frame, k.split("/")[2]] += 1
                a, b, c = job["answers"][3 * i : 3 * i + 3]
                verdicts[name].update(n=1, accepted=int(a), minus=int(not b), plus=int(not c))
    require(
        (verdicts["tas"]["n"], verdicts["bridge"]["n"], verdicts["prior"]["n"]) == (37, 3, 2587),
        "wrong original control counts",
    )
    require(old == set(prior) and max(prior.values()) == 1, "incorrect coverage of original outputs")
    combined = follow["combined"]
    require(len(common) == combined["groups"] and common.total() == combined["encodings"], "follow-up identities")
    require(
        len(set(common) & old) == combined["previously_checked"]
        and len(set(common) | old) == combined["historical_and_new"],
        "overlap",
    )
    aggregate = sum(verdicts.values(), Counter())
    errors = sum(len(r["mismatches"]) for r in groups.values())
    require(sum(v["requests"] for v in groups.values()) == 3 * aggregate["n"], "response total")
    require(
        3 * aggregate["n"] - sum(aggregate[v] for v in ("accepted", "minus", "plus")) == errors, "response accounting"
    )
    return dict(
        groups=groups,
        verdicts=verdicts,
        overall=aggregate,
        output_identities=len(set(common) | old),
        workers=sum(v["workers"] for v in groups.values()),
        differences=errors,
    )


def outputs(data):
    def line(name, r):
        return [name, *(f"{r[k]:,}" for k in ("n", "accepted", "minus", "plus"))]

    tbl = [line(name, data["verdicts"][k]) for k, name in NAMES.items()]
    total = data["overall"]
    tbl.append(line("All", total))
    title = ["Batch", "Entries", "Accepted", "Earlier", "Later"]
    value = f"""# Offline verification in a native Chrome worker

[Plan](protocol.md)

The local harness obtained {3 * total["n"]:,} Boolean responses from {data["workers"]:,} fresh Chrome
workers. Each entry has three requests. Accepted counts positive responses at the reported
tick. Earlier and Later count negative responses one millisecond before and after.
There were {data["differences"]:,} discrepancies with this pattern.

{md_table(title, tbl)}

Earlier outputs group the 3,733 earlier records by track, tick and applied control digest.
The last six batches use the same within-batch encoding inventory as the separate GJS
checks. Across earlier outputs and the six batches the union comprises
{data["output_identities"]:,} distinct output identities. The 37 source entries and
three diagnostic controls are counted separately. Do not add the Chrome and GJS checks
as if they supplied more experimental successes.

The two original Summer 5 bridge trials failed through 300 ms after the target. We used
the 49,815-tick reference and 49,723-tick generated recording, plus the generated recording
with left and right both cleared at 122 ticks that originally pressed both. The reference
had no such ticks. This checks the interface used to verify recordings. It does not locate
the source of the old discrepancy or show that playback through the bridge works.

The controller code runs in Node. Chrome and Node both use V8. GJS supplies a second
engine. All checks use the same game logic. Only explicit verification requests are
counted. They are outside the step budgets of the search experiments.
"""
    return {
        OUT / "browser/summary.json": json_text(data),
        DOC / "browser/report.md": value,
        TEX / "browser.tex": tex_table("lrrrr", title, tbl, True),
    }


def verify(write=False):
    s = summary()
    emit(outputs(s), write)
    return s


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    data = verify(p.parse_args().write)
    print(data["overall"], "discrepancies", data["differences"])
