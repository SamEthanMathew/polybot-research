"""Layout and denominator checks for synthetic inputs only. No figure is saved on disk."""

import importlib
import sys
from copy import deepcopy
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
try:
    plots = importlib.import_module("acg_penalty_figures")
finally:
    sys.path.pop(0)


def test_all_pairs_visible_even_at_zero_and_all_labels_fit():
    t = plots.study.stats.TRACKS
    for sample in (np.zeros((11, 5), int), np.arange(55).reshape(11, 5) * 3 - 57):
        summary = plots.study.stats.transfer_stats(dict(zip(t, sample.tolist(), strict=True)))
        with plots.mpl.rc_context(plots.original.MPL):
            fig = plots.transfer_figure(summary)
            pairs, means = fig.axes[0].collections
            px, py = pairs.get_offsets().T
            mx, my = means.get_offsets().T
            assert len(px) == len(set(px)) == 55 and len(mx) == 12
            assert not set(px) & set(mx)
            np.testing.assert_array_equal(py, sample.ravel())
            np.testing.assert_array_equal(my, np.r_[sample.mean(axis=1), sample.mean()])
            assert plots.pdf(fig).startswith(b"%PDF")
        summary["tracks"][t[0]]["mean_ms"] += 1
        with pytest.raises(AssertionError):
            plots.paired(summary)


def test_missed_rows_stay_in_horizon_plot():
    item = dict(outputs=183, matches=100, misses=83)
    for method in ("matched", "aligned", "clock"):
        item[method] = dict(gains=52, finishes=92, attempts=100 if method == "matched" else 183, gain_fraction=52 / 183)
    summaries = {
        "forward": {str(h): {"all": deepcopy(item)} for h in plots.CUTS},
        "intact": {str(h): {"all": {"matched": {"finishes": 6}}} for h in plots.CUTS},
    }
    with plots.mpl.rc_context(plots.original.MPL):
        graph = plots.horizon_figure(summaries)
        for panel, n in zip(graph.axes, (92, 52), strict=True):
            for line in panel.lines:
                np.testing.assert_array_equal(line.get_xdata(), np.array(plots.CUTS) / 1000)
                np.testing.assert_allclose(line.get_ydata(), [100 * n / 183] * 12)
        assert plots.pdf(graph).startswith(b"%PDF")
    summaries["forward"]["1000"]["all"]["matched"]["gain_fraction"] = 52 / 100
    with pytest.raises(AssertionError):
        plots.curves(summaries)
