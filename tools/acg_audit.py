"""ACG secondary diagnostics. Only --extract reads private local files.

The default run uses de-identified counts, improvement times, and offline verification
records. Run after tools/acg_evidence.py. All units are ticks (ms) unless specified.
"""

import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

if __package__:
    from . import acg_evidence as evidence
    from .score_lapquality import spearman_one_sided
    from .score_sensitivity import null_weights
else:
    import acg_evidence as evidence
    from score_lapquality import spearman_one_sided
    from score_sensitivity import null_weights

ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / "results/research"
AUDIT = RESEARCH / "acg-audit"
RAW = ROOT / "runs/research"
PLAN = ROOT / "docs/paper/acg2027/suffix-plan.md"
BENCH = ["summer-5", "winter-3", "winter-5", "desert-1", "summer-7"]
HUMAN = "summer-5-human"


def read_json(path):
    return json.loads(path.read_text())


def write_json(path, data):
    path.write_text(json.dumps(data, indent=1, allow_nan=False) + "\n")


def write_table(path, rows):
    pd.DataFrame(rows).to_csv(path, index=False, lineterminator="\n")


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def profile_files():
    """Return the 25 archived profiles and identify the six actual search starts."""
    yield HUMAN, "initial", RAW / "summer-5/a1/wr.json"
    yield "polished", "other", RAW / "summer-5/a1/m1-49691.json"
    yield "tas-target", "other", RAW / "summer-5/tas-start/a1-profile-49577.json"
    for track in BENCH[1:]:
        yield track, "transfer", RAW / "multitrack" / track / "a1-profile.json"
    for pos in range(2, 51, 3):
        yield "quality-" + str(pos), "quality", RAW / "summer-5/lapquality" / f"lb-pos{pos}.json"
    yield BENCH[0], "quality", RAW / "summer-5/lapquality/tas-pos2.json"


def extract_profile(curve, role, p):
    """Count only actual input changes. Flips are a different experiment."""
    params = p["params"]
    for key, value in dict(gridMs=100, edits=64, windowMs=1000, finishSlackMs=2000,
                           checkpointSlackMs=2000, endMarginMs=50).items():
        check(params[key] == value, (curve, key))
    cols = {s: i for i, s in enumerate(p["columns"])}
    times = range(0, p["base_frames"] - 1050 + 1, 100)
    check(p["seed"] == 1, curve)
    for t, point in zip(times, p["points"], strict=True):
        check(point["t"] == t, (curve, t))
        for mode in params.get("modes", ["open", "aligned"]):
            edits = [r for r in point["rows"] if r[cols["kind"]] == "edit" and r[cols["mode"]] == mode]
            check(len(edits) == 64, (curve, t, mode))
            changed = [r for r in edits if r[cols["changed"]] == 1]
            deltas = [r[cols["delta_ms"]] for r in changed if r[cols["finished"]] == 1]
            check(len(deltas) == sum(r[cols["delta_ms"]] is not None for r in changed), (curve, t, mode))
            yield dict(profile=curve, role=role, mode=mode, base_ms=p["base_frames"], t=t,
                       section=1 + sum(c <= t for c in p["crossings"]), changed=len(changed),
                       finishes=len(deltas), tied=deltas.count(0), faster=sum(x < 0 for x in deltas),
                       close=sum(abs(x) <= 20 for x in deltas))


def signatures(out):
    """Validate all local reports, including the 38 later than the December snapshot."""
    manifest = read_json(RESEARCH / "summer-5/paper/manifest.json")
    tracks = evidence.fidelity(RESEARCH, manifest)
    ref = {"a0": read_json(RAW / "summer-5/phase3/study/a0-seed2.json")["params"],
           "pulse": read_json(RAW / "s1/bench/summer-5/g1-pulse-seed2.json")["params"]["pulse"]}
    configs = {}
    reports = []
    for row in evidence.load_runs(RESEARCH / "acg2027/runs.csv"):
        key = tuple(row[col] for col in ("cohort", "track", "seed", "arm"))
        run = row["run"]
        fields = evidence.report(RAW, key, run, manifest, tracks, ref)
        check(all(row[k] == v for k, v in fields.items() if k != "evidence"), run)
        raw = (RAW / run).read_bytes()
        data = json.loads(raw)
        params = data["params"]
        encoded = json.dumps(params, sort_keys=True, separators=(",", ":")).encode()
        config = sha256(encoded).hexdigest()
        configs[config] = params
        applied = data["final_recording"].encode()
        reports.append(dict(run=run, report_sha256=sha256(raw).hexdigest(), input_sha256=sha256(applied).hexdigest(),
                            params_sha256=config, arm=data["arm"], threads=data["threads"],
                            revision=data.get("provenance", {}).get("commit", fields["commit"]),
                            source=fields["evidence"]))
    write_table(out / "reports.csv", reports)
    write_json(out / "parameters.json", configs)


def extract(runs, out):
    """Project private reports onto minimal numeric columns for offline analysis."""
    signatures(out)
    audit = read_json(RAW / "acg2027/replay.json")
    for entry in audit["tracks"].values():
        entry["n_human"] = len(entry["human"])
        # Suppress unrelated individual leaderboard records and never copy player labels or inputs.
        entry["human"] = entry["human"][:1]
    write_json(out / "replay.json", audit)
    steps = []
    for r in runs.itertuples():
        d = read_json(RAW / r.run)
        check(d["final_frames"] == r.final_ms and d["base_frames"] == r.base_ms, r.run)
        for j, event in enumerate(d["trajectory"]):
            steps.append(dict(run=r.run, update=j, ticks=event["ticks"], wall_s=event["wall_s"],
                              ms=event["frames"], window=event.get("window", [""])[0]))
    write_table(out / "updates.csv", steps)
    counts = []
    provenance = []
    for name, role, path in profile_files():
        p = read_json(path)
        src = p["provenance"]
        check(audit["engine"] == src["game_files"], name)
        check(src["track"]["sha256"] == audit["tracks"][p["track"]]["sha256"], name)
        counts.extend(extract_profile(name, role, p))
        provenance.append(dict(profile=name, node=src["node"], commit=src["commit"], dirty=src["dirty"],
                               ticks=p["ticks"], wall_s=p["wall_s"], seed=p["seed"]))
    write_table(out / "probe_counts.csv", counts)
    write_table(out / "probe_cost.csv", provenance)


def validate(audit, runs, steps):
    tracks = audit["tracks"]
    check(len(tracks) == 17 and sum(len(d["tas"]) for d in tracks.values()) == 37, "TAS coverage")
    check(sum(d["n_human"] for d in tracks.values()) == 50, "human coverage")
    finals = {key: (t, d["frames"]) for t, group in tracks.items() for key, d in group["finals"].items()}
    check(len(runs) == runs.run.nunique() == len(finals) == 300, "run coverage")
    check(set(runs.run) == set(steps.run), "trajectory coverage")
    for r in runs.itertuples():
        check(finals[r.run] == (r.track, r.final_ms), r.run)
        d = steps[steps.run == r.run]
        check(list(d["update"]) == list(range(len(d))), r.run)
        check(d.ms.iloc[0] == r.base_ms and d.ms.iloc[-1] == r.final_ms, r.run)
        check(d.ticks.iloc[0] == d.wall_s.iloc[0] == 0, r.run)
        check(d.ms.is_unique and d.ms.is_monotonic_decreasing, r.run)
        check(d.ticks.is_monotonic_increasing and d.wall_s.is_monotonic_increasing, r.run)
        check(d.ticks.max() <= r.budget_ticks <= r.ticks and d.wall_s.max() <= r.wall_s + .001, r.run)
        if r.arm == "a0":
            check(d.window.count() == len(d) - 1, r.run)


def horizon(times, s, base, pct=5, seconds=2):
    """Remaining ms at the first qualifying forward mean, clipped to the archived grid."""
    for i, t in enumerate(times):
        if np.mean(s[i:i + 10*seconds]) >= pct / 100:
            return int(base - t)
    return None


def auc_stats(times, scores, events, base):
    """Reproduce the declared search-window approximation and its seed bootstrap.

    AUC is a mean over events. First aggregate the weighted rank within each
    seed. Resampling (sum, count) pairs is identical to pooling those events.
    """
    weights = null_weights(times, base)
    pair = scores[:, None] - scores[None, :]
    ranks = ((pair > 0) + .5 * (pair == 0)) @ weights
    sums, counts = [], []
    for windows in events:
        idx = np.clip(np.rint(np.array(windows) / 100).astype(int), 0, len(times) - 1)
        sums.append(ranks[idx].sum())
        counts.append(len(windows))
    if not sum(counts):
        return (None, None, None)
    rng = np.random.default_rng(0)
    sample = rng.integers(0, len(events), size=(10000, len(events)))
    denom = np.array(counts)[sample].sum(axis=1)
    boot = np.array(sums)[sample].sum(axis=1)[denom > 0] / denom[denom > 0]
    return (sum(sums) / sum(counts), *np.percentile(boot, [2.5, 97.5]))


def profiles(counts, runs, steps):
    summaries, ranks = [], []
    for name, d in counts[counts["mode"] == "open"].groupby("profile", sort=False):
        base = int(d.base_ms.iloc[0])
        times = d.t.to_numpy()
        check(np.array_equal(times, np.arange(0, base-1049, 100)), name)
        check(((d.tied + d.faster <= d.finishes) & (d.finishes <= d.changed) & (d.changed <= 64)).all(), name)
        check(d.changed.min() > 0, name)
        s = ((d.finishes - d.tied) / d.changed).to_numpy()
        scales = {f"h_{p}pct_{k}s": horizon(times, s, base, p, k) for p in (1, 5, 10) for k in (1, 2, 3)}
        summaries.append(dict(profile=name, role=d.role.iloc[0], base_ms=base, points=len(d),
                              changed=d.changed.sum(), finishes=d.finishes.sum(), tied=d.tied.sum(),
                              faster=d.faster.sum(), **scales))
        if name in [HUMAN, *BENCH[1:]]:
            subset = runs[(runs.arm == "a0") & (runs.base_ms == base)]
            check(len(subset) == (10 if name == HUMAN else 5), name)
            events = [steps.loc[steps.run == path, "window"].dropna().to_numpy() for path in subset.run]
            for label, values in [("survival", s), ("late", times), ("close", (d.close / d.changed).to_numpy())]:
                auc, low, high = auc_stats(times, values, events, base)
                ranks.append(dict(profile=name, statistic=label, seeds=len(events), accepted=sum(map(len, events)),
                                  auc=auc, lower=low, upper=high))
    check(len(summaries) == 25, "profile coverage")
    return pd.DataFrame(summaries), pd.DataFrame(ranks)


def compare_time(runs, steps, comparisons):
    """Truncate every fresh method per track to the shortest observed wall duration."""
    fresh = runs[runs.cohort == "mechanism"].copy()
    check(len(fresh) == 150, "fresh cohort")
    fresh["limit_s"] = fresh.groupby("track").wall_s.transform("min")
    cols = ["track", "seed", "arm", "base_ms", "limit_s", "final_ms", "run"]
    # All update events use performance.now(). The archived run wall time is rounded
    # to ms in the run export. A check below guards this negligible boundary.
    def best(row, eps):
        return steps.loc[(steps.run == row.run) & (steps.wall_s <= row.limit_s + eps), "ms"].min()
    fresh["at_limit"] = [best(r, 0) for r in fresh.itertuples()]
    check(all(best(r, -.001) == best(r, .001) for r in fresh.itertuples()), "clock rounding")
    pairs = fresh.pivot(index=["track", "seed"], columns="arm", values="at_limit")
    records = []
    for r in comparisons[comparisons.cohort == "mechanism"].itertuples():
        diffs = pairs[r.reference] - pairs[r.tested]
        for track in [*BENCH, "pooled"]:
            v = diffs if track == "pooled" else diffs.loc[track]
            records.append(dict(comparison=r.comparison, track=track, n=len(v), wins=(v > 0).sum(),
                                losses=(v < 0).sum(), ties=(v == 0).sum(), mean_ms=v.mean(), median_ms=v.median()))
    return fresh[cols + ["at_limit"]], records


def outcomes(rows):
    result = dict(n=len(rows))
    for method in ["fixed", "aligned"]:
        groups = Counter("miss" if r[method] is None else
                         "won" if r[method] < r["base"] else "tied" if r[method] == r["base"] else "lost"
                         for r in rows)
        for label in ["won", "tied", "lost", "miss"]:
            result[f"{method}_{label}"] = groups[label]
        result[f"{method}_kept"] = sum(r[method] is not None and r[method] <= r["final"] for r in rows)
    for label, x, y in [("both", True, True), ("only_fixed", True, False), ("only_aligned", False, True),
                        ("neither", False, False)]:
        result[label] = sum((r["fixed"] is not None and r["fixed"] < r["base"]) == x and
                            (r["aligned"] is not None and r["aligned"] < r["base"]) == y for r in rows)
    return result


def splices(report, runs, replay):
    check(report["planHash"] == sha256(PLAN.read_bytes()).hexdigest(), "plan hash")
    check(report["slack"] == 2000 and report["game"] == replay["game"], "suffix setup")
    result = []
    ids = runs.set_index("run")
    for cut in ["half", "checkpoint"]:
        rows = [r for r in report["rows"] if r["cut"] == cut]
        controls = [r for r in rows if r["id"] == "base"]
        check(len(controls) == 6 and all(r["self"] == r["base"] == r["fixed"] for r in controls), "controls")
        result.append(dict(cut=cut, start="all", search="control", sample="base", **outcomes(controls)))
        pop = [r for r in rows if r["id"] != "base"]
        check(len(pop) == 300 and set(r["id"] for r in pop) == set(ids.index), cut)
        for r in pop:
            record = ids.loc[r["id"]]
            check(r["self"] == r["final"] == record.final_ms <= r["base"] == record.base_ms, r["id"])
            check(r["changed"] == (0 <= r["firstChange"] < r["at"]), r["id"])
            trace = replay["tracks"][r["track"]]
            own = trace["finals"][r["id"]]["crossings"]
            base = (trace["human"][0] if r["start"] == "human" else trace["tas"][-1])["crossings"]
            j = min(range(len(base)), key=lambda i: abs(2*base[i] - r["base"]))
            check(j + 1 == r["checkpoint"] and base[j] - own[j] == r["lead"], r["id"])
            expect = (r["base"] // 2,) * 2 if cut == "half" else (own[j], base[j])
            check((r["at"], r["resume"]) == expect, r["id"])
            r["search"] = "A0" if record.arm == "a0" else "forward"
            r["start_name"] = HUMAN if r["start"] == "human" else r["track"]
        for start in ["all", HUMAN, *BENCH]:
            for search in ["all", "A0", "forward"]:
                group = [r for r in pop if (start == "all" or r["start_name"] == start)
                         and (search == "all" or r["search"] == search)]
                if not group:
                    continue
                improved = [r for r in group if r["final"] < r["base"]]
                eligible = [r for r in improved if r["changed"]]
                # Deterministic representative for identical retained inputs and states.
                unique = {}
                for r in eligible:
                    key = (r["start_name"], r["at"], r["prefixSHA256"])
                    if key in unique:
                        check(all(unique[key][m] == r[m] for m in ("fixed", "aligned")), key)
                    unique.setdefault(key, r)
                samples = {"all": group, "improved": improved, "changed": eligible, "unique": list(unique.values())}
                if cut == "checkpoint":
                    samples["ahead"] = [r for r in eligible if r["lead"] > 0]
                for label, sample in samples.items():
                    result.append(dict(cut=cut, start=start, search=search, sample=label, **outcomes(sample)))
    return result


def analyse(out=AUDIT, extract_raw=False, skip_suffix=False):
    """Generate every diagnostic table and check all archived replay identifiers."""
    runs = pd.read_csv(RESEARCH / "acg2027/runs.csv")
    comparisons = pd.read_csv(RESEARCH / "acg2027/comparisons.csv")
    if extract_raw:
        AUDIT.mkdir(exist_ok=True, parents=True)
        extract(runs, AUDIT)
    out.mkdir(exist_ok=True, parents=True)
    audit = read_json(AUDIT / "replay.json")
    steps = pd.read_csv(AUDIT / "updates.csv")
    validate(audit, runs, steps)
    counts = pd.read_csv(AUDIT / "probe_counts.csv")
    summary, ranks = profiles(counts, runs, steps)
    write_table(out / "profiles.csv", summary)
    write_table(out / "ranking.csv", ranks)
    quality = summary[summary.role == "quality"]
    rho, p = spearman_one_sided(quality.base_ms, quality.h_5pct_2s)
    write_json(out / "quality.json", dict(n=len(quality), rho=rho, p_one_sided=p, permutations=100000))
    clipped, effects = compare_time(runs, steps, comparisons)
    write_table(out / "wall_runs.csv", clipped)
    write_table(out / "wall_effects.csv", effects)
    if not skip_suffix:
        original = read_json(AUDIT / "suffix.json")
        check(original.get("checkpointPruning", True), "pruned input")
        write_table(out / "suffix_counts.csv", splices(original, runs, audit))
        additional = AUDIT / "suffix_unpruned.json"
        if additional.exists():
            extra = read_json(additional)
            check(extra.get("checkpointPruning") is False, "unpruned input")
            write_table(out / "suffix_unpruned_counts.csv", splices(extra, runs, audit))
            for a, b in zip(original["rows"], extra["rows"], strict=True):
                for key, value in a.items():
                    if key in ("fixed", "aligned") and value is None:
                        continue
                    check(value == b[key], (a["id"], key))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extract", action="store_true", help="refresh reduced inputs from the private archive")
    parser.add_argument("--skip-suffix", action="store_true", help="skip the independent suffix experiment")
    parser.add_argument("--out", type=Path, default=AUDIT)
    args = parser.parse_args()
    analyse(args.out, args.extract, args.skip_suffix)
