"""Rebuild the next-checkpoint analysis of 161 leading prefixes from numerical records.

These are follow-up measurements of branches with known outcomes. This is not
an evaluation on the candidate pools used to make the original choices.
"""

import argparse
import math
from collections import Counter, defaultdict

if __package__:
    from . import acg_penalty_analysis as study
else:
    import acg_penalty_analysis as study

PLAN = "32448f50a394da32ad4dc3ed21fcdb211fd181a6415d775f56a0b9a992b345b7"
MATCHES = "d3f392b97ac457c4486ed7cb05cb19159bfea23fda611ea2dbce28ce2b5b464e"
POLICIES = ("own", "matched", "aligned")
CUTS = (0, 1000, 3000)
EXAMPLE = "mech/bench/summer-5/g1-pulse-tube-seed11.json"


def config(data, previous, meta):
    settings = data["config"]
    sources = dict(
        plan=study.PAPER / "progress-plan.md",
        script=study.ROOT / "tools/polysim/acg_progress.mjs",
        reports=study.AUDIT / "reports.csv",
        replay=study.AUDIT / "replay.json",
        matches=study.AUDIT / "matches.json",
        input=study.AUDIT / "suffix_unpruned.json",
    )
    assert settings["sources"] == {k: study.sha(p) for k, p in sources.items()}
    assert settings["sources"]["plan"] == PLAN and settings["sources"]["matches"] == MATCHES
    assert settings["sources"]["input"] == previous["config"]["input"]
    assert settings["sources"]["replay"] == study.ENGINE
    assert settings["helpers"] == previous["config"]["helpers"]
    for name, digest in settings["helpers"].items():
        assert study.sha(study.ROOT / f"tools/polysim/{name}.mjs") == digest
    assert tuple(settings["cuts"]) == CUTS and settings["slack"] == 2000
    assert settings["game"] == meta["game"] and settings["node"] == meta["node"]


def cohort():
    groups = defaultdict(list)
    for r in study.read(study.AUDIT / "suffix_unpruned.json")["rows"]:
        edited = r["changed"] and r["final"] < r["base"] and r["lead"] > 0
        if r["cut"] != "checkpoint" or not (r["id"] == "base" or (edited and "/a0-seed" not in r["id"])):
            continue
        key = ".".join((r["track"], r["start"], str(r["at"]), r["prefixSHA256"]))
        groups[key].append(r)
    assert len(groups) == 167 and Counter(map(len, groups.values())) == {1: 152, 2: 15}
    for rows in groups.values():
        assert len({(r["aligned"], r["fixed"], r["lead"], r["checkpoint"]) for r in rows}) == 1
    return {k: min(v, key=lambda row: row["id"]) for k, v in groups.items()}


def check_match(match, elapsed, base):
    if match is None:
        return None
    assert isinstance(match["u"], int) and 0 < match["u"] <= base
    assert 0 <= match["distance"] <= 2 and 0 <= match["angle"] <= 30
    assert math.isfinite(match["deficit"]) and match["deficit"] >= 0
    score = elapsed + base - match["u"] + 20 * match["deficit"]
    assert math.isfinite(score) and match["score"] == score
    return base - score


def ledger(row, r, original, meta):
    """Make three records with two post-cut snapshots per continuation."""
    assert r["id"] == row["id"] == original["run"]
    assert original["key"] == row["key"]
    start = f"{r['track']}.{r['start']}"
    control = r["id"] == "base"
    group = meta["tracks"][r["track"]]
    initial = group["tas"][-1] if r["start"] == "tas" else group["human"][0]
    assert initial["frames"] == r["base"]
    i = r["checkpoint"]
    assert initial["crossings"][i - 1] == r["resume"] and r["resume"] - r["at"] == r["lead"]
    target = initial["crossings"][i]
    assert target == row["next"] and r["resume"] < target < r["base"]
    successful = initial if control else group["finals"][r["id"]]
    assert successful["frames"] == r["self"] == r["final"]
    assert successful["crossings"][i - 1] == r["at"] and row["own"]["following"] == successful["crossings"][i]
    assert original["finish"] == (r["base"] if control else None)
    assert r["at"] + CUTS[-1] < r["final"]
    ends = dict(own=r["self"], matched=original["finish"], aligned=r["aligned"])
    for name in POLICIES:
        arm = row[name]
        finish, next_cp, frames = arm["finish"], arm["following"], arm["frames"]
        assert finish == ends[name] and frames == (finish if finish is not None else r["base"] + 2000)
        assert arm["verified"] is (True if finish is not None else None)
        assert r["at"] + CUTS[-1] < frames <= r["base"] + 2000
        assert next_cp is None or r["at"] < next_cp <= frames
        if finish is not None:
            assert next_cp is not None and next_cp < finish
        if control:
            assert next_cp == target and finish == r["base"]
        item = dict(
            key=row["key"], run=r["id"], control=control, start=start, arm=name, cut_ms=r["at"],
            lead_ms=r["lead"], checkpoint=i, next_base_ms=target, next_ms=next_cp,
            next_lead_ms=None if next_cp is None else target - next_cp, base_ms=r["base"], finish_ms=finish,
            gain_ms=None if finish is None else r["base"] - finish, steps=frames,
        )
        last = 0
        for offset, sample, own in zip(CUTS, arm["samples"], row["own"]["samples"], strict=True):
            assert sample["elapsed"] == offset
            n = sample["changed"]
            assert type(n) is int and last <= n <= min(offset, last + (2000 if offset == 3000 else offset))
            last = n
            if name == "own":
                assert n == 0
            if n == 0:
                assert sample == own
            match = sample["match"]
            if offset == 0:
                assert match == {**original["single"], "score": original["cost"]}
            gain = check_match(match, r["at"] + offset, r["base"])
            item[f"changed_{offset}"] = n
            item[f"match_{offset}"] = match is not None
            item[f"gain_{offset}_ms"] = gain
        yield item


def tally(values):
    """Compare to a fixed crossing time. Count missing crossings separately."""
    values = list(values)
    return dict(
        ahead=sum(v is not None and v > 0 for v in values),
        tied=values.count(0),
        behind=sum(v is not None and v < 0 for v in values),
        missing=values.count(None),
    )


def counts(rows):
    def snapshot(offset):
        return dict(
            eligible=sum(r[f"match_{offset}"] for r in rows),
            projected=sum((r[f"gain_{offset}_ms"] or 0) > 0 for r in rows),
            identical=sum(r[f"changed_{offset}"] == 0 for r in rows),
        )

    return dict(
        n=len(rows), next_checkpoint=tally(r["next_lead_ms"] for r in rows), finish=tally(r["gain_ms"] for r in rows),
        snapshots={str(offset): snapshot(offset) for offset in CUTS},
    )


def results():
    data = study.read(study.OUT / "progress.json")
    previous = study.read(study.AUDIT / "matches.json")
    meta = study.read(study.AUDIT / "replay.json")
    config(data, previous, meta)
    old = {r["key"]: r for r in previous["rows"]}
    groups = cohort()
    assert len(data["rows"]) == len(groups) == len({r["key"] for r in data["rows"]})
    traces, rows = {}, []
    for row in data["rows"]:
        k = row["key"]
        r = groups[k]
        traces[r["track"], r["start"]] = r["base"]
        rows.extend(ledger(row, r, old[k], meta))
    assert len(traces) == 6 and data["steps"] == sum(r["steps"] for r in rows) + sum(traces.values())
    controls = [r for r in rows if r["control"]]
    sample = [r for r in rows if not r["control"]]
    assert len(controls) == 18 and len(sample) == 483
    assert len({r["key"] for r in sample}) == 161
    example = {r["arm"]: r for r in sample if r["run"] == EXAMPLE}
    assert len(example) == 3 and example["own"]["gain_ms"] == 30
    assert example["aligned"]["gain_ms"] == -1799 and example["matched"]["finish_ms"] is None

    def summarize(members):
        return {arm: counts([r for r in members if r["arm"] == arm]) for arm in POLICIES}

    combined = summarize(sample)
    for a in combined.values():
        assert a["n"] == 161 and a["snapshots"]["0"] == dict(eligible=161, projected=157, identical=161)
    assert combined["matched"]["finish"]["missing"] == 161 and combined["own"]["finish"]["ahead"] == 161
    assert combined["aligned"]["finish"]["behind"] == 2 and combined["aligned"]["finish"]["missing"] == 159
    summary = dict(
        all=combined,
        starts={k: summarize([r for r in sample if r["start"] == k]) for k in sorted({r["start"] for r in sample})},
        intact=summarize(controls), example=example,
        checks=dict(steps=data["steps"], start_traces=len(traces), branches=len(rows),
                    verified_finishes=sum(r["finish_ms"] is not None for r in rows)),
    )
    return {
        study.OUT / "progress_cases.csv": study.csv_bytes(rows),
        study.OUT / "progress_summary.json": study.json_bytes(summary),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    for path, payload in results().items():
        if args.write:
            path.write_bytes(payload)
        assert path.read_bytes() == payload, path
    print("Checked 161 leading prefixes and six controls through the following checkpoint and the finish.")
