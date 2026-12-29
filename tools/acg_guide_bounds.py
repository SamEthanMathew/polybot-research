"""Which of the observed gaps on the additional layouts must survive empty-pool repair?"""

import argparse
from fractions import Fraction
from itertools import product

import acg_layout_results as layouts
from acg_report_io import DOC, OUT, TEX, emit, json_text, label, read, require, sha, tex_table

PLAN = DOC / "layouts/bounds-plan.md"
INTENT = OUT / "layouts/bounds-intent.json"
PARENT = OUT / "layouts/recovery/results.json"
GUIDES = dict(source="Start", standard="Standard", once="Once")
METRICS = ("gap", "all_empty_min", "survivor_min", "change", "initial_change_min", "any_change_min")


def initial_stop(r):
    """Conservative certificate using the earliest possible expiry, before any commitment."""
    if r["terminal"] != "no_candidate" or len(r["path"]) != 1:
        return False
    hand = r["handoff"]
    a = r["path"][0]["a"]
    deadlines = r["checkpoint_limits"]
    cp = hand["checkpoint"]
    require(0 <= cp <= len(deadlines) and a == hand["frame"] and not hand["early"], "invalid first decision")
    require(deadlines == sorted(deadlines), "unordered deadlines")
    if cp == len(deadlines):
        return False
    d = deadlines[cp] + 1 - a
    require(d > 0, "deadline already missed")
    if not d < min(1000, r["limit_ms"] - a):
        return False
    work = r["path"][0]["steps"]
    require(work >= 129 * d, "rollout stopped before first possible expiry")
    return work == 129 * d


def cell(rows):
    empty = [r for r in rows if r["terminal"] == "no_candidate"]
    require(all(r["path"] and r["path"][-1]["index"] == -1 for r in empty), "empty-pool record")
    initial = sum(len(r["path"]) == 1 for r in empty)
    ruled_out = sum(map(initial_stop, empty))
    known = sum(r["path"][-1]["steps"] > 129000 for r in empty)
    require(known + ruled_out <= len(empty), "overlapping certificates")
    return dict(
        n=len(rows),
        finishes=sum(r["terminal"] == "finish" for r in rows),
        first=initial,
        later=len(empty) - initial,
        within=ruled_out,
        beyond=known,
        ambiguous=len(empty) - known - ruled_out,
    )


def group(records, keys, guide):
    cases = {
        f"{h // 1000}_{m}": cell([records[*k, m, h, guide] for k in keys])
        for h, m in product(layouts.HORIZONS, layouts.MODES)
    }
    own3, borrow3, own8, borrow8 = (cases[name] for name in ("3_own", "3_exchange", "8_own", "8_exchange"))
    gap = own8["finishes"] - borrow8["finishes"]
    delta = gap - own3["finishes"] + borrow3["finishes"]
    weak = gap - borrow8["first"] - borrow8["later"]
    first_delta = delta - sum(r["first"] - r["within"] for r in (borrow8, own3))
    return dict(
        n=len(keys),
        gap=gap,
        all_empty_min=weak,
        survivor_min=weak + borrow8["within"],
        change=delta,
        initial_change_min=first_delta,
        any_change_min=first_delta - borrow8["later"] - own3["later"],
        cells=cases,
    )


def sensitivity(rows, metric):
    parts = [r for r in rows if r["n"]]
    if not parts:
        return None
    n = sum(r["n"] for r in parts)
    total = sum(r[metric] for r in parts)
    return dict(
        pooled=str(Fraction(total, n)),
        equal_track=str(sum(Fraction(r[metric], r["n"]) for r in parts) / len(parts)),
        omit={
            t: str(Fraction(total - r[metric], n - r["n"]))
            for t, r in zip(layouts.TRACKS, rows, strict=True)
            if 0 < r["n"] < n
        },
    )


def calculate(records, keys):
    detail, table = {}, []
    for g in GUIDES:
        tracks = {t: group(records, [k for k in keys if k[0] == t], g) for t in layouts.TRACKS}
        full = group(records, keys, g)
        require(all(sum(row[m] for row in tracks.values()) == full[m] for m in ("n", *METRICS)), "guide or track mix")
        data = {m: sensitivity(list(tracks.values()), m) for m in METRICS}
        detail[g] = dict(by_track=tracks, all=full, rates=data)
        for t, record in [*tracks.items(), ("all", full)]:
            if g != "source" and t != "all":
                continue
            b = record["cells"]["8_exchange"]
            title = GUIDES[g] if t == "all" else label(t)
            fields = [
                record["gap"],
                b["first"],
                b["within"],
                b["later"],
                record["all_empty_min"],
                record["survivor_min"],
                record["change"],
                record["initial_change_min"],
                record["any_change_min"],
            ]
            table.append([title, record["n"], *(fields if record["n"] else ["---"] * len(fields))])
    columns = ["Layout", "$N$", "$G$", "First", "$Q$", "$R$", "All", "Surv.", "$C$", "Initial", "Any"]
    return detail, tex_table("lrrrrrrrrrr", columns, table, True)


def verify(write=False):
    require(sha(INTENT) == "206d01396eeb35e145fcc1d6612e964dd39a9682b91fc9a02d314f749cfbe00f", "bounds intent")
    require(
        read(INTENT)["plan_sha256"] == sha(PLAN) and read(PARENT)["parameters"]["bounds_intent_sha256"] == sha(INTENT),
        "unbound analysis plan",
    )
    qualifying = layouts.load("qualification")
    keys = sorted((*p, a) for p, e in qualifying.items() if e["qualification"]["eligible"] for a in layouts.ARMS)
    records = {k: e["row"] for k, e in layouts.load("recovery").items()}
    require(
        set(records) == {(*k, m, h, g) for k, m, h, g in product(keys, layouts.MODES, layouts.HORIZONS, GUIDES)},
        "incomplete grid",
    )
    outcome, table = calculate(records, keys)
    emit({OUT / "layouts/rescue-bounds.json": json_text(outcome), TEX / "guide-bounds.tex": table}, write)
    return outcome


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    for name, rows in verify(p.parse_args().write).items():
        print(name, {k: v for k, v in rows["all"].items() if k != "cells"})
