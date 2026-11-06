"""Export the Phase 1 line families for Component B's archive (docs/research/component-b.md section 3).

Writes the WR reference line, the per-bin human median offset and each family's k-means centroid, so that
tools/polysim/archive.mjs labels a lap exactly as Phase 1 defined the families. The k-means of
tools/phase1_analysis.py is recomputed (same inputs and random_state) and checked against section_lines.csv.

Usage: .venv/bin/python tools/export_families.py --out runs/research/summer-5/component-b/families.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans

from polybot.research import lines, mechanics

BIN_M = 5.0  # phase1_analysis.BIN_M


def section_profiles(d_bins: np.ndarray, edges: np.ndarray, start: float, end: float) -> dict:
    """Phase 1's section profile: lap offset minus the human median, per bin, with empty bins as zero."""
    lo, hi = int(np.searchsorted(edges, start)), int(np.searchsorted(edges, end)) - 1
    median = np.nanmedian(d_bins[:, lo:hi], 0)
    return {"lo": lo, "hi": hi, "median": median, "profile": np.nan_to_num(d_bins[:, lo:hi] - median)}


def family_labels(profile: np.ndarray, row: pd.Series) -> np.ndarray:
    """Phase 1's clustering of the section, refused if it does not reproduce section_lines.csv."""
    families = int(row["line_families"])
    if families == 1:
        return np.zeros(len(profile), dtype=int)
    labels = KMeans(n_clusters=families, n_init=10, random_state=0).fit_predict(profile)
    for c in range(families):
        if not np.isclose(profile[labels == c].mean(), row[f"family{c}_mean_offset_m"]):
            raise ValueError(f"section {row['section']}: family {c} does not reproduce section_lines.csv")
    return labels


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--states", type=Path, default=Path("runs/research/summer-5/states"))
    parser.add_argument("--phase1", type=Path, default=Path("runs/research/summer-5/phase1"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    runs = mechanics.load_runs(args.states)
    ref = lines.build_reference(mechanics.derive(runs[0])["pos"])
    edges = np.arange(0.0, ref.length, BIN_M)
    per_tick = [np.load(args.phase1 / "per_tick" / f"{run.position:03d}.npz") for run in runs]
    d_bins = np.stack([lines.bin_means(z["d"], z["s"], edges) for z in per_tick])
    table = pd.read_csv(args.phase1 / "section_lines.csv")
    sections = []
    labels = np.zeros((len(runs), len(table)), dtype=int)
    for k, row in table.iterrows():
        part = section_profiles(d_bins, edges, row["s_start"], row["s_end"])
        labels[:, k] = family_labels(part["profile"], row)
        centroids = [part["profile"][labels[:, k] == c].mean(0) for c in range(int(row["line_families"]))]
        nearest = np.argmin([np.sum((part["profile"] - c) ** 2, 1) for c in centroids], 0)
        if not (nearest == labels[:, k]).all():
            raise ValueError(f"section {k + 1}: nearest centroid does not reproduce the k-means labels")
        sections.append({"section": int(row["section"]), "lo": part["lo"], "hi": part["hi"],
                         "centroids": [c.tolist() for c in centroids],
                         "median_d": [None if np.isnan(v) else float(v) for v in part["median"]]})
    out = {"schema": "polybot.line-families.v1", "bin_m": BIN_M, "spacing": float(ref.s[1] - ref.s[0]),
           "bins": len(edges) - 1,
           "reference": {name: getattr(ref, name).ravel().tolist() for name in ("points", "tangent", "left")},
           "s": ref.s.tolist(), "sections": sections, "human_positions": [run.position for run in runs],
           "human_labels": labels.tolist()}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out))
    print(json.dumps({"sections": len(sections), "cells": sum(len(s["centroids"]) for s in sections),
                      "occupied": int(sum(len(set(labels[:, k])) for k in range(len(table))))}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
