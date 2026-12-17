"""Check the reported counts from the December 17 numerical extracts. No game required."""

import csv
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

DATA = Path(__file__).resolve().parent / "data"


def rows(name):
    with (DATA / (name + ".csv")).open(newline="", encoding="utf-8") as source:
        return list(csv.DictReader(source))


def count_signs(values):
    return Counter((v > 0) - (v < 0) for v in values)


def key(row):
    return row["track"], int(row["seed"]), int(row["worker"])


if not __debug__:
    raise RuntimeError("Run Python without -O so checks are enabled.")

pairs = defaultdict(list)
for row in rows("pairs"):
    diff = int(row["reference_ms"]) - int(row["tested_ms"])
    assert diff == int(row["diff_ms"])
    pairs[row["comparison"]].append(diff)
assert len(pairs) == 11 and sum(map(len, pairs.values())) == 255
for row in rows("comparisons"):
    ds = pairs[row["comparison"]]
    assert len(ds) == int(row["n_pairs"])
    assert median(ds) == float(row["median_ms"])
    c = count_signs(ds)
    assert [c[1], c[0], c[-1]] == [int(row[s]) for s in ("wins", "ties", "losses")]
assert median(pairs["F2-standard"]) == 27
assert count_signs(pairs["F2-standard"]) == {1: 19, 0: 1, -1: 5}
print("Original comparisons checked. Multi versus Standard gave 19 wins, one tie and five losses.")

cases = defaultdict(dict)
for row in rows("progress"):
    assert row["arm"] not in cases[row["case"]]
    cases[row["case"]][row["arm"]] = row
assert len(cases) == 167
leaders = []
for group in cases.values():
    assert set(group) == {"own", "matched", "aligned"}
    assert len({(r["start"], r["cut_ms"], r["lead_ms"], r["control"]) for r in group.values()}) == 1
    if group["own"]["control"] == "True":
        assert all(int(r["gain_ms"]) == int(r["next_lead_ms"]) == 0 for r in group.values())
    else:
        assert int(group["own"]["lead_ms"]) > 0 and int(group["own"]["gain_ms"]) > 0
        leaders.append(group)
assert len(leaders) == 161
for arm, ahead, late, missing, finishes in [
    ("own", 160, 1, 0, 161), ("matched", 58, 43, 60, 0), ("aligned", 67, 45, 49, 2)
]:
    sample = [g[arm] for g in leaders]
    leads = [int(r["next_lead_ms"]) for r in sample if r["next_ms"]]
    assert sum(v > 0 for v in leads) == ahead
    assert sum(v <= 0 for v in leads) == late
    assert len(sample) - len(leads) == missing
    assert sum(bool(r["finish_ms"]) for r in sample) == finishes
matched = [g["matched"] for g in leaders]
assert sum(int(r["next_ms"]) == int(r["next_base_ms"]) for r in matched if r["next_ms"]) == 1
for offset, n in [(0, 157), (1000, 150), (3000, 123)]:
    assert sum(float(r[f"gain_{offset}_ms"] or 0) > 0 for r in matched) == n
assert all(int(r["changed_3000"]) > 0 for r in matched)
print("Figure 2 checked. Of 161 single-match branches, 101 reached the next checkpoint, 58 led and none finished.")

passes = rows("development_pairs")
keys = set(map(key, passes))
assert len(passes) == len(keys) == 400 and len({(s, w) for _, s, w in keys}) == 80
for arm, attempts, finishes, gains in [("standard", 400, 360, 21), ("relaxed", 400, 187, 32),
                                      ("single", 400, 185, 33), ("once", 200, 135, 14)]:
    selected = [r for r in passes if arm != "once" or int(r["worker"]) < 8]
    assert len(selected) == attempts and sum(bool(r[arm + "_finish_ms"]) for r in selected) == finishes
    assert sum(int(r[arm + "_gain_ms"]) > 0 for r in selected) == gains
for name in ("split_cases", "timing_cases", "weight_cases"):
    sample = rows(name)
    assert len(sample) == 400 and set(map(key, sample)) == keys
assert Counter(r["at_ms"] for r in rows("split_cases")) == {"0": 375, "1000": 25}
assert Counter(r["at_0.50"] for r in rows("weight_cases")) == {"standard": 382, "relaxed": 11, "other": 7}
assert sum(r["relaxed_changed"] == "True" for r in rows("weight_cases")) == 162
print("First-pass and ranking checks passed on 400 matched opportunities across five tracks.")
