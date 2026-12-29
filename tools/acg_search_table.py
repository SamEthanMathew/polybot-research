"""Recompute the compact article comparison on the same 244 prefixes, at h=8 seconds."""

import argparse
from itertools import product

import acg_playback_transitions as historical
from acg_report_io import OUT, TEX, actions, emit, json_text, read, require, tex_table

CASES = ("own", "exchange")
HORIZONS = (("Long", "On"), ("Long", "Off"), ("Short", "On"), ("Short", "Off"), ("Fallback", "On"))


def ledger(name):
    data = read(OUT / name / "results.json")
    require(data["study"] == name and data["completed"], "incorrect study")
    out = {}
    for e in data["jobs"]:
        j = tuple(e["job"])
        require(j not in out and e["status"] == "completed", "unexpected attempt")
        out[j] = e["row"]
    return out


def collect():
    keys, original, no_cutoff, _ = historical.paired_data()
    short = ledger("short-panel")
    revised = ledger("fallback/empty")
    controls = ledger("fallback/controls")
    require(
        len(revised) == 281 and len(controls) == 25 and not revised.keys() & controls.keys(), "missing fallback records"
    )
    require(len(short) == 976, "incorrect short panel")
    series = {}
    for k, m in product(keys, CASES):
        lookup = (k, 8000, m)
        j = (*k, 8000, m)
        old = original[lookup]
        require((j in revised) == (old["terminal"] == "no_candidate"), "fallback trigger")
        new = revised.get(j, controls.get(j, old))
        runs = (old, no_cutoff[lookup], short[*j, "legacy"], short[*j, "disabled"], new)
        for condition, r in zip(HORIZONS, runs, strict=True):
            require(
                all(old[x] == r[x] for x in ("prefix_sha256", "lock_sha256", "base_ms", "stream", "b", "mode")),
                "alignment",
            )
            require(r["h"] == 8000 and bool(r["verified"]) == (r["terminal"] == "finish"), "finish")
            require(r["ticks"] == r["base_ms"] + r["prefix_ticks"] + sum(d["steps"] for d in r["path"]), "charging")
            series.setdefault(condition, {}).setdefault(m, {})[k] = r
    return series


def calculate(series):
    all_rows, details = [], []
    old = series[HORIZONS[0]]["exchange"]
    for key in HORIZONS:
        own, other = (series[key][k] for k in CASES)
        require(own.keys() == other.keys() == old.keys() and len(own) == 244, "not matched")
        starts = sum(actions(v) > 0 for v in other.values())
        finals = {k for k, v in other.items() if v["finish_ms"]}
        earlier = {k for k, v in old.items() if v["finish_ms"]}
        won, lost = len(finals - earlier), len(earlier - finals)
        require(len(finals) == 23 + won - lost, "transitions")
        early = sum(v["terminal"] == "deadline" for v in other.values())
        empty = [v for v in other.values() if v["terminal"] == "no_candidate"]
        initial = sum(not actions(v) for v in empty)
        later = len(empty) - initial
        limit = sum(v["terminal"] == "limit" for v in other.values())
        require(early + initial + starts == 244 and starts == later + limit + len(finals), "borrowed stages")
        wh = sum(bool(v["finish_ms"]) for v in own.values())
        ticks = sum(v["ticks"] for v in other.values())
        first = sum(not actions(old[k]) and actions(r) > 0 for k, r in other.items())
        features = dict(
            rule=key[0],
            cutoffs=key[1],
            own=wh,
            act=starts,
            early=early,
            first=initial,
            later=later,
            limit=limit,
            borrowed=len(finals),
            won=won,
            lost=lost,
            ticks=ticks,
            previously_blocked_now_act=first,
            blocked_now_finish=sum(not actions(old[k]) for k in finals),
            previously_acted_now_blocked=sum(actions(old[k]) > 0 and not actions(r) for k, r in other.items()),
        )
        details.append(features)
        all_rows.append([*key, wh, starts, early, initial, later, limit, len(finals), f"{ticks / 1e6:,.1f}"])
    require(
        all_rows[0][2:-1] == [220, 98, 6, 140, 49, 26, 23] and all_rows[1][2:-1] == [220, 244, 0, 0, 0, 221, 23],
        "reference policies",
    )
    require(
        details[-1]["lost"] == 0 and details[-1]["previously_acted_now_blocked"] == 0,
        "fallback changed earlier successes",
    )
    return details, tex_table(
        "llrrrrrrrr",
        ["Score", "Cut", "Own", "Act", "Early", "First", "Later", "Limit", "Finish", "Steps"],
        all_rows,
        True,
    )


def verify(write=False):
    measured, article = calculate(collect())
    emit({OUT / "fallback/article-eight.json": json_text(measured), TEX / "policies.tex": article}, write)
    return measured


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    print(verify(args.write))
