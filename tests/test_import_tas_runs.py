"""polytrack-tas importer (tools/import_tas_runs.py) on synthetic run files."""

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("import_tas_runs", ROOT / "tools" / "import_tas_runs.py")
tas = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tas)


def write(d: Path, frames: int, date: str, track: str = "summer5", recording: str = "eNoXYZ") -> None:
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{frames}-x.json").write_text(json.dumps({"track": track, "frames": frames, "recording": recording,
                                                    "author": "a", "date": date, "tool": "t"}))


def test_track_names_map_to_ours():
    assert tas.track_name("summer5") == "summer-5"
    assert tas.track_name("desert12") == "desert-12"
    with pytest.raises(ValueError):
        tas.track_name("custom")


def test_entries_are_sorted_fastest_first_with_positions(tmp_path):
    d = tmp_path / "summer5"
    write(d, 49763, "2026-10-25")
    write(d, 49577, "2026-10-26")
    doc = tas.convert(d, "abc")
    assert doc["track_name"] == "summer-5" and doc["source_commit"] == "abc" and doc["licence"] == "MIT"
    assert [(e["position"], e["frames"]) for e in doc["entries"]] == [(1, 49577), (2, 49763)]


def test_malformed_or_misfiled_runs_are_refused(tmp_path):
    write(tmp_path / "summer5", 49577, "d", recording="xyz")
    with pytest.raises(ValueError):
        tas.convert(tmp_path / "summer5", None)
    write(tmp_path / "summer1", 22010, "d", track="summer5")
    with pytest.raises(ValueError):
        tas.convert(tmp_path / "summer1", None)
