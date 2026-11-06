"""E1 scoring rule on deterministic fixtures."""

import importlib.util
import json
from pathlib import Path

import pytest

pytest.importorskip("scipy")
ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("score_e1", ROOT / "tools" / "score_e1.py")
score_e1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score_e1)


def run(frames, trajectory=None, base=None, ok=True):
    return {"base_frames": base, "final_verification": {"replay_frames": frames, "ok": ok},
            "trajectory": trajectory or [{"ticks": 0, "frames": 49815}, {"ticks": 1, "frames": frames}],
            "ticks": 300, "wall_s": 1.0}


def write(directory, m1, m1_tail, polished):
    study = directory / "study"
    e1 = directory / "e1"
    study.mkdir()
    e1.mkdir()
    for i, seed in enumerate(score_e1.SEEDS):
        late = [{"ticks": 0, "frames": 49815}, {"ticks": 100, "frames": m1[i] + m1_tail[i]},
                {"ticks": 2_900_000_000, "frames": m1[i]}]
        (study / f"m1-c128-seed{seed}.json").write_text(json.dumps(run(m1[i], late)))
        (study / f"a0-seed{seed}.json").write_text(json.dumps(run(49780)))
        (e1 / f"e1-polish-seed{seed}.json").write_text(json.dumps(run(polished[i], base=m1[i])))
    return e1, study


def test_frames_at_ignores_later_improvements():
    trajectory = [{"ticks": 0, "frames": 100}, {"ticks": 10, "frames": 90}, {"ticks": 20, "frames": 80}]
    assert score_e1.frames_at(trajectory, 15) == 90
    assert score_e1.frames_at(trajectory, 20) == 80


def test_passes_when_polish_outgains_the_m1_tail(tmp_path):
    m1 = [49745, 49723, 49737, 49730, 49732]
    result = score_e1.score(*write(tmp_path, m1, [6, 0, 0, 0, 0], [49740, 49713, 49727, 49720, 49732]))
    assert result["polish_gain_ms"] == [5, 10, 10, 10, 0]
    assert result["m1_last_0.3e9_gain_ms"] == [6, 0, 0, 0, 0]
    assert result["primary_polish_vs_m1_tail"]["faster"] == 3
    assert result["primary_polish_vs_m1_tail"]["pass"] is False


def test_four_of_five_with_positive_median_passes(tmp_path):
    m1 = [49745, 49723, 49737, 49730, 49732]
    result = score_e1.score(*write(tmp_path, m1, [0, 0, 0, 0, 5], [49735, 49713, 49727, 49720, 49732]))
    assert result["primary_polish_vs_m1_tail"]["faster"] == 4
    assert result["primary_polish_vs_m1_tail"]["pass"] is True


def test_refuses_unverified_or_wrong_base(tmp_path):
    m1 = [49745, 49723, 49737, 49730, 49732]
    e1, study = write(tmp_path, m1, [0] * 5, m1)
    bad = e1 / "e1-polish-seed2.json"
    bad.write_text(json.dumps(run(49740, base=49999)))
    with pytest.raises(ValueError, match="did not start"):
        score_e1.score(e1, study)
    bad.write_text(json.dumps(run(49740, base=49745, ok=False)))
    with pytest.raises(ValueError, match="failed verification"):
        score_e1.score(e1, study)
