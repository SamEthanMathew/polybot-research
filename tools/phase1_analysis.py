"""Phase 1 analysis: mechanics events, splits, time-loss map and line choice for all recorded laps.

Reads per-tick states from tools/polysim/record_states.mjs and writes, under --out:
  events.csv            every mechanic event for every run (turns, drifts, air, landings, presses, ...)
  per_tick/NNN.npz      derived per-tick quantities and track coordinates per run
  checkpoints.csv       checkpoint split times per run, sum of best
  bins.csv              per 5 m bin: time stats across runs, line spread, line-choice statistics
  deviations.csv        sustained departures from the median line and their time effect
  section_lines.csv     line clusters per checkpoint section and their times
  event_slots.csv       recurring events (same track location across runs) vs downstream time
  run_summary.csv       per-run totals (air time, drift time, presses, overlaps, contacts, ...)
  summary.json          headline numbers
  plots/*.png
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

from polybot.research import lines, mechanics

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

BIN_M = 5.0
DOWNSTREAM_M = 100.0


def slot_events(events: pd.DataFrame, kind: str, eps_m: float = 15.0) -> pd.DataFrame:
    """Group events of one type that happen at the same track location across runs."""
    sub = events[events["type"] == kind].sort_values("s_start").copy()
    if sub.empty:
        return sub
    slot = np.cumsum(np.concatenate([[0], np.diff(sub["s_start"].to_numpy()) > eps_m]))
    sub["slot"] = slot
    return sub


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--states", type=Path, default=Path("runs/research/summer-5/states"))
    parser.add_argument("--out", type=Path, default=Path("runs/research/summer-5/phase1"))
    args = parser.parse_args()
    out = args.out
    (out / "plots").mkdir(parents=True, exist_ok=True)
    (out / "per_tick").mkdir(exist_ok=True)

    runs = mechanics.load_runs(args.states)
    derived = [mechanics.derive(run) for run in runs]
    ref = lines.build_reference(derived[0]["pos"])
    derived[0]["s_ref"] = lines.project(ref, derived[0]["pos"])["s_mono"]
    edges = np.arange(0.0, ref.length, BIN_M)
    centres = edges[:-1] + BIN_M / 2
    n_runs, n_bins = len(runs), len(edges) - 1
    lap_times = np.array([run.frames / 1000 for run in runs])

    events, checkpoints, summaries = [], [], []
    edge_t = np.full((n_runs, len(edges)), np.nan)
    feats = {
        name: np.full((n_runs, n_bins), np.nan)
        for name in ("d", "h", "speed", "slip", "slide", "airborne", "steer", "up_down", "brake")
    }
    for r, (run, d) in enumerate(zip(runs, derived, strict=True)):
        proj = lines.project(ref, d["pos"])
        d["s"], d["d"], d["h"] = proj["s_mono"], proj["d"], proj["h"]
        edge_t[r] = lines.time_at(proj["s_mono"], d["t"], edges)
        keys = d["keys"]
        for name, values in (
            ("d", d["d"]),
            ("h", d["h"]),
            ("speed", d["speed"] * 3.6),
            ("slip", np.abs(d["slip_deg"])),
            ("slide", d["slide_mean"]),
            ("airborne", d["airborne"].astype(float)),
            ("steer", (keys["left"].astype(float) - keys["right"].astype(float))),
            ("up_down", (keys["up"] & keys["down"]).astype(float)),
            ("brake", (keys["down"] & ~keys["up"]).astype(float)),
        ):
            feats[name][r] = lines.bin_means(values, d["s"], edges)
        run_events = mechanics.all_events(d, d["s"])
        for a, b in mechanics.segments(proj["off_route"], min_len=50, merge_gap=50):
            s0, s1 = d["s"][a], d["s"][b - 1]
            wr_span = float(
                np.interp(s1, derived[0]["s_ref"], derived[0]["t"])
                - np.interp(s0, derived[0]["s_ref"], derived[0]["t"])
            )
            run_events.append(
                {
                    "type": "off_route",
                    "t_start": float(d["t"][a]),
                    "t_end": float(d["t"][b - 1]),
                    "duration_ms": int(b - a),
                    "s_start": float(s0),
                    "s_end": float(s1),
                    "max_abs_d_m": float(np.max(np.abs(d["d"][a:b]))),
                    "side": "left" if np.mean(d["d"][a:b]) > 0 else "right",
                    "airborne_frac": float(d["airborne"][a:b].mean()),
                    "time_vs_wr_same_progress_s": float((d["t"][b - 1] - d["t"][a]) - wr_span),
                }
            )
        for event in run_events:
            event["position"] = run.position
            if isinstance(event.get("wheel_contact_frac"), dict):
                event["wheel_contact_frac"] = json.dumps(event["wheel_contact_frac"])
        events.extend(run_events)
        for cp in mechanics.checkpoints(d):
            checkpoints.append({"position": run.position, **cp})
        np.savez_compressed(
            out / "per_tick" / f"{run.position:03d}.npz",
            **{
                k: d[k]
                for k in (
                    "t",
                    "s",
                    "d",
                    "h",
                    "speed",
                    "v_fwd",
                    "v_left",
                    "v_up",
                    "a_long",
                    "a_lat",
                    "a_vert",
                    "heading",
                    "pitch",
                    "roll",
                    "yaw_rate",
                    "pitch_rate",
                    "roll_rate",
                    "slip_deg",
                    "slide_mean",
                    "slide_front",
                    "slide_rear",
                    "n_contact",
                    "susp_mean",
                    "steering",
                    "energy",
                )
            },
            keys=np.stack([keys[k] for k in mechanics.KEYS], axis=1),
        )
        air = d["airborne"]
        summaries.append(
            {
                "position": run.position,
                "lap_s": run.frames / 1000,
                "max_abs_d_m": float(np.max(np.abs(d["d"]))),
                "air_ms": int(air.sum()),
                "partial_contact_ms": int(((d["n_contact"] > 0) & (d["n_contact"] < 4)).sum()),
                "drift_ms": int(sum(e["duration_ms"] for e in run_events if e["type"] == "drift")),
                "sliding_ms(slide>0.25)": int((d["slide_mean"] > 0.25).sum()),
                "up_down_ms": int((keys["up"] & keys["down"]).sum()),
                "up_down_airborne_ms": int((keys["up"] & keys["down"] & air).sum()),
                "brake_ground_ms": int((keys["down"] & ~keys["up"] & ~air).sum()),
                "coast_ms": int((~keys["up"] & ~keys["down"]).sum()),
                "steer_ms": int((keys["left"] | keys["right"]).sum()),
                "steer_presses": sum(1 for e in run_events if e["type"] in ("press_left", "press_right")),
                "turn_episodes": sum(1 for e in run_events if e["type"] == "turn"),
                "air_episodes": sum(1 for e in run_events if e["type"] == "air"),
                "contact_impacts": sum(1 for e in run_events if e["type"] == "impact" and e["kind"] == "contact"),
                "off_route_ms": int(proj["off_route"].sum()),
                "mean_speed_kmh": float(d["speed"].mean() * 3.6),
                "max_speed_kmh": float(d["speed"].max() * 3.6),
            }
        )

    ev = pd.DataFrame(events)
    ev.to_csv(out / "events.csv", index=False)
    runs_df = pd.DataFrame(summaries)
    runs_df.to_csv(out / "run_summary.csv", index=False)

    # Checkpoint splits and sum of best.
    cp = pd.DataFrame(checkpoints)
    cp_wide = cp.pivot(index="position", columns="index", values="t").sort_index()
    cp_wide[len(cp_wide.columns) + 1] = lap_times  # finish
    boundaries = np.column_stack([np.zeros(len(cp_wide)), cp_wide.to_numpy()])
    splits = np.diff(boundaries, axis=1)
    split_df = pd.DataFrame(splits, index=cp_wide.index, columns=[f"split_{i + 1}" for i in range(splits.shape[1])])
    split_df.to_csv(out / "checkpoints.csv")
    sum_of_best = float(splits.min(axis=0).sum())
    split_corr = [float(stats.spearmanr(splits[:, k], lap_times)[0]) for k in range(splits.shape[1])]

    # Per-bin time statistics and line choice.
    bin_time = np.diff(edge_t, axis=1)
    down_bins = int(DOWNSTREAM_M / BIN_M)
    downstream = np.full((n_runs, n_bins), np.nan)
    for b in range(n_bins):
        stop = min(b + down_bins, n_bins)
        downstream[:, b] = edge_t[:, stop] - edge_t[:, b]
    pace_elsewhere = lap_times[:, None] - downstream
    choice_d = lines.line_choice(feats["d"], downstream, feats["speed"], pace_elsewhere)
    choice_h = lines.line_choice(feats["h"], downstream, feats["speed"], pace_elsewhere)
    choice_d_raw = lines.line_choice(feats["d"], downstream, feats["speed"])
    bins_df = pd.DataFrame(
        {
            "s_start": edges[:-1],
            "s_centre": centres,
            "wr_time_s": bin_time[0],
            "best_time_s": np.nanmin(bin_time, 0),
            "median_time_s": np.nanmedian(bin_time, 0),
            "spread_iqr_s": np.nanpercentile(bin_time, 75, 0) - np.nanpercentile(bin_time, 25, 0),
            "wr_loss_vs_best_s": bin_time[0] - np.nanmin(bin_time, 0),
            "d_median_m": np.nanmedian(feats["d"], 0),
            "d_iqr_m": np.nanpercentile(feats["d"], 75, 0) - np.nanpercentile(feats["d"], 25, 0),
            "speed_median_kmh": np.nanmedian(feats["speed"], 0),
            "airborne_frac": np.nanmean(feats["airborne"], 0),
            "slide_median": np.nanmedian(feats["slide"], 0),
            "slip_median_deg": np.nanmedian(feats["slip"], 0),
            "up_down_frac": np.nanmean(feats["up_down"], 0),
            "brake_frac": np.nanmean(feats["brake"], 0),
            "line_rho_speed_only": choice_d_raw["rho"],
            "line_q_speed_only": choice_d_raw["q"],
            "line_rho": choice_d["rho"],
            "line_p": choice_d["p"],
            "line_q": choice_d["q"],
            "line_slope_s_per_m": choice_d["slope_s_per_m"],
            "height_rho": choice_h["rho"],
            "height_q": choice_h["q"],
            "time_vs_lap_rho": [
                stats.spearmanr(bin_time[:, b], lap_times)[0] if np.isfinite(bin_time[:, b]).all() else np.nan
                for b in range(n_bins)
            ],
        }
    )
    bins_df.to_csv(out / "bins.csv", index=False)

    # Calibration: permute which run each line belongs to; significant bins should vanish.
    rng = np.random.default_rng(0)
    null_counts = [
        int(
            np.nansum(
                lines.line_choice(feats["d"][rng.permutation(n_runs)], downstream, feats["speed"], pace_elsewhere)["q"]
                < 0.1
            )
        )
        for _ in range(10)
    ]
    # Merge contiguous significant bins into regions (bins overlap through the downstream window).
    region_rows = []
    sig = choice_d["q"] < 0.1
    b = 0
    while b < n_bins:
        if sig[b]:
            e = b
            while e < n_bins and sig[e]:
                e += 1
            region_rows.append(
                {
                    "s_start": float(edges[b]),
                    "s_end": float(edges[e]),
                    "bins": e - b,
                    "median_partial_rho": float(np.nanmedian(choice_d["rho"][b:e])),
                    "median_slope_s_per_m": float(np.nanmedian(choice_d["slope_s_per_m"][b:e])),
                    "faster_side": "left" if np.nanmedian(choice_d["rho"][b:e]) < 0 else "right",
                    "d_iqr_m": float(np.nanmedian(bins_df["d_iqr_m"].to_numpy()[b:e])),
                    "airborne_frac": float(np.nanmean(bins_df["airborne_frac"].to_numpy()[b:e])),
                    "wr_d_minus_median_m": float(
                        np.nanmedian(feats["d"][0, b:e] - np.nanmedian(feats["d"][:, b:e], 0))
                    ),
                }
            )
            b = e
        else:
            b += 1
    pd.DataFrame(region_rows).to_csv(out / "line_regions.csv", index=False)
    bin_sum_of_best = float(np.nansum(np.nanmin(bin_time, 0)))

    # Sustained line deviations and their effect.
    dev = pd.DataFrame(lines.deviations(feats["d"], edge_t, follow_bins=down_bins))
    if not dev.empty:
        dev["position"] = [runs[i].position for i in dev["run_index"]]
        dev["s_start"] = edges[dev["bin_start"]]
        dev["s_end"] = edges[dev["bin_end"]]
        dev.sort_values("time_gain_s", ascending=False).to_csv(out / "deviations.csv", index=False)

    # Distinct line families per checkpoint section.
    s_cp = []
    for k in range(1, int(cp["index"].max()) + 1):
        times = cp[(cp["position"] == runs[0].position) & (cp["index"] == k)]["t"].to_numpy()
        s_cp.append(float(np.interp(times[0], derived[0]["t"], derived[0]["s"])))
    section_bounds = [0.0, *s_cp, ref.length]
    section_rows = []
    for k in range(len(section_bounds) - 1):
        lo, hi = np.searchsorted(edges, section_bounds[k]), np.searchsorted(edges, section_bounds[k + 1]) - 1
        if hi - lo < 4:
            continue
        profile = np.nan_to_num(feats["d"][:, lo:hi] - np.nanmedian(feats["d"][:, lo:hi], 0))
        sec_time = edge_t[:, hi] - edge_t[:, lo]
        best = {"k": 1, "silhouette": np.nan, "labels": np.zeros(n_runs, dtype=int)}
        for k_clusters in (2, 3):
            labels = KMeans(n_clusters=k_clusters, n_init=10, random_state=0).fit_predict(profile)
            if len(set(labels)) < 2 or min(np.bincount(labels)) < 3:
                continue
            sil = silhouette_score(profile, labels)
            if not np.isfinite(best["silhouette"]) or sil > best["silhouette"]:
                best = {"k": k_clusters, "silhouette": float(sil), "labels": labels}
        row = {
            "section": k + 1,
            "s_start": section_bounds[k],
            "s_end": section_bounds[k + 1],
            "line_families": best["k"],
            "silhouette": best["silhouette"],
            "time_median_s": float(np.nanmedian(sec_time)),
            "time_iqr_s": float(stats.iqr(sec_time, nan_policy="omit")),
        }
        if best["k"] > 1:
            for c in range(best["k"]):
                members = best["labels"] == c
                row[f"family{c}_n"] = int(members.sum())
                row[f"family{c}_median_time_s"] = float(np.nanmedian(sec_time[members]))
                row[f"family{c}_mean_offset_m"] = float(np.mean(profile[members]))
                row[f"family{c}_includes_wr"] = bool(members[0])
            groups = [sec_time[best["labels"] == c] for c in range(best["k"])]
            row["kruskal_p"] = float(stats.kruskal(*groups).pvalue)
        section_rows.append(row)
    pd.DataFrame(section_rows).to_csv(out / "section_lines.csv", index=False)

    # Recurring events at the same location: features vs downstream time.
    slot_rows = []
    for kind, feature_names in (
        (
            "air",
            [
                "duration_ms",
                "takeoff_pitch_deg",
                "landing_pitch_deg",
                "pitch_change_deg",
                "landing_efficiency",
                "up_down_ms",
                "up_ms",
                "down_ms",
                "speed_start_kmh",
                "speed_after_land_kmh",
            ],
        ),
        (
            "turn",
            ["duration_ms", "taps", "continuity", "mean_tap_ms", "max_slip_deg", "speed_min_kmh", "speed_end_kmh"],
        ),
        ("drift", ["duration_ms", "max_slip_deg", "mean_slide", "speed_loss_kmh"]),
        ("brake", ["duration_ms", "speed_change_kmh"]),
    ):
        slotted = slot_events(ev, kind)
        if slotted.empty:
            continue
        for slot, group in slotted.groupby("slot"):
            first = group.groupby("position").first().reset_index()
            if len(first) < 10:
                continue
            s0 = float(first["s_start"].median())
            b0 = int(np.clip(np.searchsorted(edges, s0) - 1, 0, n_bins - 1))
            b1 = int(min(b0 + 2 * down_bins, n_bins))
            down = {runs[i].position: edge_t[i, b1] - edge_t[i, b0] for i in range(n_runs)}
            y = first["position"].map(down).to_numpy()
            lap = first["position"].map({run.position: run.frames / 1000 for run in runs}).to_numpy()
            row = {
                "type": kind,
                "slot": int(slot),
                "s_median": s0,
                "runs_with_event": len(first),
                "direction": (
                    first["direction"].dropna().mode().iat[0]
                    if "direction" in first and first["direction"].notna().any()
                    else ""
                ),
            }
            for name in feature_names:
                x = first[name].to_numpy(dtype=float)
                ok = np.isfinite(x) & np.isfinite(y)
                row[f"{name}_median"] = float(np.nanmedian(x))
                if ok.sum() >= 10 and np.std(x[ok]) > 0:
                    row[f"{name}_rho_downstream"] = float(stats.spearmanr(x[ok], y[ok])[0])
                    row[f"{name}_rho_lap"] = float(stats.spearmanr(x[ok], lap[ok])[0])
            slot_rows.append(row)
    pd.DataFrame(slot_rows).to_csv(out / "event_slots.csv", index=False)

    summary = {
        "runs": n_runs,
        "reference": "world-record path",
        "reference_length_m": ref.length,
        "bin_m": BIN_M,
        "lap_time_wr_s": float(lap_times[0]),
        "lap_time_50th_s": float(lap_times[-1]),
        "checkpoint_sections": int(splits.shape[1]),
        "sum_of_best_checkpoint_splits_s": sum_of_best,
        "gain_vs_wr_checkpoint_sob_s": float(lap_times[0] - sum_of_best),
        "sum_of_best_5m_bins_s": bin_sum_of_best,
        "gain_vs_wr_bin_sob_s": float(lap_times[0] - bin_sum_of_best),
        "split_vs_lap_spearman": split_corr,
        "wr_best_split_count": int((splits[0] == splits.min(axis=0)).sum()),
        "line_choice_bins_q_lt_0.1": int(np.nansum(choice_d["q"] < 0.1)),
        "line_choice_bins_q_lt_0.1_speed_control_only": int(np.nansum(choice_d_raw["q"] < 0.1)),
        "line_choice_null_bins_q_lt_0.1_10_permutations": null_counts,
        "line_choice_regions": len(region_rows),
        "height_choice_bins_q_lt_0.1": int(np.nansum(choice_h["q"] < 0.1)),
        "max_abs_d_over_runs_m": float(runs_df["max_abs_d_m"].max()),
        "events_total": len(ev),
        "events_by_type": ev["type"].value_counts().to_dict(),
        "deviations": int(len(dev)),
        "deviations_net_positive": int((dev["time_gain_s"] > 0).sum()) if not dev.empty else 0,
        "run_level_spearman_vs_lap": {
            col: float(stats.spearmanr(runs_df[col], runs_df["lap_s"])[0])
            for col in runs_df.columns
            if col not in ("position", "lap_s")
        },
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Plots.
    fig, ax = plt.subplots(3, 1, figsize=(13, 9), sharex=True)
    ax[0].fill_between(
        centres,
        np.nanpercentile(feats["d"], 10, 0),
        np.nanpercentile(feats["d"], 90, 0),
        alpha=0.3,
        label="10–90% of top 50",
    )
    ax[0].plot(centres, feats["d"][0], lw=0.8, label="WR")
    ax[0].set_ylabel("lateral offset d (m)")
    ax[0].legend(loc="upper right")
    ax[1].plot(centres, bins_df["spread_iqr_s"] * 1000, lw=0.8)
    ax[1].set_ylabel("time IQR per 5 m (ms)")
    cum = np.nancumsum(bin_time - np.nanmedian(bin_time, 0), axis=1)
    for r in range(min(10, n_runs)):
        ax[2].plot(centres, cum[r], lw=0.8, label=f"#{runs[r].position}")
    ax[2].set_ylabel("cumulative Δt vs median (s)")
    ax[2].set_xlabel("progress s (m)")
    ax[2].legend(ncol=5, fontsize=7)
    for s_c in s_cp:
        for a in ax:
            a.axvline(s_c, color="k", lw=0.4, alpha=0.5)
    fig.tight_layout()
    fig.savefig(out / "plots" / "lines_timeloss.png", dpi=130)
    fig, ax = plt.subplots(4, 1, figsize=(13, 9), sharex=True)
    d0 = derived[0]
    ax[0].plot(d0["s"], d0["speed"] * 3.6, lw=0.6)
    ax[0].set_ylabel("WR speed (km/h)")
    ax[1].plot(d0["s"], np.degrees(d0["pitch"]), lw=0.6, label="pitch")
    ax[1].plot(d0["s"], d0["slip_deg"], lw=0.6, label="slip")
    ax[1].legend()
    ax[1].set_ylabel("deg")
    ax[2].plot(centres, bins_df["airborne_frac"], lw=0.6, label="airborne")
    ax[2].plot(centres, bins_df["up_down_frac"], lw=0.6, label="up+down")
    ax[2].plot(centres, bins_df["brake_frac"], lw=0.6, label="brake")
    ax[2].legend()
    ax[2].set_ylabel("fraction of runs")
    ax[3].plot(centres, bins_df["slide_median"], lw=0.6)
    ax[3].set_ylabel("median tyre slide")
    ax[3].set_xlabel("progress s (m)")
    fig.tight_layout()
    fig.savefig(out / "plots" / "mechanics_profile.png", dpi=130)
    print(
        json.dumps(
            {k: v for k, v in summary.items() if k not in ("run_level_spearman_vs_lap", "split_vs_lap_spearman")},
            indent=1,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
