"""Reconstruct the ACG tables offline from the project snapshot, or rescore just runs.csv."""

import argparse
import csv
import hashlib
import io
import itertools
import json
import math
import statistics
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1] / "results" / "research"
# Order is part of the original finite-bootstrap recipe. Values give position, base and target (ms).
KNOWN = {"summer-5": (2, 49_763, 49_577), "winter-3": (2, 34_378, 34_219),
         "winter-5": (3, 18_306, 18_148), "desert-1": (2, 25_139, 25_009), "summer-7": (3, 31_129, 31_029)}
PULSE, MULTI, SINGLE = "g1-pulse", "g1-pulse-ss", "g1-pulse-tube"
OLD = (2, 3, 4, 5, 6)
SEEDS = {"human": OLD + (8, 9, 10, 11, 12), "known": OLD, "mechanism": (7, 8, 9, 10, 11), "repeat": OLD}
# ID, cohort, tested arm, reference. Pairs across comparisons can share observations.
COMPARISONS = [
    ("human", "human", "m1", "a0"),
    ("A2", "known", "m1", "a0"),
    ("S1", "known", PULSE, "m1"),
    ("ablation", "known", PULSE, "g1-random"),
    ("S2", "known", MULTI, PULSE),
    ("F1-colored", "mechanism", PULSE, "g1-colored"),
    ("F1-keymix", "mechanism", PULSE, "g1-keymix"),
    ("F1-solid", "mechanism", PULSE, "g1-solid"),
    ("F2-standard", "mechanism", MULTI, PULSE),
    ("F2-single", "mechanism", MULTI, SINGLE),
    ("single-standard", "mechanism", SINGLE, PULSE),
]
REPEAT = ("summer-5", "winter-3")


def require(condition, where):
    if not condition:
        raise ValueError(f"Inconsistent evidence at {where}")


def read_json(path):
    return json.loads(path.read_bytes())


def track_list(name):
    return tuple(KNOWN)[:1] if name == "human" else tuple(KNOWN)[1:] if name == "A2" else tuple(KNOWN)


def design():
    """Union over comparisons prevents double counting shared controls."""
    keys = [(cohort, track, seed, arm) for name, cohort, tested, ref in COMPARISONS
            for track in track_list(name) for seed in SEEDS[cohort] for arm in (tested, ref)]
    keys.extend(("repeat", track, seed, PULSE) for track in REPEAT for seed in OLD)
    return dict.fromkeys(keys).keys()


def run_path(cohort, track, seed, arm):
    if cohort == "human":
        if seed in OLD:
            folder = "summer-5/phase3/study"
            arm = "m1-c128" if arm == "m1" else arm
        else:
            folder = "summer-5/phase4/p4b" if arm == "m1" else "summer-5/seeds10"
    elif cohort == "known":
        if arm in ("m1", "a0") and track != "summer-5":
            folder = f"multitrack/{track}"
        else:
            folder = f"{'s2' if arm == MULTI else 's1'}/bench/{track}"
    else:
        folder = f"mech/{'replicate' if cohort == 'repeat' else 'bench'}/{track}"
    return f"{folder}/{arm}-seed{seed}.json"


def baseline(cohort, track):
    position, base, target = (1, 49_815, "") if cohort == "human" else KNOWN[track]
    return position, base, target, round(300 * base / 49_815) * 10_000_000


def fidelity(root, manifest):
    checked = {}
    require(manifest["game_version"] == "0.6.3", "manifest game")
    for track, (pos, base, target) in KNOWN.items():
        f = read_json(root.parent / "tas" / f"fidelity-{track}.json")
        require(f["track"]["name"] == track and f["all_ok"] is True and f["game_files"] == manifest["game_files"]
                and f["source_commit"] == "439b8e2900706a1cf65c934ca7898828f819648d", track)
        laps = {row["position"]: row for row in f["results"]}
        for index, ms in ((1, target), (pos, base)):
            lap = laps[index]
            require(lap["replay_finished"] is True and lap["game_verify"] is True and lap["ok"] is True
                    and lap["claimed_frames"] == lap["replay_frames"] == ms, (track, index))
        checked[track] = f["track"]
    require(checked["summer-5"]["sha256"] == manifest["tracks"]["summer-5.json"], "Summer 5")
    return checked


def check_arm(arm, run, reference, path):
    p = run["params"]
    if arm == "a0":
        require(run["arm"] == "bf-uniform" and p == reference["a0"], path)
        return
    require(all(p[k] == v for k, v in dict(segment=1000, horizon=3000, candidates=128, metrePenaltyMs=100,
                                            speedPenaltyMs=20, headingPenaltyMs=5).items()), path)
    if arm == "m1":
        require(run["arm"] == "m1-c128" and p["start"] == "frame0" and p.get("edit_params", "phase2") == "phase2"
                and not p.get("ranker") and not p.get("archive"), path)
        return
    proposal = arm.split("-")[1]
    value = {MULTI: "safeset", SINGLE: "tube"}.get(arm, "none")
    require(run["arm"] == arm.replace("g1-", "g1-b1-") and p["proposals"] == proposal
            and p.get("value", "none") == value and p["beam"] == 1, path)
    if proposal == "pulse":
        require(p["pulse"] == reference["pulse"], path)
    if proposal == "solid":
        require(p["solid"] == {**reference["pulse"], "solid": True}, path)
    if value != "none":
        require(p["safeset"] == {"radius": 2, "headingTolDeg": 30}, path)


def report(root, key, path, manifest, tracks, reference):
    cohort, track, seed, arm = key
    pos, base, _, budget = baseline(cohort, track)
    raw = (root / path).read_bytes()
    run = json.loads(raw)
    check_arm(arm, run, reference, path)
    require(run["base_frames"] == base and run["threads"] == 16 and run["seed"] == seed
            and run["budget_ticks"] == budget and (arm != "a0" or run["base_position"] == pos), path)
    final = run["final_frames"]
    v = run["final_verification"]
    require(v["ok"] is True and v["game_verify"] is True and v["replay_frames"] == final
            and run["improvement_ms"] == base - final, path)
    history = run["trajectory"]
    require(history[0]["frames"] == base and history[0]["ticks"] == 0 and history[-1]["frames"] == final
            and history[-1]["ticks"] <= budget and all(a["ticks"] <= b["ticks"] and a["frames"] > b["frames"]
            for a, b in itertools.pairwise(history)), path)
    if cohort == "human" and (arm == "m1" or seed in OLD):
        folder, filename = path.rsplit("/", 1)
        rows = manifest["studies"][f"runs/research/{folder}"]
        m, = [r for r in rows if r["file"] == filename]
        require(hashlib.sha256(raw).hexdigest() == m["sha256"] and m["verified"] is True
                and all(m[k] == run[k] for k in ("arm", "seed", "threads", "budget_ticks", "ticks",
                                                  "final_frames", "params")), path)
        source, commit = "manifest", m["commit"]
    else:
        prov = run["provenance"]
        cfg = prov["config"]
        export = "runs/leaderboard/summer-5-top50.json" if cohort == "human" else f"runs/tas/{track}.json"
        require(prov["dirty"] is False and prov["track"] == tracks[track]
                and prov["game_files"] == manifest["game_files"] and prov["game_version"] == manifest["game_version"]
                and cfg["track"] == track and cfg["export"] == export and int(cfg["base"]) == pos
                and int(cfg["seed"]) == seed and float(cfg["budget"]) == budget and int(cfg["threads"]) == 16, path)
        source, commit = "report", prov["commit"][:7]
    stats = run["candidate_stats" if arm == "a0" else "stats"]
    return dict(final_ms=final, ticks=run["ticks"], wall_s=round(run["wall_s"], 3), passes=stats.get("passes", ""),
                finished=stats["finished"], commit=commit, evidence=source, run=path,
                candidates=stats.get("candidates", ""), score_calls=stats.get("safeset_lookups", ""),
                fallback_calls=stats.get("safeset_misses", ""))


def audit_row(audit, base, budget, path):
    require(int(audit["base_ms"]) == base and int(audit["budget_ticks"]) == budget
            and audit["game_verify"] == "1" and audit["final_ms"] == audit["replay_ms"]
            and audit["commit"] in ("8e17de7", "81522d3"), path)
    return dict(final_ms=int(audit["final_ms"]), ticks=int(audit["ticks"]), wall_s=float(audit["wall_s"]),
                passes=int(audit["passes"]), finished=int(audit["finished"]), commit=audit["commit"], evidence="audit",
                run=path, candidates="", score_calls=int(audit["score_calls"]) if audit["score_calls"] else "",
                fallback_calls=int(audit["fallback_calls"]) if audit["fallback_calls"] else "")


def extract(root):
    manifest = read_json(root / "summer-5/paper/manifest.json")
    tracks = fidelity(root, manifest)
    ref = {"a0": read_json(root / "summer-5/phase3/study/a0-seed2.json")["params"],
           "pulse": read_json(root / "s1/bench/summer-5/g1-pulse-seed2.json")["params"]["pulse"]}
    with (root / "mech/eval/audit.csv").open(newline="") as f:
        entries = list(csv.DictReader(f))
    audit = {"mech/" + x["run"]: x for x in entries}
    require(len(entries) == len(audit) == 160, "mechanism audit coverage")
    rows = []
    cross_checked = 0
    for key in design():
        cohort, track, seed, arm = key
        pos, base, target, budget = baseline(cohort, track)
        path = run_path(*key)
        if cohort in ("mechanism", "repeat"):
            fields = audit_row(audit.pop(path), base, budget, path)
            if (root / path).is_file():
                check = report(root, key, path, manifest, tracks, ref)
                require(fields == {**check, "evidence": "audit"}, path)
                cross_checked += 1
        else:
            fields = report(root, key, path, manifest, tracks, ref)
        rows.append(dict(cohort=cohort, track=track, seed=seed, arm=arm, position=pos, base_ms=base, target_ms=target,
                         verified_gain_ms=base-fields["final_ms"], budget_ticks=budget, **fields))
    require(not audit, "extra audit records")
    print(f"Cross-checked {cross_checked} of 160 mechanism audit rows against available JSON reports")
    return rows


def load_runs(path):
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in ("seed", "position", "base_ms", "target_ms", "verified_gain_ms", "budget_ticks",
                  "final_ms", "ticks", "passes", "finished", "candidates", "score_calls", "fallback_calls"):
            if r[k] != "":
                r[k] = int(r[k])
        r["wall_s"] = float(r["wall_s"])
    return rows


def lap_index(rows):
    laps = {}
    for r in rows:
        key = r["cohort"], r["track"], r["seed"], r["arm"]
        require(key not in laps and r["run"] == run_path(*key), key)
        require((r["position"], r["base_ms"], r["target_ms"], r["budget_ticks"]) == baseline(*key[:2]), key)
        require(0 < r["final_ms"] <= r["base_ms"] and r["verified_gain_ms"] == r["base_ms"] - r["final_ms"]
                and r["ticks"] >= r["budget_ticks"] and math.isfinite(r["wall_s"]) and r["wall_s"] > 0, key)
        count = r["candidates"] if r["arm"] == "a0" else r["passes"]
        require(isinstance(count, int) and count >= r["finished"] >= 0, key)
        if r["arm"] in (MULTI, SINGLE):
            require(0 <= r["fallback_calls"] <= r["score_calls"] and r["score_calls"] > 0, key)
        else:
            require(r["fallback_calls"] == r["score_calls"] == "", key)
        laps[key] = r["final_ms"]
    require(laps.keys() == design(), "run coverage")
    return laps


def signed_rank(diffs):
    """Two-sided archived rank approximation and exact conditional test with tied absolute ranks."""
    d = [x for x in diffs if x]
    sizes = Counter(map(abs, d))
    ranks = {}
    before = 0
    for x, size in sorted(sizes.items()):
        ranks[x] = 2 * before + size + 1  # Twice the midrank keeps counts integer.
        before += size
    doubled = [ranks[abs(x)] for x in d]
    positive = sum(rank for rank, x in zip(doubled, d, strict=True) if x > 0)
    small = min(positive, sum(doubled) - positive)

    def two_sided(weights, threshold):
        counts = Counter({0: 1})
        for rank in weights:
            counts += Counter({s + rank: n for s, n in counts.items()})
        return min(1.0, 2 * sum(n for s, n in counts.items() if s <= threshold) / (2 ** len(d)))

    # score_p4b requested SciPy's exact mode with zeros removed. It references untied
    # ranks 1..n and rounds the lower tail up. Conditional enumeration retains midranks.
    return two_sided(range(1, len(d) + 1), (small + 1) // 2), two_sided(doubled, small)


def holm(ps):
    adjusted = [1.0] * len(ps)
    running = 0
    for i, index in enumerate(sorted(range(len(ps)), key=ps.__getitem__)):
        running = max(running, min(1.0, ps[index] * (len(ps) - i)))
        adjusted[index] = running
    return adjusted


def sign_flip(track_sums):
    """All tracks have five observations, so sums give the same statistic as means."""
    value = abs(sum(track_sums))
    totals = (sum(sign * s for sign, s in zip(signs, track_sums, strict=True))
              for signs in itertools.product((-1, 1), repeat=len(track_sums)))
    return sum(abs(x) >= value for x in totals) / (2 ** len(track_sums))


def unpaired(blocks):
    """Exploratory equal-sized, blocked label permutation test, superiority and re-pairing bounds."""
    null = Counter({0: 1})
    observed = wins_lo = wins_hi = twice_score = comparisons = 0
    for test, ref in blocks:
        require(len(test) == len(ref) == len(blocks[0][0]) > 0, "unpaired blocks")
        pool = test + ref
        total = sum(pool)
        observed += sum(ref) - sum(test)
        # Each choice of indices is equally likely, including choices yielding tied times.
        local = Counter(total - 2 * sum(a) for a in itertools.combinations(pool, len(test)))
        combined = Counter()
        for x, count in null.items():
            for y, n in local.items():
                combined[x+y] += count*n
        null = combined
        twice_score += sum(2 * (a < b) + (a == b) for a in test for b in ref)
        comparisons += len(test) * len(ref)
        win_counts = [sum(a < b for a, b in zip(test, order, strict=True)) for order in itertools.permutations(ref)]
        wins_lo += min(win_counts)
        wins_hi += max(win_counts)
    p = sum(n for x, n in null.items() if abs(x) >= abs(observed)) / null.total()
    return dict(perm_p=p, superiority=twice_score / (2 * comparisons), min_wins=wins_lo, max_wins=wins_hi)


def paired(diffs):
    """Aggregate endpoint and the archived pooled paired bootstrap, including zero differences."""
    n = len(diffs)
    sample = np.random.default_rng(0).integers(0, n, size=(10_000, n))
    medians = np.median(np.asarray(diffs, dtype=float)[sample], axis=1)
    lo, hi = np.percentile(medians, [2.5, 97.5])
    historical, tied = signed_rank(diffs)
    return dict(n_pairs=n, wins=sum(x > 0 for x in diffs), ties=diffs.count(0), losses=sum(x < 0 for x in diffs),
                median_ms=statistics.median(diffs), ci_lo_ms=float(lo), ci_hi_ms=float(hi),
                mean_ms=statistics.mean(diffs), declared_p=historical, tied_p=tied)


def decision(row, tracks):
    name = row["comparison"]
    if name == "single-standard":
        return "reported"
    if name == "A2":
        ok = sum(t["wins"] >= 4 and t["median_ms"] > 0 for t in tracks) >= 3
    else:
        needed = 8 if name == "human" else 15
        p = row["holm_p"] if row["family"] else row["declared_p"]
        ok = row["wins"] >= needed and row["median_ms"] > 0 and p < 0.05
    return "pass" if ok else "fail"


def repeat_stats(laps):
    for track in REPEAT:
        old = [laps["known", track, s, PULSE] for s in OLD]
        new = [laps["repeat", track, s, PULSE] for s in OLD]
        d = [a - b for a, b in zip(old, new, strict=True)]
        yield dict(track=track, n=len(d), identical=d.count(0), sd_ms=statistics.stdev(d) / math.sqrt(2),
                   max_abs_ms=max(map(abs, d)), mean_abs_ms=statistics.mean(map(abs, d)))


def tables(rows):
    laps = lap_index(rows)
    comparisons, tracks, pairs = [], [], []
    for name, cohort, test, ref in COMPARISONS:
        info = dict(comparison=name, cohort=cohort, tested=test, reference=ref)
        diffs, sums, blocks = [], [], []
        for track in track_list(name):
            a = [laps[cohort, track, s, test] for s in SEEDS[cohort]]
            b = [laps[cohort, track, s, ref] for s in SEEDS[cohort]]
            d = [y - x for x, y in zip(a, b, strict=True)]
            for seed, x, y in zip(SEEDS[cohort], a, b, strict=True):
                pairs.append(dict(**info, track=track, seed=seed, tested_ms=x, reference_ms=y, diff_ms=y-x))
            # The ten human pairs come from two separate five-seed campaigns.
            local = [(a[i:i+5], b[i:i+5]) for i in range(0, len(d), 5)]
            blocks.extend(local)
            sums.append(sum(d))
            diffs.extend(d)
            tracks.append(dict(**info, track=track, **paired(d), **unpaired(local)))
        family = name[:2] if name.startswith(("F1-", "F2-")) else ""
        comparisons.append(dict(**info, family=family, n_tracks=len(sums), **paired(diffs),
                                track_p=sign_flip(sums) if len(sums) > 1 else "", **unpaired(blocks),
                                holm_p="", tied_holm_p="", perm_holm_p=""))
        for row in tracks[-len(sums):]:
            kept = [p["diff_ms"] for p in pairs if p["comparison"] == name and p["track"] != row["track"]]
            row["omit_mean_ms"] = statistics.mean(kept) if kept else ""
            row["omit_p"], row["omit_tied_p"] = signed_rank(kept) if kept else ("", "")
    for family in ("F1", "F2"):
        group = [c for c in comparisons if c["family"] == family]
        for src, dst in (("declared_p", "holm_p"), ("tied_p", "tied_holm_p"), ("perm_p", "perm_holm_p")):
            adjusted = holm([r[src] for r in group])
            for row, p in zip(group, adjusted, strict=True):
                row[dst] = p
    for row in comparisons:
        row["decision"] = decision(row, [r for r in tracks if r["comparison"] == row["comparison"]])
    return {"runs": rows, "comparisons": comparisons, "tracks": tracks, "pairs": pairs,
            "repeats": list(repeat_stats(laps))}


def check_audits(root, laps):
    """The S1 and S2 detached evaluator archives also contain independent replay summaries."""
    for path, arms in (("s1/eval/audit.json", (PULSE, "m1")), ("s1/eval/ablation/audit.json", ("g1-random",)),
                       ("s2/eval/audit.json", (MULTI,))):
        audit = read_json(root / path)
        require(audit["tracks"].keys() == KNOWN.keys(), path)
        for track, data in audit["tracks"].items():
            expected = {f"{arm}-seed{s}": laps["known", track, s, arm] for arm in arms for s in OLD}
            for row in data["laps"]:
                require(row["ok"] is True and row["verify"] is True
                        and expected.pop(row["name"]) == row["reported"] == row["frames"], (path, track, row))
            require(not expected, (path, track))


def check_scores(root, data):
    """Compare independently computed endpoints, intervals, p values and decisions with saved scores."""
    human = read_json(root / "summer-5/seeds10/seeds10_score.json")
    a2 = read_json(root / "multitrack/score.json")
    s1 = read_json(root / "s1/eval/score_ablation.json")
    s2 = read_json(root / "s2/eval/score.json")
    mech = read_json(root / "mech/eval/score.json")
    laps = lap_index(data["runs"])
    check_audits(root, laps)
    require(human["seeds"] == list(SEEDS["human"]), "human seeds")
    for arm, ms in human["laps_ms"].items():
        require(ms == [laps["human", "summer-5", s, arm] for s in SEEDS["human"]], arm)
    for score, cohort in ((s1, "known"), (s2, "known"), (mech, "mechanism")):
        for arm, by_track in score["laps_ms"].items():
            for track, ms in by_track.items():
                require(ms == [laps[cohort, track, s, arm] for s in SEEDS[cohort]], (cohort, track, arm))

    def match(row, saved, track=None, seeds=None):
        name = row["comparison"]
        d = [p["diff_ms"] for p in data["pairs"]
             if p["comparison"] == name and (track is None or p["track"] == track)
             and (seeds is None or p["seed"] in seeds)]
        require(saved["diffs_ms"] == d and saved["faster"] == row["wins"] and saved["pairs"] == row["n_pairs"]
                and saved["median_diff_ms"] == row["median_ms"] and saved["wilcoxon_p"] == row["declared_p"]
                and saved["ci95_ms"] == [row["ci_lo_ms"], row["ci_hi_ms"]], (name, track))
        if "pass" in saved:
            require(saved["pass"] == (row["decision"] == "pass"), name)
        for k, field in (("holm_p", "holm_p"), ("track_sign_flip_p", "track_p")):
            if k in saved:
                require(saved[k] == row[field], name)

    fresh = SEEDS["human"][5:]
    secondary = paired([laps["human", "summer-5", s, "a0"] - laps["human", "summer-5", s, "m1"] for s in fresh])
    secondary["comparison"] = "human"
    secondary["decision"] = "pass" if secondary["wins"] >= 4 and secondary["median_ms"] > 0 else "fail"
    match(secondary, human["secondary_new_seeds_8_12"], seeds=fresh)
    scores = {"human": human["primary_m1_vs_a0_n10"], "S1": s1["primary_g1_pulse_vs_m1"],
              "ablation": s1["ablation_pulse_vs_random"], "S2": s2["primary_ss_vs_g1_pulse"]}
    for row in data["comparisons"]:
        name = row["comparison"]
        if name == "A2":
            passed = 0
            for t in data["tracks"]:
                if t["comparison"] == name:
                    flag = t["wins"] >= 4 and t["median_ms"] > 0
                    passed += flag
                    result = a2["tracks"][t["track"]]["m1_vs_a0"]
                    match({**t, "decision": "pass" if flag else "fail"}, result, t["track"])
            require(a2["primary"] == {"tracks_passing": passed, "pass": row["decision"] == "pass"}, name)
        elif name in scores:
            match(row, scores[name])
            if name in ("S1", "S2"):
                by_track = s1["per_track_vs_m1"] if name == "S1" else s2["per_track"]
                for t in data["tracks"]:
                    if t["comparison"] == name:
                        match(t, by_track[t["track"]], t["track"])
        else:
            family = mech["families"][row["family"]] if row["family"] else mech["reported"]
            score = family[f"{row['tested']}_vs_{row['reference']}"]
            match(row, score)
            for t in data["tracks"]:
                if t["comparison"] == name:
                    match(t, score["per_track"][t["track"]], t["track"])
                    require(t["omit_p"] == score["leave_one_track_out_p"][t["track"]], name)
    for row in data["repeats"]:
        track = row["track"]
        saved = mech["replicate"][track]
        require(saved["original_ms"] == [laps["known", track, s, PULSE] for s in OLD]
                and saved["rerun_ms"] == [laps["repeat", track, s, PULSE] for s in OLD]
                and saved["identical"] == row["identical"]
                and math.isclose(saved["replicate_sd_ms"], row["sd_ms"]), track)


def csv_bytes(rows):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="project research results directory")
    parser.add_argument("--runs", type=Path, help="rescore a portable runs.csv without the original reports")
    parser.add_argument("--out", type=Path, help="output directory (default ROOT/acg2027)")
    parser.add_argument("--check", action="store_true", help="require byte-identical existing CSVs, writing nothing")
    args = parser.parse_args(argv)
    out = args.out or (args.root / "acg2027")
    data = tables(load_runs(args.runs) if args.runs else extract(args.root))
    if not args.runs:
        check_scores(args.root, data)
    if not args.check:
        out.mkdir(parents=True, exist_ok=True)
    for name, rows in data.items():
        path = out / f"{name}.csv"
        content = csv_bytes(rows)
        if args.check:
            require(content == path.read_bytes(), path)
        else:
            path.write_bytes(content)
        print(f"{name}: {len(rows)} rows")


if __name__ == "__main__":
    main()
