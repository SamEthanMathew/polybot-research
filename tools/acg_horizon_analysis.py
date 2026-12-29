"""Validate and tabulate same-clock replay interventions from numerical records.

Use --write to regenerate the case table and summaries. By default check both
against the archive, without executing a simulator. No independent trials or
hypothesis tests are inferred from the repeated cuts.
"""

import argparse
import math
from collections import Counter, defaultdict

if __package__:
    from . import acg_penalty_analysis as study
else:
    import acg_penalty_analysis as study

CUTS = (500, 1000, 2000, 3000, 4000, 5000, 6000, 8000, 10000, 12000, 14000, 16000)
POLICIES = ("matched", "clock", "aligned")
PLAN = "6b0e738254fc72ae07395b413b763b5c2a04a70cef92072ed5b983bae7b94f96"
SOURCE = "4ef3f64c0c43add07596dbf29b0f8d8c3d3b9edb4494931f756780750eb301cf"


def group(r):
    if r["id"] == "base":
        return "intact"
    return "a0" if "/a0-seed" in r["id"] else "forward"


def check_config(config):
    assert tuple(config["cuts"]) == CUTS and config["slack"] == 2000
    meta = study.read(study.AUDIT / "replay.json")
    assert config["node"] == meta["node"] and config["game"] == meta["game"]
    files = dict(
        plan=study.PAPER / "horizon-plan.md",
        script=study.ROOT / "tools/polysim/acg_horizon.mjs",
        reports=study.AUDIT / "reports.csv",
        replay=study.AUDIT / "replay.json",
        matches=study.AUDIT / "matches.json",
        input=study.AUDIT / "suffix_unpruned.json",
    )
    assert config["sources"] == {k: study.sha(v) for k, v in files.items()}
    assert config["sources"]["input"] == SOURCE and config["sources"]["plan"] == PLAN
    assert config["sources"]["replay"] == study.ENGINE
    assert config["helpers"] == study.read(files["matches"])["config"]["helpers"]
    for name, digest in config["helpers"].items():
        assert study.sha(study.ROOT / f"tools/polysim/{name}.mjs") == digest


def check_cut(r, c, first):
    """A miss is distinct from a failed replay. Charge zero steps for the miss."""
    h, base, final = c["h"], r["base"], r["final"]
    t = base - h
    assert 0 < t < final <= base and h in CUTS and study.valid_hash(c["prefix"])
    changed = 0 <= first < t
    match = c["match"]
    assert (match is None) == (c["matched"] is None)
    if match is not None:
        assert 1 <= match["u"] <= base and 0 <= match["distance"] <= 2 and 0 <= match["angle"] <= 30
        assert 0 <= match["deficit"] and math.isfinite(match["deficit"])
        assert match["score"] == t + base - match["u"] + 20 * match["deficit"]
        if match["u"] == t:
            assert c["matched"] == c["clock"]
    if not changed:
        assert match is not None and match["u"] == t and match["score"] == base and match["distance"] == 0
    ticks = 0
    for method in POLICIES:
        item = c[method]
        if item is None:
            assert method == "matched" and changed
            continue
        end, diff = item["finish"], item["diff"]
        assert end is None or (type(end) is int and t < end <= base + 2000)
        assert item["verified"] is (True if end is not None else None)
        ticks += base + 2000 if end is None else end
        assert type(diff) is int and 0 <= diff <= min(final, end or final) - t
        if not diff:
            assert end == final
        if not changed:
            assert end == base
        if group(r) == "intact":
            assert diff == 0
    result = dict(
        group=group(r),
        track=r["track"],
        start=r["start"],
        run=r["id"],
        base_ms=base,
        own_ms=final,
        remaining_ms=h,
        cut_ms=t,
        prefix_sha256=c["prefix"],
        changed_prefix=changed,
        matched_ms=match["u"] if match else None,
        score_ms=match["score"] if match else None,
        match_distance_m=match["distance"] if match else None,
        match_angle_deg=match["angle"] if match else None,
        speed_deficit_mps=match["deficit"] if match else None,
    )
    for method in POLICIES:
        item = c[method]
        result[method + "_finish_ms"] = item["finish"] if item else None
        result[method + "_different_ticks"] = item["diff"] if item else None
    return ticks, result


def identity(row):
    return row["track"], row["start"], row["cut_ms"], row["prefix_sha256"]


def check_duplicate(outcomes, row):
    """Using an identical prefix must give the same lookup and outcome.

    The comparison with the recorded successful suffix can change if the same
    prefix belongs to two different outputs. That comparison is excluded here.
    """
    values = tuple(
        row[k]
        for k in (
            "base_ms",
            "changed_prefix",
            "matched_ms",
            "score_ms",
            "match_distance_m",
            "match_angle_deg",
            "speed_deficit_mps",
            *(m + "_finish_ms" for m in POLICIES),
        )
    )
    key = identity(row)
    assert outcomes.setdefault(key, values) == values


def summary(rows):
    by_id = Counter(map(identity, rows))
    hits = [r for r in rows if r["matched_ms"] is not None]
    hopeful = [r for r in hits if r["score_ms"] < r["base_ms"]]
    unique = {identity(r): r for r in rows}
    changed = [r for r in rows if r["changed_prefix"]]
    out = dict(
        outputs=len(rows),
        changed_prefixes=len(changed),
        matches=len(hits),
        misses=len(rows) - len(hits),
        optimistic=len(hopeful),
        distinct_prefixes=len(unique),
        prefix_multiplicities={str(k): v for k, v in Counter(by_id.values()).items()},
    )
    for method in POLICIES:
        finish = method + "_finish_ms"
        diff = method + "_different_ticks"

        def wins(r, key=finish):
            return r[key] is not None and r[key] < r["base_ms"]

        gains = [r for r in rows if wins(r)]
        finished = [r for r in rows if r[finish] is not None]
        out[method] = dict(
            attempts=len(hits) if method == "matched" else len(rows),
            finishes=len(finished),
            ties_with_start=sum(r[finish] == r["base_ms"] for r in finished),
            slower_than_start=sum(r[finish] > r["base_ms"] for r in finished),
            gains=len(gains),
            gain_fraction=len(gains) / len(rows),
            full_or_better=sum(r[finish] <= r["own_ms"] for r in gains),
            better_than_own=sum(r[finish] < r["own_ms"] for r in gains),
            changed_suffix_gains=sum(r[diff] > 0 for r in gains),
            identical_suffix_gains=sum(r[diff] == 0 for r in gains),
            optimistic_gains=sum(map(wins, hopeful)),
            distinct_gains=sum(map(wins, unique.values())),
            distinct_finishes=sum(r[finish] is not None for r in unique.values()),
            changed_prefix_finishes=sum(r[finish] is not None for r in changed),
        )
        assert all(r["changed_prefix"] for r in gains)
        assert out[method]["finishes"] == (
            out[method]["ties_with_start"] + out[method]["slower_than_start"] + out[method]["gains"]
        )
        assert out[method]["better_than_own"] <= out[method]["changed_suffix_gains"]
    return out


def tabulate(rows):
    cells = defaultdict(list)
    for row in rows:
        cells[row["group"], row["remaining_ms"]].append(row)
    result, curves = {}, []
    for cohort, n in [("forward", 183), ("a0", 13), ("intact", 6)]:
        result[cohort] = {}
        for h in CUTS:
            section = cells[cohort, h]
            assert len(section) == n
            by_start = defaultdict(list)
            for row in section:
                by_start[row["track"] + "." + row["start"]].append(row)
            s = summary(section)
            result[cohort][str(h)] = {
                "all": s,
                "starts": {name: summary(part) for name, part in sorted(by_start.items())},
            }
            for method in POLICIES:
                curves.append(
                    dict(
                        group=cohort,
                        remaining_ms=h,
                        policy=method,
                        outputs=n,
                        distinct_prefixes=s["distinct_prefixes"],
                        changed_prefixes=s["changed_prefixes"],
                        matches=s["matches"],
                        optimistic=s["optimistic"],
                        **s[method],
                    )
                )
    return result, curves


def results():
    data = study.read(study.OUT / "horizon.json")
    check_config(data["config"])
    rows = study.read(study.AUDIT / "suffix_unpruned.json")["rows"]
    old = [r for r in rows if r["cut"] == "checkpoint" and (r["id"] == "base" or r["final"] < r["base"])]
    assert Counter(map(group, old)) == {"forward": 183, "a0": 13, "intact": 6}
    previous = {m["key"]: m for m in study.read(study.AUDIT / "matches.json")["rows"]}
    historical = {}
    for r in rows:
        identity_key = r["track"], r["start"], r["at"], r["prefixSHA256"]
        values = historical.setdefault(identity_key, {"aligned": r["aligned"]})
        assert values["aligned"] == r["aligned"]
        if r["at"] == r["resume"]:
            values["clock"] = r["fixed"]
    ticks = sum(r["base"] for r in old if r["id"] == "base")
    cases, seen = [], {}
    n_shared, n_lookup = 0, 0
    for r, prior in zip(data["results"], old, strict=True):
        assert all(r[k] == prior[k] for k in ["track", "start", "id", "base", "final"])
        assert tuple(c["h"] for c in r["rows"]) == CUTS
        cost = r["final"]
        for cut in r["rows"]:
            extra, row = check_cut(r, cut, prior["firstChange"])
            cost += extra
            check_duplicate(seen, row)
            key = identity(row)
            if key in historical:
                n_shared += 1
                for policy, finish in historical[key].items():
                    assert row[policy + "_finish_ms"] == finish
            lookup = previous.get(".".join(map(str, key)))
            if lookup:
                n_lookup += 1
                if lookup["single"] is None:
                    assert cut["match"] is None
                else:
                    assert cut["match"] == {**lookup["single"], "score": lookup["cost"]}
                    assert row["matched_finish_ms"] == lookup["finish"]
            cases.append(row)
        assert r["ticks"] == cost
        ticks += cost
    assert data["ticks"] == ticks
    table, curves = tabulate(cases)
    table["checks"] = dict(
        shared_cuts=n_shared,
        shared_lookups=n_lookup,
        cuts=len(cases),
        ticks=ticks,
        branches=sum(c["attempts"] for c in curves),
        verified_finishes=sum(c["finishes"] for c in curves),
        own_replays=len(old),
        start_traces=6,
    )
    assert table["checks"]["branches"] + sum(r["matched_ms"] is None for r in cases) == 202 * 12 * 3
    return {
        study.OUT / "horizon_cases.csv": study.csv_bytes(cases),
        study.OUT / "horizon_curves.csv": study.csv_bytes(curves),
        study.OUT / "horizon_summary.json": study.json_bytes(table),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    for path, payload in results().items():
        if args.write:
            path.write_bytes(payload)
        assert path.read_bytes() == payload, path
    print("Checked 202 outputs at 12 cuts, including missed matches, duplicate prefixes and changed inputs.")
