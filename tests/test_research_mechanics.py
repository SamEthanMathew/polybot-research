from __future__ import annotations

import numpy as np

from polybot.research import lines, mechanics


def test_segments_merge_and_min_length() -> None:
    mask = np.array([0, 1, 1, 0, 1, 0, 0, 0, 1, 1, 1], dtype=bool)
    assert mechanics.segments(mask) == [(1, 3), (4, 5), (8, 11)]
    assert mechanics.segments(mask, merge_gap=1) == [(1, 5), (8, 11)]
    assert mechanics.segments(mask, min_len=3) == [(8, 11)]


def test_projection_does_not_jump_to_nearby_later_track() -> None:
    # A loop whose end passes 3 m from its start: a nearest-point projection would
    # jump to the end of the lap at the start; the windowed projection must not.
    angle = np.linspace(0, 1.9 * np.pi, 4000)
    path = np.stack([100 * np.cos(angle), np.zeros_like(angle), 100 * np.sin(angle)], axis=1)
    ref = lines.build_reference(path)
    run = path + np.array([0.0, 0.0, 0.5])
    progress = lines.project(ref, run)["s_mono"]
    assert np.max(np.diff(progress)) < 1.0
    assert abs(progress[-1] - ref.length) < 2.0


def test_lateral_sign_is_left_positive() -> None:
    path = np.stack([np.zeros(200), np.zeros(200), np.linspace(0, 100, 200)], axis=1)  # heading +z
    ref = lines.build_reference(path)
    left_of_path = path + np.array([2.0, 0.0, 0.0])  # car-left is +x when heading +z
    assert np.allclose(lines.project(ref, left_of_path)["d"][10:-10], 2.0, atol=1e-6)


def test_benjamini_hochberg_matches_definition() -> None:
    q = lines.benjamini_hochberg(np.array([0.01, 0.04, 0.03, np.nan, 0.5]))
    assert np.allclose(q[[0, 1, 2, 4]], [0.04, 0.0533333, 0.0533333, 0.5], atol=1e-6)
    assert np.isnan(q[3])


def test_line_choice_detects_planted_effect_but_not_noise() -> None:
    rng = np.random.default_rng(1)
    runs, bins = 50, 40
    offset = rng.normal(size=(runs, bins))
    speed = rng.normal(size=(runs, bins))
    pace = rng.normal(size=(runs, bins))
    downstream = 0.5 * pace + 0.1 * rng.normal(size=(runs, bins))
    downstream[:, :10] -= 0.3 * offset[:, :10]  # further left is faster in the first 10 bins
    result = lines.line_choice(offset, downstream, speed, pace)
    assert np.all(result["q"][:10] < 0.01)
    assert np.mean(result["q"][10:] < 0.1) < 0.2
