"""Supplementary Direction A checks on the archived data, without the game.

These are sensitivity analyses, not additional predeclared gates. All bootstrap and
permutation results in the primary tables are retained independently of this file.
"""

import argparse
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from .acg_audit import AUDIT, BENCH, HUMAN, RESEARCH, ROOT, check, read_json, write_table
    from .acg_evidence import sign_flip
except ImportError:
    from acg_audit import AUDIT, BENCH, HUMAN, RESEARCH, ROOT, check, read_json, write_table
    from acg_evidence import sign_flip


def seed_blocks(pairs):
    """One sign per seed across every track, preserving all repeated worker streams."""
    blocks = []
    for comparison, d in pairs[pairs.cohort == "mechanism"].groupby("comparison", sort=False):
        check(d.groupby("seed").track.nunique().to_dict() == dict.fromkeys(range(7, 12), 5), comparison)
        sums = d.groupby("seed").diff_ms.sum().to_dict()
        p = sign_flip(list(sums.values()))
        averages = {f"mean_seed_{s}_ms": total/5 for s, total in sums.items()}
        blocks.append(dict(comparison=comparison, **averages, mean_ms=d.diff_ms.mean(), seed_block_p=p))
    return blocks


def exact_placement(times, base_ms):
    """Original A0 window-start distribution on a fixed lap, rounded/clipped to the probes.

    The simulator draws integer lengths 100..1499 by flooring a uniform draw.
    For a given length l, starts are uniform on 0..T-50-l-1. Here we count
    every possible integer start and give each length weight 1/1400.
    """
    lengths = np.arange(100, 1500)
    counts = base_ms - 50 - lengths
    check(min(counts) > 0, base_ms)
    # A length contributes equal mass to every t until t == counts[length].
    changes = np.bincount(counts, weights=1/(len(lengths)*counts))
    mass = np.cumsum(changes[::-1])[::-1][1:]
    indices = np.rint(np.arange(counts.max())/100).astype(int).clip(0, len(times) - 1)
    grouped = np.bincount(indices, weights=mass, minlength=len(times))
    check(abs(grouped.sum() - 1) < 1e-9, "start probability")
    return grouped


def discrete_aucs(probes, runs, steps):
    summary = []
    for name in [HUMAN, *BENCH[1:]]:
        open_loop = probes[(probes.profile == name) & (probes["mode"] == "open")]
        base = open_loop.base_ms.iloc[0]
        times = open_loop.t.to_numpy()
        weights = exact_placement(times, base)
        s = ((open_loop.finishes - open_loop.tied)/open_loop.changed).to_numpy()
        recorded = runs[(runs.base_ms == base) & (runs.arm == "a0")].run
        edits = steps.loc[steps.run.isin(recorded), "window"].dropna().to_numpy()
        idx = np.rint(edits/100).astype(int).clip(0, len(times)-1)
        aucs = {}
        for label, score in [("late", times), ("survival", s)]:
            diff = score[idx, None] - score[None, :]
            area = ((diff > 0) + .5 * (diff == 0)) @ weights
            aucs[label] = area.mean() if len(area) else None
        summary.append(dict(profile=name, events=len(idx), beyond_grid=sum(edits > times[-1]), **aucs))
    return summary


def splice_key(r):
    return ".".join([r["track"], r["start"], str(r["at"]), r["prefixSHA256"]])


def subset(splices, runs):
    arms = runs.set_index("run").arm.to_dict()
    rows = []
    for r in splices:
        if r["cut"] != "checkpoint" or (r["id"] != "base" and not (r["final"] < r["base"] and r["changed"])):
            continue
        method = "base" if r["id"] == "base" else "fixed" if arms[r["id"]] == "a0" else "forward"
        rows.append({**r, "key": splice_key(r), "search": method, "profile": HUMAN if r["start"] == "human"
                     else r["track"]})
    records = pd.DataFrame(rows)
    check(records.key.nunique() == 173 and len(records) == 188, "offset population")
    return records


def prefix_summary(records):
    rows = []
    for method in ["fixed", "forward"]:
        for track in ["all", HUMAN, *BENCH]:
            d = records[records.search == method]
            if track != "all":
                d = d[d.profile == track]
            if not len(d):
                continue
            a = d[d.lead > 0]
            rows.append(dict(search=method, profile=track, outputs=len(d), unique=d.key.nunique(), ahead=len(a),
                             unique_ahead=a.key.nunique(), lead_min_ms=d.lead.min(), lead_median_ms=d.lead.median(),
                             lead_max_ms=d.lead.max(), min_cut=d.resume.div(d.base).min(),
                             max_cut=d.resume.div(d.base).max(), fixed_finishes=d.fixed.count(),
                             aligned_finishes=d.aligned.count(), aligned_gains=(d.aligned < d.base).sum()))
    return rows


def offset_rows(records, offset_report, radius):
    """Retain every sampled offset and the 0-gain cases. Null denotes failure."""
    width = offset_report["config"]["radius"]
    results = {r["key"]: r for r in offset_report["results"]}
    check(len(results) == len(offset_report["results"]) == records.key.nunique(), "offset report length")
    check(set(results) == set(records.key) and 0 <= radius <= width, "prefix coverage")
    rows = []
    for r in records.itertuples():
        times = results[r.key]["times"]
        check(len(times) == 2*width+1, r.key)
        check(all(v is None or (r.at < v <= r.base+2000) for v in times), r.key)
        check(times[width] == (None if pd.isna(r.fixed) else int(r.fixed)), r.key)
        check(r.at-r.resume == -r.lead and abs(r.lead) <= width, r.key)
        interval = times[width-radius:width+radius+1]
        finished = [t for t in interval if t is not None]
        best = min(finished) if finished else None
        rows.append(dict(key=r.key, search=r.search, profile=r.profile, lead=r.lead, final=r.final, base=r.base,
                         run=r.id, radius_ms=radius, n_offsets=len(interval), n_finished=len(finished),
                         n_gain=sum(t < r.base for t in finished), best_ms=best,
                         has_finish=bool(finished), gain=best is not None and best < r.base,
                         full=best is not None and best <= r.final))
    return pd.DataFrame(rows)


def offset_summary(table):
    summary = []
    for (radius, search), subset in table.groupby(["radius_ms", "search"]):
        for track in ["all", HUMAN, *BENCH]:
            d = subset if track == "all" else subset[subset.profile == track]
            if d.empty:
                continue
            for kind in ["all", "ahead"]:
                selection = d[d.lead > 0] if kind == "ahead" else d
                if selection.empty:
                    continue
                # If original gains differ for the same prefix, retain the largest gain.
                unique = selection.sort_values(["final", "run"]).drop_duplicates("key")
                for unit, pop in [("output", selection), ("unique", unique)]:
                    summary.append(dict(radius_ms=radius, search=search, profile=track, sample=kind, unit=unit,
                                        n=len(pop), finish=pop.has_finish.sum(), gain=pop.gain.sum(),
                                        full=pop.full.sum(), attempts=pop.n_offsets.sum(),
                                        finishes=pop.n_finished.sum(), improved=pop.n_gain.sum()))
    return summary


def finishing_offsets(records, report):
    """One auditable row per finished trial, selecting the strongest original comparator."""
    radius = report["config"]["radius"]
    unique = records.sort_values(["final", "id"]).drop_duplicates("key").set_index("key")
    rows = []
    for trial in report["results"]:
        row = unique.loc[trial["key"]]
        for offset, t in enumerate(trial["times"], -radius):
            if t is None:
                continue
            rows.append(dict(profile=row.profile, search=row.search, run=row.id, checkpoint=row.checkpoint,
                             lead_ms=row.lead, offset_ms=offset, absolute_clock=offset == -row.lead,
                             base_ms=row.base, original_gain_ms=row.base-row.final, finish_ms=t, gain_ms=row.base-t,
                             prefix_sha256=row.prefixSHA256))
    return sorted(rows, key=lambda r: (r["search"], r["profile"], r["run"], r["offset_ms"]))


def check_costs(row, t, base):
    """Check elapsed row indices, the two scores and the offset from a matched row."""
    a, b = row["standard"], row["single"]
    for state in [a, b] if b else [a]:
        check(1 <= state["u"] <= base and state["deficit"] >= 0 and state["distance"] >= 0, "trace row")
        check(0 <= state["angle"] <= 180, "heading")
    check(abs(t - a["u"]) <= 4000, "tracking window")
    j = t - a["u"] + 100*a["distance"] + 20*a["deficit"] + 5*a["angle"]
    check(abs(row["J"] - j) < 1e-8, "tracking score")
    if b:
        check(b["distance"] <= 2 and b["angle"] <= 30, "matched gate")
        cost = t + base - b["u"] + 20*b["deficit"]
        if a["u"] == b["u"]:
            check(a == b, "same row")
            check(abs((base+j-cost) - (100*a["distance"] + 5*a["angle"])) < 1e-8, "common row")
    else:
        check(a["distance"] > 2 or a["angle"] > 30, "missed valid match")
        cost = base + j + 1
    check(abs(row["cost"] - cost) < 1e-8, "Single score")


def match_cases(records, steps, grid, report):
    """One row per prefix and starting lap, irrespective of later improvements."""
    parents = {p["run"]: p for p in report["parents"]}
    forward = records[records.search == "forward"]
    check(set(parents) == set(forward.id) and len(parents) == len(report["parents"]), "parent reports")
    reports = pd.read_csv(AUDIT / "reports.csv").set_index("run")
    for r in forward.itertuples():
        p = parents[r.id]
        history = steps[steps.run == r.id].sort_values("update").ms.tolist()
        check(p["sha256"] == reports.loc[r.id, "report_sha256"] and p["key"] == r.key, "parent source")
        check(p["updates"] == len(history)-1 and 0 <= p["prior"] < p["updates"], "parent index")
        check(history[p["prior"]] == p["reference"] and history[-1] == r.final, "parent time")
    values = {r["key"]: r for r in report["rows"]}
    offsets = {r["key"]: r["times"] for r in grid["results"]}
    check(len(values) == len(report["rows"]) and set(values) == set(offsets) == set(records.key), "match cases")
    width = grid["config"]["radius"]
    rows = []
    for key, g in records.groupby("key"):
        r = values[key]
        check(g.search.nunique() == 1 and r["run"] in set(g.id), "representative")
        base = int(g.base.iloc[0])
        t, c = int(g["at"].iloc[0]), int(g.resume.iloc[0])
        check_costs(r, t, base)
        a, b = r["standard"], r["single"]
        delta = b["u"]-c if b else None
        check(r["delta"] == delta, "row offset")
        check(r["verified"] is (True if r["finish"] is not None else None), "suffix verification")
        if b is None:
            check(r["finish"] is None, "no row on miss")
        elif abs(delta) <= width:
            check(r["finish"] == offsets[key][width+delta], "matched continuation")
        time = min((x for x in offsets[key] if x is not None), default=None)
        refs = [parents[name] for name in g.id if name in parents]
        rows.append(dict(key=key, search=g.search.iloc[0], profile=g.profile.iloc[0], outputs=len(g),
                         on_start=sum(p["reference"] == base for p in refs),
                         one_update=sum(p["updates"] == 1 for p in refs), base_ms=base,
                         t_ms=t, c_ms=c, lead_ms=c-t, standard_u_ms=a["u"], single_u_ms=b["u"] if b else None,
                         same_row=a == b, tracking_ms=base+r["J"], single_ms=r["cost"], matched=b is not None,
                         favourable=b is not None and r["cost"] < base, offset_ms=delta, finish_ms=r["finish"],
                         best_grid_ms=time))
    return pd.DataFrame(rows)


def match_counts(df):
    """Distinct cases in the specified subsets, retaining multiplicities separately."""
    ahead = df[(df.search == "forward") & (df.lead_ms > 0)]
    for name, data, weights in [("intact", df[df.search == "base"], "outputs"),
                               ("fixed", df[df.search == "fixed"], "outputs"),
                               ("forward", df[df.search == "forward"], "outputs"),
                               ("ahead", ahead, "outputs"), ("ahead_on_start", ahead, "on_start"),
                               ("ahead_one_update", ahead, "one_update")]:
        pop = data[data[weights] > 0]
        for track in ["all", HUMAN, *BENCH]:
            d = pop if track == "all" else pop[pop.profile == track]
            if d.empty:
                continue
            yield dict(sample=name, profile=track, outputs=d[weights].sum(), distinct=len(d),
                       matched=d.matched.sum(), same_row=d.same_row.sum(), favourable=d.favourable.sum(),
                       tracking_below=(d.tracking_ms < d.base_ms).sum(), outside=(d.offset_ms.abs() > 200).sum(),
                       finishes=d.finish_ms.count(), gains=(d.finish_ms < d.base_ms).sum(),
                       favourable_finishes=d[d.favourable].finish_ms.count(),
                       favourable_gains=(d.favourable & (d.finish_ms < d.base_ms)).sum(),
                       grid_finishes=d.best_grid_ms.count(), grid_gains=(d.best_grid_ms < d.base_ms).sum(),
                       favourable_grid_gains=(d.favourable & (d.best_grid_ms < d.base_ms)).sum())


def budget_sensitivity(runs, steps):
    """Conservative truncation by one possibly outstanding segment per worker."""
    # 128 edits + unchanged candidate, at most 4 s each, plus a 1 s commitment.
    # Subtract this also from fixed-suffix jobs for a symmetric comparison.
    margin = 16*(129*4000 + 1000)
    result = []
    for r in runs.itertuples():
        events = steps[steps.run == r.run]
        truncated = events[events.ticks <= r.budget_ticks-margin].ms.min()
        result.append(dict(run=r.run, margin=margin, last_update=events.ticks.max(),
                           nominal=r.budget_ticks, actual=r.ticks, final_ms=r.final_ms, truncated_ms=truncated))
    return result


def summary(out=AUDIT):
    out.mkdir(exist_ok=True, parents=True)
    pairs = pd.read_csv(RESEARCH / "acg2027/pairs.csv")
    runs = pd.read_csv(RESEARCH / "acg2027/runs.csv")
    probes = pd.read_csv(AUDIT / "probe_counts.csv")
    steps = pd.read_csv(AUDIT / "updates.csv")
    write_table(out / "seed_blocks.csv", seed_blocks(pairs))
    write_table(out / "placement.csv", discrete_aucs(probes, runs, steps))
    write_table(out / "tick_margin.csv", budget_sensitivity(runs, steps))
    splices = read_json(AUDIT / "suffix.json")["rows"]
    independent = AUDIT / "suffix_unpruned.json"
    check(splices == read_json(independent)["rows"], "checkpoint sensitivity")
    records = subset(splices, runs)
    write_table(out / "prefix_summary.csv", prefix_summary(records))
    if (AUDIT / "offsets.json").exists():
        report = read_json(AUDIT / "offsets.json")
        c = report["config"]
        for key, src in [("plan", ROOT / "docs/paper/acg2027/offset-plan.md"),
                         ("program", ROOT / "tools/polysim/acg_offsets.mjs"), ("input", independent)]:
            if src.is_file():
                check(sha256(src.read_bytes()).hexdigest() == c[key], key)
        check(c["radius"] == 200 and c["slack"] == 2000, "offset grid")
        table = pd.concat([offset_rows(records, report, w) for w in (0, 100, 200)], ignore_index=True)
        write_table(out / "offset_cases.csv", table)
        write_table(out / "offset_counts.csv", offset_summary(table))
        write_table(out / "offset_finishes.csv", finishing_offsets(records, report))
        if (AUDIT / "matches.json").is_file():
            cases = match_cases(records, steps, report, read_json(AUDIT / "matches.json"))
            cases.to_csv(out / "match_cases.csv", index=False, lineterminator="\n")
            write_table(out / "match_counts.csv", list(match_counts(cases)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=AUDIT)
    summary(parser.parse_args().out)
