"""Check the ACG numerical record, offline, without any game files.

Run as python tools/acg_verify.py from the repository or the replication ZIP.
Supply --complete to require the additional offset and deterministic replay
audits. Use --strict with the original Python libraries to compare PDF bytes.
"""

import argparse
import hashlib
import json
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

if __package__:
    from . import acg_audit as audit
    from . import acg_evidence as evidence
    from . import acg_figures as figures
    from . import acg_passes as passes
    from . import acg_robustness as robust
    from . import acg_tables as tables
else:
    import acg_audit as audit
    import acg_evidence as evidence
    import acg_figures as figures
    import acg_passes as passes
    import acg_robustness as robust
    import acg_tables as tables

BASE = audit.RESEARCH / "acg2027"
PAPER = audit.ROOT / "docs/paper/acg2027"
check = audit.check
load = audit.read_json


def verify_sources(runs):
    """Trace programme settings and related inputs without disclosing controls."""
    reports = pd.read_csv(audit.AUDIT / "reports.csv").set_index("run")
    params = load(audit.AUDIT / "parameters.json")
    check(reports.index.is_unique and set(reports.index) == set(runs.run), "source reports")
    check(reports.source.value_counts().to_dict() == {"report": 285, "manifest": 15}, "provenance")
    check(reports.threads.eq(16).all() and set(params) == set(reports.params_sha256), "configs")
    for digest, obj in params.items():
        data = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
        check(digest == hashlib.sha256(data).hexdigest(), "configuration digest")
    manifest = load(audit.RESEARCH / "summer-5/paper/manifest.json")
    check(manifest["game_files"] == load(audit.AUDIT / "replay.json")["engine"], "archived game files")
    historical = {folder.removeprefix("runs/research/") + "/" + r["file"]: r
                  for folder, rows in manifest["studies"].items() for r in rows}
    indexed = runs.set_index("run")
    def at(arm):
        return params[reports.loc[indexed[indexed.arm == arm].index[0], "params_sha256"]]

    ref = {"a0": at("a0"), "pulse": at("g1-pulse")["pulse"]}
    for run, r in reports.iterrows():
        row = indexed.loc[run]
        check(r.revision.startswith(row["commit"]), run)
        config = params[r.params_sha256]
        evidence.check_arm(row.arm, {"arm": r.arm, "params": config}, ref, run)
        if r.source == "manifest":
            m = historical[run]
            check(r.report_sha256 == m["sha256"] and config == m["params"] and m["verified"], run)
            check(m["final_frames"] == row.final_ms and m["seed"] == row.seed, run)
    for job in load(audit.AUDIT / "development.json")["rows"]:
        if job["provenance"] == "manifest":
            check(historical[job["run"]]["sha256"] == job["sha256"], job["run"])
    data = indexed.join(reports[["input_sha256"]]).query("cohort=='known'")
    controls = data.pivot(index=["track", "seed"], columns="arm", values="input_sha256")
    check(controls.m1.eq(controls["g1-random"]).sum() == 16, "shared recordings")

    overlap = pd.DataFrame(load(audit.AUDIT / "start_overlap.json"))
    public = overlap[overlap.left == "tas-start"].set_index("track")
    check(len(overlap) == 6 and set(public.index) == set(audit.BENCH), "input comparisons")
    check(overlap.shared_sha256.str.len().eq(64).all() and
          (overlap.left_next_sha256 != overlap.right_next_sha256).all(), "start digests")
    for track, (_, start, target) in evidence.KNOWN.items():
        check((public.loc[track].left_ms, public.loc[track].right_ms) == (start, target), track)
    board = overlap[overlap.left == "leaderboard"].iloc[0]
    check((board.track, board.left_ms, board.right_ms, board.shared_ms) == ("summer-5", 49_815, 49_763, 31_570),
          "Summer 5 overlap")


def verify_reference():
    runs = pd.read_csv(BASE / "runs.csv")
    events = pd.read_csv(audit.AUDIT / "updates.csv")
    check(runs.ticks.sum() == 597_892_898_741 and round(runs.wall_s.sum()/3600, 2) == 376.68, "cost")
    check((runs.ticks/runs.budget_ticks).max() < 1.00843, "tick overrun")
    verify_sources(runs)
    margin = pd.read_csv(audit.AUDIT / "tick_margin.csv")
    changed = margin[margin.final_ms != margin.truncated_ms]
    check(changed.run.tolist() == ["summer-5/phase4/p4b/m1-seed12.json"], "earlier truncation")
    check(int((changed.truncated_ms - changed.final_ms).iloc[0]) == 3, "earlier truncation size")
    # Verify every row of the earlier mechanism-round audit against the independent run export.
    legacy = pd.read_csv(audit.RESEARCH / "mech/eval/audit.csv")
    fresh = runs[runs.cohort.isin(["mechanism", "repeat"])].copy()
    fresh["run"] = fresh.run.str.removeprefix("mech/")
    mix = fresh.merge(legacy, on="run", validate="1:1", suffixes=("", "_earlier"))
    check(len(mix) == 160 and (mix.replay_ms == mix.final_ms).all() and mix.game_verify.eq(1).all(), "legacy")
    for col in ("base_ms", "final_ms", "budget_ticks", "ticks", "passes", "finished", "commit"):
        check((mix[col] == mix[col + "_earlier"]).all(), col)
    scores = load(audit.RESEARCH / "mech/eval/score.json")["laps_ms"]
    for (arm, track), group in fresh[fresh.cohort == "mechanism"].groupby(["arm", "track"]):
        check(list(group.sort_values("seed").final_ms) == scores[arm][track], (arm, track))
    # The target is evaluative only. Never cap larger gains.
    exceed = fresh[fresh.verified_gain_ms > fresh.base_ms - fresh.target_ms]
    check(exceed.run.tolist() == ["bench/desert-1/g1-pulse-seed8.json"], "target")
    c = pd.read_csv(BASE / "comparisons.csv").set_index("comparison")
    for name, wins, ties, med, lo, hi in [
        ("human", 10, 0, 39, 35, 49), ("A2", 7, 13, 0, 0, 6.5),
        ("S1", 17, 7, 8, 0, 14), ("ablation", 17, 7, 5, 0, 18), ("S2", 18, 2, 11, 3, 37),
        ("F1-keymix", 17, 8, 7, 0, 18), ("F2-standard", 19, 1, 27, 4, 39), ("F2-single", 12, 5, 0, 0, 4),
    ]:
        v = c.loc[name]
        check((v.wins, v.ties, v.median_ms, v.ci_lo_ms, v.ci_hi_ms) == (wins, ties, med, lo, hi), name)
    positive = c[(c.cohort == "mechanism") & (c.decision == "pass")]
    check(set(positive.index) == {"F1-keymix", "F2-standard"}, "fresh decisions")
    blocks = pd.read_csv(audit.AUDIT / "seed_blocks.csv").set_index("comparison").loc[positive.index]
    check((blocks.seed_block_p == .0625).all(), "blocks")
    for name, minimum, maximum in [("F1-keymix", 7, 37.4), ("F2-standard", 15, 28.2)]:
        means = blocks.loc[name].filter(like="mean_seed_")
        check((len(means), means.min(), means.max()) == (5, minimum, maximum), name)
    contrasts = pd.read_csv(BASE / "pairs.csv")
    extension = evidence.paired(contrasts.query("comparison=='human' and seed>=8").diff_ms.tolist())
    check(tuple(extension[k] for k in ("wins", "median_ms", "ci_lo_ms", "ci_hi_ms", "declared_p")) ==
          (5, 38, 33, 62, .0625), "additional A0 runs")
    pairs = contrasts.query("comparison=='F2-standard'")
    other = pairs[pairs.track != "summer-5"].diff_ms
    check((len(other), (other > 0).sum(), (other == 0).sum(), other.median()) == (20, 15, 1, 31),
          "leave out Summer 5")
    rest = pairs[pairs.track != "winter-3"].diff_ms
    check((pairs.diff_ms.mean(), rest.mean(), round(evidence.paired(list(rest))["declared_p"], 3))
          == (20.72, 11.50, .113), "leave out Winter 3")
    wall = pd.read_csv(audit.AUDIT / "wall_effects.csv").query("track=='pooled'").set_index("comparison")
    check(tuple(wall.loc["F2-standard", ["wins", "median_ms"]]) == (18, 25), "wall F2")
    check(tuple(wall.loc["F1-keymix", ["wins", "median_ms"]]) == (13, 2), "wall F1")
    return runs, events


def verify_diagnostic(runs, events):
    costs = pd.read_csv(audit.AUDIT / "probe_cost.csv")
    check((costs.profile.nunique(), len(costs), costs.ticks.sum()) == (25, 25, 13_315_534_800), "probe cost")
    c = pd.read_csv(audit.AUDIT / "probe_counts.csv")
    h = c[(c.profile == audit.HUMAN) & (c["mode"] == "open")]
    check((h.changed.sum(), h.finishes.sum(), h.tied.sum(), h.faster.sum()) == (30880, 4179, 2554, 60), "human")
    early = h[h.section <= 5]
    check((early.changed.sum(), early.finishes.sum(), early.tied.sum()) == (16780, 1208, 1208), "early")
    tas = c[c.profile.isin(audit.BENCH) & (c["mode"] == "open")]
    check((tas.changed.sum(), tas.finishes.sum(), tas.tied.sum(), tas.faster.sum()) == (97369, 8978, 4485, 0), "TAS")
    profiles = pd.read_csv(audit.AUDIT / "profiles.csv").set_index("profile")
    vals = profiles.loc[audit.HUMAN].filter(like="h_")
    check((vals.min(), vals.h_5pct_2s, vals.max()) == (6915, 9315, 11615), "sensitivity")
    edits = events[events.run.isin(runs[runs.cohort == "human"].run)].window.dropna()
    check(len(edits) == 167 and (edits < 40500).sum() == 26 and edits.min() > 26441, "edit locations")
    quality = load(audit.AUDIT / "quality.json")
    check((quality["n"], round(quality["rho"], 3), round(quality["p_one_sided"], 3)) == (18, .273, .136), "ranks")
    ranks = pd.read_csv(audit.AUDIT / "ranking.csv").pivot(index="profile", columns="statistic", values="auc")
    check(ranks.survival.count() == 2, "no-event transfers")
    check(tuple(ranks.loc[audit.HUMAN, ["survival", "late", "close"]].round(3)) == (.838, .872, .665), "human AUC")
    check(tuple(ranks.loc["desert-1", ["survival", "late"]].round(3)) == (.790, .828), "Desert AUC")
    true_null = pd.read_csv(audit.AUDIT / "placement.csv").dropna()
    check(len(true_null) == 2 and (true_null.late > true_null.survival).all(), "discrete placement")


def verify_interventions():
    rows = load(audit.AUDIT / "suffix.json")["rows"]
    suffix = pd.DataFrame(rows)
    check(len(rows) == 612, "cuts")
    for cut in ["half", "checkpoint"]:
        controls = suffix[(suffix.id == "base") & (suffix.cut == cut)]
        check(len(controls) == 6 and controls.aligned.eq(controls.base).all(), "alignment control")
        if cut == "checkpoint":
            summer = controls[controls.track == "summer-5"]
            check(summer.prefixSHA256.nunique() == 1 and summer["at"].eq(26441).all(), "shared initial controls")
        targets = suffix[(suffix.id != "base") & (suffix.cut == cut)]
        edited = targets[targets.id.str.contains("/a0-seed", regex=False)]
        forward = targets[~targets.index.isin(edited.index)]
        won = forward[forward.final < forward.base]
        altered = won[won.changed]
        check([len(x) for x in (edited, forward, won, altered)] == [30, 270, 183, 179], "splice population")
        check(altered.prefixSHA256.nunique() == 164, "distinct")
        check(altered.fixed.isna().all() and altered.aligned.count() == 2, "continuation counts")
        check((altered.aligned - altered.base).dropna().min() > 0, "alignment outcomes")
        if cut == "half":
            check(altered[altered.aligned.notna()].prefixSHA256.nunique() == 1, "half duplicate")
            check((altered.aligned - altered.base).dropna().eq(264).all(), "half losses")
            check((edited.final < edited.base).sum() == 13, "fixed editor improvements")
            check((edited.fixed < edited.base).sum() == 3, "A0 control")
        else:
            check(altered.lead.median() == 36, "checkpoint lead")
            ahead = altered[altered.lead > 0]
            check(len(ahead) == 176 and ahead.prefixSHA256.nunique() == 161, "front")
            check(sorted((ahead.aligned - ahead.base).dropna()) == [1069, 1799], "slower finish")
            first = ahead[ahead.id == "mech/bench/summer-5/g1-pulse-tube-seed11.json"].iloc[0]
            check((first.lead, first.base-first.final, first.aligned-first.base) == (59, 30, 1799), "opening example")


def verify_first():
    summary = pd.read_csv(audit.AUDIT / "pass_summary.csv").query("cohort=='mechanism'")
    for method, expected in (("standard", (400, 360, 21)), ("single", (400, 185, 33))):
        d = summary[summary.scheme == method]
        check((d.workers.sum(), d.finishes.sum(), d.improved.sum()) == expected, method)
    b = pd.read_csv(audit.AUDIT / "initial_best.csv").query("cohort=='mechanism'")
    check(b.single.eq(b.multi).all(), "identical first pass")
    actual = pd.read_csv(BASE / "runs.csv").query("cohort=='mechanism'")
    calls = actual.groupby("arm")[["fallback_calls", "score_calls"]].sum()
    check(tuple(calls.loc["g1-pulse-tube"]) == (7_101_306, 12_695_019), "Single fallback calls")
    check(tuple(calls.loc["g1-pulse-ss"]) == (6_319_498, 12_675_669), "Multi fallback calls")
    complete = (100*actual.finished/actual.passes).groupby([actual.track, actual.arm]).median().unstack()
    check((complete["g1-pulse-tube"] < complete["g1-pulse"]).all(), "direction of completion rates")
    paired = pd.read_csv(BASE / "pairs.csv").query("comparison=='single-standard'")
    for track, expected, wins, med in [("winter-5", (79.7, 11.7), 5, 54), ("desert-1", (87.5, 18.5), 0, -38)]:
        check(tuple(complete.loc[track, ["g1-pulse", "g1-pulse-tube"]].round(1)) == expected, track)
        d = paired[paired.track == track].diff_ms
        check(((d > 0).sum(), (d == 0).sum(), d.median()) == (wins, 0, med), track)


def verify_offsets():
    """Independently recount distinct full-grid tests, including every failure."""
    report = load(audit.AUDIT / "offsets.json")
    meta = load(audit.AUDIT / "replay.json")
    check(all(report["config"][k] == meta[k] for k in ("game", "node")), "offset runtime")
    splices = load(audit.AUDIT / "suffix_unpruned.json")["rows"]
    inputs = robust.subset(splices, pd.read_csv(BASE / "runs.csv"))
    cases = inputs.sort_values(["final", "id"]).drop_duplicates("key").set_index("key")
    check(set(cases.index) == {r["key"] for r in report["results"]}, "offset keys")
    outcomes = []
    for r in report["results"]:
        case = cases.loc[r["key"]]
        times = r["times"]
        check(len(times) == 401 and all(t is None or type(t) is int for t in times), "offset ms")
        ticks = sum((case.base + 2000 if t is None else t) - case["at"] for t in times)
        check(ticks == r["ticks"], "offset tick tally")
        best = min((t for t in times if t is not None), default=np.inf)
        outcomes.append([case.search, case.lead > 0, np.isfinite(best), best < case.base, best <= case.final])
    frame = pd.DataFrame(outcomes, columns=["search", "ahead", "finish", "gain", "full"])
    check(len(frame) == 173 and frame.search.eq("forward").sum() == 164, "distinct cases")
    check(frame[frame.search == "forward"].ahead.sum() == 161, "distinct early crossings")
    totals = pd.read_csv(audit.AUDIT / "offset_counts.csv")
    aggregate = totals.query("sample=='all' and unit=='unique' and profile=='all' and radius_ms==200")
    check(aggregate.attempts.sum() == 69_373, "offset attempts")
    for name, pop in frame.groupby("search"):
        row = aggregate[aggregate.search == name].iloc[0]
        check(row.n == len(pop), name)
        check(all(row[k] == pop[k].sum() for k in ("finish", "gain", "full")), name)
    check(frame[frame.search == "base"].full.all(), "base timing controls")
    check(not frame[frame.search != "base"].full.any(), "original gain lost")
    successes = pd.read_csv(audit.AUDIT / "offset_finishes.csv")
    check(len(successes) == 14 and successes.offset_ms.abs().max() == 20, "nested offset sensitivity")
    base = successes[successes.search == "base"]
    fixed = successes[successes.search == "fixed"]
    forward = successes[successes.search == "forward"]
    check(base.profile.nunique() == len(base) == 6 and base.offset_ms.eq(0).all(), "intact starts")
    check(len(fixed) == 5 and fixed[fixed.gain_ms > 0].run.nunique() == 3, "fixed gains")
    check(fixed.absolute_clock.eq(fixed.gain_ms > 0).all(), "fixed clock recovery")
    check(len(forward) == forward.prefix_sha256.nunique() == 3 and forward.lead_ms.gt(0).all(), "three outcomes")
    check(forward.profile.eq("desert-1").all() and forward.gain_ms.gt(0).sum() == 1, "one forward gain")
    win = forward[forward.gain_ms > 0].iloc[0]
    check(win.run == "s2/bench/desert-1/g1-pulse-ss-seed2.json", "recovered case")
    check((win.lead_ms, win.offset_ms, win.original_gain_ms, win.gain_ms) == (91, 20, 91, 29), "retiming")
    check(cases.prefixSHA256.nunique() == 172, "common Summer 5 start prefix")
    print("All 69,373 timing trials on 173 prefix and start combinations accounted for.")
    if (audit.AUDIT / "offset_replay.json").is_file():
        verify_grid_replay(report, cases)


def verify_grid_replay(snapshot, cases):
    direct = load(audit.AUDIT / "offset_replay.json")
    config = direct["config"]
    check(all(config[key] == snapshot["config"][key] for key in ["game", "node", "input", "radius", "slack"]),
          "matching grids")
    sources = {PAPER / "offset-replay-plan.md": config["plan"],
               passes.SCRIPTS / "acg_offset_replay.mjs": config["program"]}
    sources.update({passes.SCRIPTS / (name + ".mjs"): digest for name, digest in config["helpers"].items()})
    for path, digest in sources.items():
        check(hashlib.sha256(path.read_bytes()).hexdigest() == digest, path)
    expected = {r["key"]: r["times"] for r in snapshot["results"]}
    check(len(direct["results"]) == len(expected) == 173, "grid reconstruction")
    for r in direct["results"]:
        check(expected.pop(r["key"]) == r["times"], r["key"])
        limit = cases.loc[r["key"], "base"] + 2000
        check(sum(t or limit for t in r["times"]) == r["ticks"], "full-grid ticks")
    check(not expected, "missing independent outcomes")
    check(sum(r["times"].count(None) for r in direct["results"]) == 69_359, "nonfinishes")
    check(sum(r["ticks"] for r in direct["results"]) == 2_608_940_233, "direct replay total")
    check(sum(r["ticks"] for r in snapshot["results"]) == 1_337_926_222, "snapshot suffix total")
    print("All 69,373 separate replays from the start agree with the snapshot results.")


def verify_matches():
    """Reconcile retrospective checkpoint scoring with the cost and continuation records."""
    report = load(audit.AUDIT / "matches.json")
    config = report["config"]
    grid = load(audit.AUDIT / "offsets.json")
    check(all(config[k] == grid["config"][k] for k in ("input", "game", "node", "slack", "radius")),
          "matching setup")
    sources = {PAPER / "match-plan.md": config["plan"], passes.SCRIPTS / "acg_match.mjs": config["program"],
               audit.AUDIT / "offsets.json": config["grid"]}
    sources.update({passes.SCRIPTS / (name + ".mjs"): digest for name, digest in config["helpers"].items()})
    for path, digest in sources.items():
        check(hashlib.sha256(path.read_bytes()).hexdigest() == digest, path)
    check(config["match"] == {"radius": 2, "headingTolDeg": 30}, "match thresholds")
    check([config["scoring"][k] for k in ("metrePenaltyMs", "speedPenaltyMs", "headingPenaltyMs")]
          == [100, 20, 5], "scoring parameters")
    splices = load(audit.AUDIT / "suffix_unpruned.json")["rows"]
    cases = robust.subset(splices, pd.read_csv(BASE / "runs.csv"))
    times = cases.set_index(["key", "id"]).final
    ticks = cases[cases.search == "base"].base.sum()
    for r in report["rows"]:
        ticks += times.loc[(r["key"], r["run"])]
        if r["single"]:
            ticks += r["finish"] or cases[cases.key == r["key"]].base.iloc[0] + 2000
    check(ticks == report["ticks"] == 12_854_624, "checkpoint score ticks")
    counts = pd.read_csv(audit.AUDIT / "match_counts.csv").query("profile=='all'").set_index("sample")
    check(tuple(counts.loc["intact", ["distinct", "matched", "finishes"]]) == (6, 6, 6), "matched controls")
    check(tuple(counts.loc["ahead", ["outputs", "distinct", "matched", "same_row", "favourable",
                                     "tracking_below", "outside", "finishes"]]) ==
          (176, 161, 161, 161, 157, 99, 0, 0), "matched sample")
    check(tuple(counts.loc["ahead_on_start", ["outputs", "distinct", "grid_finishes", "grid_gains"]]) ==
          (37, 28, 1, 0), "last accepted pass used starting lap")
    costs = pd.read_csv(audit.AUDIT / "match_cases.csv").query("search=='forward' and lead_ms>0")
    check(costs.offset_ms.abs().max() == 1 and costs.same_row.all(), "matched rows")
    check((costs.profile == "desert-1").sum() == 47, "Desert 1 leads")
    base = costs[costs.on_start > 0]
    check((base.best_grid_ms - base.base_ms).dropna().tolist() == [383], "on-start timing result")
    example = next(r for r in report["rows"] if r["run"] == "mech/bench/summer-5/g1-pulse-tube-seed11.json")
    check((round(example["single"]["distance"]*100), 49_763 - example["cost"], round(-example["J"]))
          == (41, 59, 17), "opening example at matched point")
    check(tuple(counts.loc["ahead_one_update", ["outputs", "distinct", "grid_finishes"]]) == (29, 23, 0),
          "one-update subset")
    print("Checkpoint scores, original references and matched continuations checked.")


def verify_reconstruction():
    data = load(audit.AUDIT / "first_replay.json")
    meta = load(audit.AUDIT / "replay.json")
    check(all(data["provenance"][k] == meta[k] for k in ("game", "node")), "initial replay runtime")
    for name, digest in data["provenance"]["hashes"].items():
        path = passes.SPEC if name == passes.SPEC.name else passes.SCRIPTS / name
        check(hashlib.sha256(path.read_bytes()).hexdigest() == digest, path)
    f = pd.DataFrame(data["rows"])
    check(len(f) == 800 and f.finish_ms.count() == 545 and f.verified.eq(True).sum() == 545, "initial sweep totals")
    check((f.finish_ms < f.base_ms).sum() == 54 and f[f.finish_ms.isna()].verified.isna().all(), "improvement tally")
    check(((f["order"] == 1) == (((f.worker + f.seed) % 2 == 0) == (f.scheme == "single"))).all(), "order")
    index = f.pivot(index=["track", "seed", "worker"], columns="scheme", values="order")
    check(len(index) == 400 and (index.single + index.standard).eq(3).all(), "pairing")
    check(f.loc[f.n_changed.eq(0), "first_changed"].eq(-1).all(), "unchanged inputs")
    check(f.loc[f.n_changed.gt(0), "first_changed"].ge(0).all(), "changed inputs")
    check((f.n_changed.dropna() <= f.finish_ms.dropna()).all(), "count of changed keys")
    check(f[f.n_changed.eq(0)].finish_ms.eq(f[f.n_changed.eq(0)].base_ms).all(), "unchanged lap time")
    for name, ticks, ties, identical in [("standard", 6_160_094_186, 111, 108), ("single", 6_023_121_096, 1, 0)]:
        d = f[f.scheme == name]
        check((d.ticks.sum(), d.finish_ms.eq(d.base_ms).sum(), d.n_changed.eq(0).sum()) ==
              (ticks, ties, identical), name + " sweep cost and ties")
    winter = f[(f.scheme == "standard") & (f.track == "winter-5")]
    check((winter.finish_ms.eq(winter.base_ms).sum(), winter.n_changed.eq(0).sum()) == (70, 70), "Winter 5 ties")
    print("400 Standard and Single pairs matched, including all 545 finishes and 54 improved passes.")


def verify_secondary():
    root = audit.RESEARCH / "summer-5"
    s = load(root / "m1sigma/score.json")
    b = load(root / "component-b/seeds2-6/component_b_n10_score.json")
    r = load(root / "phase4/p4b/p4b_score.json")["comparisons"][0]
    e2 = load(root / "e2/e2_score.json")["primary_m1_vs_small"]
    replay = load(audit.AUDIT / "replay.json")
    additional = load(audit.AUDIT / "development.json")
    check((additional["game"], additional["node"], additional["track"]) ==
          (replay["game"], replay["node"], replay["tracks"]["summer-5"]["sha256"]), "development source")
    records = pd.DataFrame(additional["rows"])
    runs = pd.read_csv(BASE / "runs.csv")
    reference = runs.query("cohort=='human' and arm=='m1'").set_index("seed").final_ms
    check(len(records) == records.run.nunique() == 30 and not set(records.run) & set(runs.run), "development runs")
    check((records.ticks.sum(), round(records.wall_s.sum()/3600, 2)) == (90_224_445_234, 37.59), "development cost")
    check((records.replay_ms == records.final_ms).all() and records.game_verify.eq(True).all(), "development replay")
    check(records.budget_ticks.eq(3_000_000_000).all() and records.base_ms.eq(49_815).all(), "development budget")
    check((records.ticks >= records.budget_ticks).all() and records.sha256.str.len().eq(64).all(), "reports")
    check(list(records[records.method == "m1-sigma"].sort_values("seed").profile_ticks) == s["profile_ticks"], "cost")
    for stem, trial, n, wins, med in [
        ("m1-sigma", s["primary"], 10, 2, -8.5), ("m1-pi", r, 5, 0, -9),
        ("m1-b", b["primary_b_vs_m1_n10"], 10, 6, 2.5), ("e2-small", e2, 5, 5, 49),
    ]:
        jobs = records[records.method == stem].sort_values("seed").set_index("seed")
        own = jobs.final_ms
        delta = reference.loc[own.index] - own
        if stem == "e2-small":
            delta = -delta  # This test compares M1 against the retuned replay editor.
        differences = trial["diffs_ms"]
        check(own.index.is_unique and list(delta) == differences, stem)
        check(len(differences) == n and sum(x > 0 for x in differences) == wins, "development comparison")
        check(np.median(differences) == med, "development gain")
        estimate = evidence.paired(list(delta))
        check([estimate["ci_lo_ms"], estimate["ci_hi_ms"]] == trial["ci95_ms"], "development CI")
    check(sum(x["slower_stone_gain_ms"] >= 10 for x in b["stepping_stones"]["per_seed"]) == 1, "archive")
    for folder, expected in [("ranker_v1", 47.3), ("ranker_v1_statefree", 51.5)]:
        value = load(root / "phase4" / folder / "p4a_result.json")
        check(value["segments"] == 1460 and round(value["winner_hit_rate"]*100, 1) == expected, folder)
    cal = [json.loads(s) for s in (audit.AUDIT / "calibration.jsonl").read_text().splitlines()]
    check(len(cal) == 5, "calibration coverage")
    for method, mean in [("pulse", 73), ("solid", 73), ("colored_0.43", 74), ("keymix", 88), ("random", 114)]:
        check(abs(np.mean([x[method]["frames"] for x in cal]) - mean) <= .5, method)


def same(x, y):
    return hashlib.sha256(x.read_bytes()).digest() == hashlib.sha256(y.read_bytes()).digest()


def regenerate(temp, strict, complete):
    # Start with a single 300-row file, independently of any game or search outputs.
    outcome = evidence.tables(evidence.load_runs(BASE / "runs.csv"))
    for name, rows in outcome.items():
        check(evidence.csv_bytes(rows) == (BASE / (name+".csv")).read_bytes(), name)
    print("300 runs, 255 paired contrasts including shared controls, 11 comparisons and two repeat cohorts checked.")
    stage = temp / "summaries"
    audit.analyse(stage)
    f = passes.load_initial()
    passes.describe(f, stage)
    robust.summary(stage)
    if complete:
        for file in ("first_replay.json", "offsets.json", "offset_replay.json", "matches.json"):
            check((audit.AUDIT / file).is_file(), "complete audits require " + file)
    if (audit.AUDIT / "first_replay.json").is_file():
        passes.check_replay(f, stage)
    for path in sorted(stage.glob("*")):
        target = audit.AUDIT / path.name
        check(same(path, target), target)
    print(f"{len(list(stage.iterdir()))} diagnostic summaries regenerated exactly.")
    tables.tables(temp / "tables")
    for path in sorted((temp / "tables").glob("*.tex")):
        check(same(path, PAPER / "tables" / path.name), path.name)
    figures.figures(temp / "figures")
    for path in sorted((temp / "figures").glob("*.pdf")):
        target = PAPER / "figures" / path.name
        if strict:
            check(same(path, target), path.name)
        elif not same(path, target):
            print("PDF byte differences for", path.name, "(check local Matplotlib and font versions).")
    print("All editable tables agree. Two vector figures regenerated.")


def verify(strict=False, complete=False):
    with tempfile.TemporaryDirectory() as folder:
        regenerate(Path(folder), strict, complete)
    verify_diagnostic(*verify_reference())
    verify_interventions()
    verify_first()
    verify_secondary()
    if (audit.AUDIT / "offsets.json").is_file():
        verify_offsets()
    if (audit.AUDIT / "matches.json").is_file():
        verify_matches()
    if (audit.AUDIT / "first_replay.json").is_file():
        verify_reconstruction()
    print("Core search, intervention, probe, calibration and development claims agree with the included evidence.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--strict", action="store_true", help="also require PDF figure byte identity")
    cli.add_argument("--complete", action="store_true", help="require deterministic pass and offset reports")
    args = cli.parse_args()
    verify(args.strict, args.complete)
