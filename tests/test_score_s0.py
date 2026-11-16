"""S0 scorer (tools/score_s0.py) on deterministic fixtures."""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("score_s0", ROOT / "tools" / "score_s0.py")
s0 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s0)

COLUMNS = ["kind", "mode", "changed", "end", "finished", "delta_ms", "ops"]


def row(kind, mode, finished, delta, changed=1):
    return [kind, mode, changed, 0, finished, delta if finished else None, ""]


def profile(tracker_rows):
    rows = [row("edit", "open", 0, None)] * 9 + [row("edit", "open", 1, 0)]
    rows += [row("edit", "aligned", 0, None)] * 9 + [row("edit", "aligned", 1, 0)]
    rows += tracker_rows + [row("flip", "open", 1, 0, changed=0)]
    return {"columns": COLUMNS, "points": [{"t": 0, "rows": rows}]}


def write(tmp, tracker_rows):
    for lap in s0.LAPS:
        (tmp / f"{lap}.json").write_text(json.dumps(profile(tracker_rows)))


def test_pass_when_tracker_finishes_more_cheaply_and_improves(tmp_path):
    write(tmp_path, [row("edit", "tracker", 1, -3), row("edit", "tracker", 1, 5), row("edit", "tracker", 1, 0)]
          + [row("edit", "tracker", 0, None)] * 7)
    out = s0.score(tmp_path)
    lap = out["laps"][s0.LAPS[0]]
    assert lap["pooled"]["tracker"]["F"] == 0.3 and lap["pooled"]["open"]["F"] == 0.1
    assert lap["pooled"]["tracker"]["I"] == 1 and lap["pooled"]["tracker"]["median_delta_moved_ms"] == 1.0
    assert out["pass"] is True


def test_fail_when_rescues_are_costly(tmp_path):
    write(tmp_path, [row("edit", "tracker", 1, 300), row("edit", "tracker", 1, 400), row("edit", "tracker", 1, -1)]
          + [row("edit", "tracker", 0, None)] * 7)
    out = s0.score(tmp_path)
    assert out["laps"][s0.LAPS[0]]["checks"]["median_cost"] is False and out["pass"] is False


def test_unchanged_rows_are_ignored(tmp_path):
    write(tmp_path, [row("edit", "tracker", 1, 0)] + [row("edit", "tracker", 0, None)] * 9)
    lap = s0.score(tmp_path)["laps"][s0.LAPS[0]]
    assert lap["pooled"]["open"]["n"] == 10 and lap["pooled"]["tracker"]["median_delta_moved_ms"] is None
