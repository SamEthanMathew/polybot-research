"""Audit the two prospective panels and regenerate reduced analyses without the game.

Run this script with --write to regenerate derived results or without arguments to
verify the archived files byte by byte. --dev-only is for the first-stage check.
"""

import argparse
import csv
import hashlib
import io
import json
import re
import statistics as st
from collections import Counter
from itertools import product, zip_longest
from pathlib import Path

if __package__:
    from . import acg_penalty_stats as stats
else:
    import acg_penalty_stats as stats

if not __debug__:
    raise RuntimeError("Run without -O to retain validation checks")

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results/research"
OUT = RES / "acg-extension"
PAPER = ROOT / "docs/paper/acg2027/extension"
AUDIT = RES / "acg-audit"
DEV = ["summer-5", "winter-3", "winter-5", "desert-1", "summer-7"]
SEEDS = range(7, 12)
ARMS = ["standard", "relaxed"]
ID = ["track", "seed", "worker"]
PLAN = "554a62fef53f483684c53ec2e7cd47e2b59416669014dabb19b3ba5c41760fa9"
ARCHIVE = "c0467a57c00bbde5d0b5a5941e48c9b3660b081165afbbda31cf68b3ada0c69b"
ENGINE = "645657538114a8753e6d34af70b2fd36f6a55bbfd2b8d885e961cb27a98905b7"
SHADOW = dict(single=2, drop_distance=3, drop_heading=4)


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def valid_hash(text):
    return bool(text and re.fullmatch("[0-9a-f]{64}", text))


def check_provenance(prov, frozen):
    assert sha(PAPER / "protocol.md") == prov["plan_sha256"] == frozen["protocol_sha256"] == PLAN
    assert sha(AUDIT / "replay.json") == prov["engine_manifest_sha256"] == ENGINE
    assert sha(AUDIT / "first_replay.json") == ARCHIVE
    assert prov["manifest_sha256"] == frozen["manifest_sha256"]
    assert valid_hash(frozen["manifest_sha256"])
    assert prov["node"] == read(AUDIT / "replay.json")["node"]
    # The archive omits unrelated helper scripts covered by the private manifest.
    core = [
        "acg_penalty",
        "edits",
        "mechanism",
        "polysim",
        "provenance",
        "pulse",
        "repair",
        "safeset",
        "search_g1",
        "transcript",
    ]
    required = {"tools/polysim/" + name + ".mjs" for name in core} | {"tools/acg_penalty_runs.py"}
    if "nominal" in frozen:
        required |= {
            "tools/polysim/acg_transfer.mjs",
            "tools/acg_transfer_runs.py",
            "results/research/acg-extension/gate.json",
        }
    assert required <= prov["hashes"].keys()
    for name, expected in prov["hashes"].items():
        path = ROOT / name
        assert path.resolve().is_relative_to(ROOT)
        if name in required or path.exists():
            assert sha(path) == expected, name


def gain(row):
    return 0 if row["finish_ms"] is None else max(0, row["base_ms"] - row["finish_ms"])


def outcome(row):
    return tuple(row[k] for k in ("finish_ms", "verified", "first_changed", "n_changed", "ticks"))


def counts(differences):
    return {
        "wins": sum(d > 0 for d in differences),
        "ties": differences.count(0),
        "losses": sum(d < 0 for d in differences),
        "sum_ms": sum(differences),
        "median_ms": st.median(differences) if differences else None,
    }


def verify_decisions(r):
    path = r["decisions"]
    assert 1 <= len(path) <= (r["base_ms"] + 1299) // 1000
    previous = 0
    for j, d in enumerate(path):
        assert d["s"] == 1000 * j and d["draws"] > previous and 0 <= d["gated"] <= 129
        previous = d["draws"]
        assert len(d["choices"]) == len(d["winners"]) == 5
        for c, w in zip(d["choices"], d["winners"], strict=True):
            assert -1 <= c <= w < 129 and (w < 0) == (c < 0)
        if -1 in d["choices"]:
            assert d["choices"] == [-1] * 5 and j == len(path) - 1 and r["finish_ms"] is None
        assert len(set(d["choices"])) <= len(set(d["winners"]))
        for i, w in enumerate(d["winners"]):
            assert d["choices"][i] == d["choices"][d["winners"].index(w)]
        if d["choices"][0] != d["choices"][1]:
            assert d["gated"] > 0
    first = next((d["s"] for d in path if d["choices"][0] != d["choices"][1]), None)
    assert first == r["first_split"]
    assert valid_hash(r["prefix_sha256"]) and valid_hash(r["path_sha256"])
    if first is None:
        assert r["prefix_sha256"] == r["path_sha256"]
    if r["finish_ms"] is not None:
        assert path[-1]["s"] < r["finish_ms"] <= min(len(path) * 1000, r["base_ms"] + 300)
        assert valid_hash(r["input_sha256"]) and r["verified"] is True
        assert 0 <= r["n_changed"] <= r["finish_ms"]
        assert -1 <= r["first_changed"] < r["finish_ms"]
        assert (r["n_changed"] == 0) == (r["first_changed"] == -1)
        if not r["n_changed"]:
            assert r["finish_ms"] == r["base_ms"]
    else:
        assert all(r[k] is None for k in ("first_changed", "n_changed", "verified", "input_sha256"))
    limit = r["base_ms"] + 300
    assert (
        r["base_ms"]
        < r["ticks"]
        <= r["base_ms"] + sum(min(limit - d["s"], 1000) + 129 * min(limit - d["s"], 4000) for d in path)
    )
    assert min(r["cpu_us"], r["wall_ms"]) > 0


def reconstruct(dev, archive, gate, meta):
    """Check stream coverage, archived controls and the actual first disagreement."""
    old = {tuple(r[k] for k in ID + ["scheme"]): r for r in archive}
    new = {tuple(r[k] for k in ID + ["scheme"]): r for r in dev}
    assert len(old) == len(archive) == len(new) == len(dev) == 800
    streams = []
    for track, seed, w in product(DEV, SEEDS, range(16)):
        key = (track, seed, w)
        row = dict(
            track=track,
            seed=seed,
            worker=w,
            standard=old[*key, "standard"],
            single=old[*key, "single"],
            relaxed=new[*key, "relaxed"],
        )
        rel = row["relaxed"]
        full = [rel]
        if w < 8:
            row["once"] = new[*key, "once"]
            row["repeat"] = new[*key, "standard"]
            full.extend([row["repeat"], row["once"]])
            assert outcome(row["repeat"]) == outcome(row["standard"])
        for r in [row["standard"], row["single"], *full]:
            assert r["base_ms"] == meta[track]["tas"][-1]["frames"]
        for r in full:
            assert r["stream"] == seed * 1000 + w
            verify_decisions(r)
            assert r["first_split"] == rel["first_split"]
            assert r["prefix_sha256"] == rel["prefix_sha256"]
            if rel["first_split"] is None:
                assert outcome(r) == outcome(row["standard"])
                assert r["path_sha256"] == rel["path_sha256"] and r["input_sha256"] == rel["input_sha256"]
            else:
                n = 1 + rel["first_split"] // 1000
                assert r["decisions"][:n] == rel["decisions"][:n]
        for ds in zip_longest(*(r["decisions"] for r in full)):
            assert len({d["draws"] for d in ds if d is not None}) == 1
        row["split"] = rel["first_split"] is not None
        row["disagreements"] = sum(d["choices"][0] != d["choices"][1] for d in rel["decisions"])
        row["matches_single"] = all(d["choices"][1] == d["choices"][2] for d in rel["decisions"])
        if row["matches_single"]:
            assert outcome(rel) == outcome(row["single"])
        if w < 8 and row["disagreements"] <= 1:
            assert row["once"]["path_sha256"] == rel["path_sha256"]
            assert row["once"]["input_sha256"] == rel["input_sha256"]
            assert outcome(row["once"]) == outcome(rel)
        streams.append(row)
    wins = [s for s in streams if gain(s["relaxed"]) > gain(s["standard"])]
    tracks = sorted({s["track"] for s in wins})
    different = sum(s["split"] for s in streams)
    assert gate["relaxed_passes"] == len(streams) == 400 and gate["controlled_pairs"] == 200
    assert gate["verified_finishes"] == sum(r["verified"] is True for r in dev)
    assert gate["strict_wins"] == len(wins) and gate["winning_tracks"] == tracks
    assert gate["split_streams"] == different
    assert gate["worker_steps"] == sum(r["ticks"] for r in dev) <= 12_659_179_200
    assert gate["proceed"] == (different >= 40 and len(wins) >= 5 and len(tracks) >= 2)
    return streams


def dev_arm(rows):
    ticks = sum(r["ticks"] for r in rows)
    saved = sum(gain(r) for r in rows)
    return dict(
        attempts=len(rows),
        finishes=sum(r["finish_ms"] is not None for r in rows),
        identical=sum(r["n_changed"] == 0 for r in rows),
        tied=sum(r["finish_ms"] == r["base_ms"] for r in rows),
        improved=sum(gain(r) > 0 for r in rows),
        saved_ms=saved,
        ticks=ticks,
        cpu_us=sum(r["cpu_us"] for r in rows),
        wall_ms=sum(r["wall_ms"] for r in rows),
        ms_per_billion=1e9 * saved / ticks if ticks else None,
    )


def contrast(streams, a, b, resample=False):
    def diff(s):
        return gain(s[a]) - gain(s[b])

    by_track = {t: [diff(s) for s in streams if s["track"] == t] for t in DEV}
    means = [st.mean(v) for v in by_track.values() if v]
    result = dict(
        **counts([diff(s) for s in streams]),
        tracks=len(means),
        equal_track_mean_ms=st.mean(means) if means else None,
        arms={arm: dev_arm([s[arm] for s in streams]) for arm in (a, b)},
    )
    if resample:
        grid = [
            [st.mean(diff(s) for s in streams if s["track"] == t and s["seed"] == seed) for seed in SEEDS] for t in DEV
        ]
        result["blocks"] = stats.dev_interval(grid)
        assert abs(result["blocks"]["mean_ms"] - result["equal_track_mean_ms"]) < 1e-10
    return result


def shadow(paths):
    # Only the Relaxed path is used. Do not count the three matched paths as separate observations.
    pools = [d for path in paths for d in path]
    split = [d for d in pools if d["choices"][0] != d["choices"][1]]
    first = [
        next(d for d in path if d["choices"][0] != d["choices"][1])
        for path in paths
        if any(d["choices"][0] != d["choices"][1] for d in path)
    ]

    def detail(rows):
        out = {"n": len(rows)}
        for label, i in SHADOW.items():
            pairs = Counter(
                "standard"
                if d["choices"][i] == d["choices"][0]
                else "relaxed"
                if d["choices"][i] == d["choices"][1]
                else "other"
                for d in rows
            )
            out[label] = {k: pairs[k] for k in ("standard", "relaxed", "other")}
        return out

    def policies(d):
        return (d["choices"][1] == d["choices"][3], d["choices"][1] == d["choices"][4])

    patterns = Counter(policies(d) for d in first)
    return dict(
        passes=len(paths),
        pools=len(pools),
        rollouts=129 * len(pools),
        eligible_rollouts=sum(d["gated"] for d in pools),
        no_valid=sum(d["choices"][0] < 0 for d in pools),
        same_index=sum(d["winners"][0] == d["winners"][1] for d in pools),
        disagreements=detail(split),
        first=detail(first),
        median_first_ms=st.median(d["s"] for d in first) if first else None,
        single_same_decisions=sum(d["choices"][1] == d["choices"][2] for d in pools),
        single_same_passes=sum(all(d["choices"][1] == d["choices"][2] for d in path) for path in paths),
        first_relaxed_choice_reproduced_by={
            "distance_only": patterns[True, False],
            "heading_only": patterns[False, True],
            "either": patterns[True, True],
            "neither": patterns[False, False],
        },
    )


def transitions(rows, a, b):
    """Descriptive outcome cross-tabulation, indexed first by the reference arm b."""

    def kind(r):
        if r["finish_ms"] is None:
            return "failed"
        if gain(r):
            return "improved"
        if not r["n_changed"]:
            return "copied"
        return "tied" if r["finish_ms"] == r["base_ms"] else "slower"

    labels = ["failed", "slower", "copied", "tied", "improved"]
    cells = Counter((kind(row[b]), kind(row[a])) for row in rows)
    return {i: {j: cells[i, j] for j in labels} for i in labels}


def dev_summary(streams):
    out = {}
    for name, a, b in [
        ("continuous", "relaxed", "standard"),
        ("isolated", "once", "repeat"),
        ("comparison_to_single", "relaxed", "single"),
        ("repeated_vs_once", "relaxed", "once"),
    ]:
        rows = [s for s in streams if a in s and b in s]
        split = [s for s in rows if s["split"]]
        report = {"all": contrast(rows, a, b, True), "split": contrast(split, a, b)}
        report["transitions"] = transitions(rows, a, b)
        for key, groups in [("tracks", DEV), ("seeds", SEEDS)]:
            col = key[:-1]
            report[key] = {
                str(x): dict(
                    all=contrast([s for s in rows if s[col] == x], a, b),
                    split=contrast([s for s in split if s[col] == x], a, b),
                )
                for x in groups
            }
        out[name] = report
    out["shadow"] = {
        t: shadow([s["relaxed"]["decisions"] for s in streams if t == "all" or s["track"] == t]) for t in ["all", *DEV]
    }
    out["agreement"] = {
        "single_same_finish_or_failure": sum(s["relaxed"]["finish_ms"] == s["single"]["finish_ms"] for s in streams),
        "single_same_retained_gain": sum(gain(s["relaxed"]) == gain(s["single"]) for s in streams),
        "single_same_path_and_relaxed_gain": sum(s["matches_single"] and gain(s["relaxed"]) > 0 for s in streams),
        "first_standard_unedited": sum(
            s["relaxed"]["decisions"][s["relaxed"]["first_split"] // 1000]["choices"][0] == 0
            for s in streams
            if s["split"]
        ),
        "first_relaxed_unedited": sum(
            s["relaxed"]["decisions"][s["relaxed"]["first_split"] // 1000]["choices"][1] == 0
            for s in streams
            if s["split"]
        ),
        "first_split_ms": dict(Counter(str(s["relaxed"]["first_split"]) for s in streams if s["split"])),
    }
    return out


def dev_pairs(streams):
    for s in streams:
        d = {key: s[key] for key in ID}
        d.update(
            split=s["split"],
            first_ms=s["relaxed"]["first_split"],
            split_count=s["disagreements"],
            same_as_single=s["matches_single"],
        )
        for arm in ("standard", "single", "once", "relaxed", "repeat"):
            r = s.get(arm)
            for k in ("finish_ms", "n_changed", "ticks"):
                d[arm + "_" + k] = r[k] if r else None
            d[arm + "_gain_ms"] = gain(r) if r else None
        d["continuous_ms"] = gain(s["relaxed"]) - gain(s["standard"])
        d["isolated_ms"] = gain(s["once"]) - gain(s["repeat"]) if "once" in s else None
        yield d


def confirm_charge(remaining):
    assert remaining > 0
    return 129 * min(4000, remaining) + min(1000, remaining)


def verify_job(r, initial):
    t = stats.TRACKS.index(r["track"])
    assert r["scheme"] in ARMS and 0 <= r["rep"] < 5
    assert initial == r["base_ms"] and r["budget"] == 2000000 * round(300 * initial / 49815)
    assert r["verified"] is True and valid_hash(r["input_sha256"])
    assert r["wall_ms"] >= r["verification_ms"] >= 0 and r["cpu_us"] > 0
    assert 0 < len(r["passes"]) < 1000000
    spent = elapsed = 0
    retained_hash = None
    time = initial
    trace = initial
    for k, p in enumerate(r["passes"]):
        assert p["ref_ms"] == time and p["trace"] == trace
        assert p["stream"] == (1 + 10 * t + r["rep"]) * 1000000 + k
        assert elapsed <= p["elapsed_ms"] <= r["wall_ms"]
        elapsed = p["elapsed_ms"]
        assert p["steps"] > 0 and p["segments"] > 0
        assert spent + trace + confirm_charge(time + 300) <= r["budget"]
        assert p["steps"] <= sum(confirm_charge(time + 300 - 1000 * i) for i in range(p["segments"]))
        spent += trace + p["steps"]
        assert spent == p["spent"] <= r["budget"]
        trace = 0
        if p["interrupted"]:
            assert p["finish_ms"] is None and k + 1 == len(r["passes"])
            assert spent + confirm_charge(time + 300 - 1000 * p["segments"]) > r["budget"]
        if p["finish_ms"] is None:
            assert p["verified"] is None and p["input_sha256"] is None
        else:
            end = p["finish_ms"]
            assert (p["segments"] - 1) * 1000 < end <= min(time + 300, p["segments"] * 1000)
            assert p["verified"] is True and valid_hash(p["input_sha256"])
            if end < time:
                time = trace = end
                retained_hash = p["input_sha256"]
        assert p["retained_ms"] == time
    assert time == r["finish_ms"] and r["ticks"] == spent
    if retained_hash:
        assert retained_hash == r["input_sha256"]
    assert r["budget"] - spent == r["unused"] < trace + confirm_charge(time + 300)


def verify_transfer(rows, check, meta):
    assert len(rows) == check["verified_retained"] == 110
    idx = {(r["track"], r["rep"], r["scheme"]): r for r in rows}
    assert sorted(idx) == sorted(product(stats.TRACKS, range(5), ARMS))
    assert check["nominal"] == sum(r["budget"] for r in rows) == 30_880_000_000
    assert check["steps"] == sum(r["ticks"] for r in rows)
    assert set(meta) == set(DEV) | {"summer-4"} | set(stats.TRACKS)
    for r in rows:
        verify_job(r, meta[r["track"]]["tas"][-1]["frames"])
    seen = set()
    for track, rep in product(stats.TRACKS, range(5)):
        a, b = (idx[track, rep, s] for s in ARMS)
        for x, y in zip_longest(a["passes"], b["passes"]):
            if x and y:
                assert x["stream"] == y["stream"]
            label = (x or y)["stream"]
            assert label not in seen
            seen.add(label)
    return idx


def first_event(r):
    event = next((p for p in r["passes"] if p["retained_ms"] < r["base_ms"]), None)
    limit = r["budget"]
    tick = event["spent"] if event else limit
    return dict(first_ticks=tick, censored=event is None, fraction=tick / limit)


def transfer_arm(rows):
    trials = [p for r in rows for p in r["passes"] if not p["interrupted"]]
    incomplete = [p for r in rows for p in r["passes"] if p["interrupted"]]
    hits = sum(p["finish_ms"] is not None for p in trials)
    improved = sum(gain(r) > 0 for r in rows)
    events = [first_event(r) for r in rows]
    assert sum(e["censored"] for e in events) == len(rows) - improved
    # Only administrative censoring at the common scaled cap of one.
    times = sorted(e["fraction"] for e in events if not e["censored"])
    median_index = (len(rows) - 1) // 2
    return {
        "jobs": len(rows),
        "improved": improved,
        "any_improvement": improved / len(rows),
        "mean_gain_ms": st.mean(gain(r) for r in rows),
        "best_gain_ms": max(map(gain, rows)),
        "sum_gain_ms": sum(map(gain, rows)),
        "completed": len(trials),
        "finishes": hits,
        "finish_rate": hits / len(trials) if trials else None,
        "updates": sum(p["retained_ms"] < p["ref_ms"] for p in trials),
        "interrupted": len(incomplete),
        "interrupted_steps": sum(p["trace"] + p["steps"] for p in incomplete),
        "censored": len(rows) - improved,
        "median_fraction_to_gain": times[median_index] if improved > median_index else None,
        "restricted_mean_fraction": st.mean(e["fraction"] for e in events),
        **{
            key: sum(r[key] for r in rows)
            for key in ("budget", "ticks", "unused", "wall_ms", "cpu_us", "verification_ms")
        },
    }


def at_quarter(r, quarter):
    assert quarter in (1, 2, 3, 4)
    return min([r["base_ms"]] + [p["retained_ms"] for p in r["passes"] if 4 * p["spent"] <= quarter * r["budget"]])


def transfer_summary(idx, meta):
    pairs, timing, diffs = [], [], {}
    for track in stats.TRACKS:
        laps = meta[track]["tas"]
        diffs[track] = []
        for rep in range(5):
            a, b = (idx[track, rep, arm] for arm in ARMS)
            d = a["finish_ms"] - b["finish_ms"]
            diffs[track].append(d)
            pairs.append(
                dict(
                    track=track,
                    rep=rep,
                    budget=a["budget"],
                    start_ms=a["base_ms"],
                    demonstrated_gap_ms=laps[-1]["frames"] - laps[0]["frames"],
                    standard_ms=a["finish_ms"],
                    relaxed_ms=b["finish_ms"],
                    standard_gain_ms=gain(a),
                    relaxed_gain_ms=gain(b),
                    difference_ms=d,
                )
            )
            for r in (a, b):
                timing.append(
                    {
                        **{
                            k: r[k]
                            for k in (
                                "track",
                                "rep",
                                "scheme",
                                "budget",
                                "ticks",
                                "unused",
                                "cpu_us",
                                "wall_ms",
                                "verification_ms",
                            )
                        },
                        **first_event(r),
                    }
                )
    overall = stats.transfer_stats(diffs)
    overall["arms"] = {arm: transfer_arm([r for r in idx.values() if r["scheme"] == arm]) for arm in ARMS}
    for t, result in overall["tracks"].items():
        result["arms"] = {arm: transfer_arm([idx[t, rep, arm] for rep in range(5)]) for arm in ARMS}
    by_cut = {}
    for q in range(1, 5):
        ds = [
            at_quarter(idx[t, j, "standard"], q) - at_quarter(idx[t, j, "relaxed"], q)
            for t, j in product(stats.TRACKS, range(5))
        ]
        by_cut[str(25 * q)] = dict(**counts(ds), mean_ms=st.mean(ds))
    assert by_cut["100"]["sum_ms"] == overall["sum_ms"]
    overall["percent_of_cap"] = by_cut
    return overall, pairs, timing


def csv_bytes(rows):
    rows = list(rows)
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode()


def json_bytes(data):
    return (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def confirm_repeat(report, original, idx):
    assert report["transfer_manifest_sha256"] == original["manifest_sha256"] and report["matched"]
    assert valid_hash(report["manifest_sha256"])
    assert report["track"] == "summer-2" and report["rep"] == 0
    assert sorted(r["scheme"] for r in report["checks"]) == sorted(ARMS)
    for r in report["checks"]:
        expected = idx["summer-2", 0, r["scheme"]]
        verify_job(r, expected["base_ms"])
        for key in expected.keys() - {"wall_ms", "cpu_us", "verification_ms", "passes"}:
            assert r[key] == expected[key]
        for a, b in zip(r["passes"], expected["passes"], strict=True):
            for key in b.keys() - {"elapsed_ms"}:
                assert a[key] == b[key]


def build(dev_only=False):
    meta = read(AUDIT / "replay.json")["tracks"]
    gate, development = read(OUT / "gate.json"), read(OUT / "development.json")
    check_provenance(development["provenance"], gate)
    streams = reconstruct(development["rows"], read(AUDIT / "first_replay.json")["rows"], gate, meta)
    results = dev_summary(streams)
    outputs = {
        OUT / "development_summary.json": json_bytes(results),
        OUT / "development_pairs.csv": csv_bytes(dev_pairs(streams)),
    }
    print(f"Checked 800 first passes, {gate['verified_finishes']} verified finishes and 200 paired branches.")
    if not gate["proceed"]:
        assert not (OUT / "transfer.json").exists()
        print("No second panel. The feasibility rule failed.")
    elif not dev_only:
        check, transfer = read(OUT / "transfer_check.json"), read(OUT / "transfer.json")
        check_provenance(transfer["provenance"], check)
        idx = verify_transfer(transfer["rows"], check, meta)
        if (OUT / "repetition.json").is_file():
            confirm_repeat(read(OUT / "repetition.json"), check, idx)
            print("Both Summer 2 integrity repeats match in every non-timing field.")
        overall, pairs, timing = transfer_summary(idx, meta)
        outputs.update(
            {
                OUT / "transfer_summary.json": json_bytes(overall),
                OUT / "transfer_pairs.csv": csv_bytes(pairs),
                OUT / "transfer_timing.csv": csv_bytes(timing),
            }
        )
        print(
            f"Checked all 55 pairs. Mean {overall['mean_ms']:+.4f} ms, "
            f"two-sided p={overall['sign_flip']['p']:.6f}, {overall['decision']}."
        )
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dev-only", action="store_true")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    outputs = build(args.dev_only)
    for path, data in outputs.items():
        if args.write:
            path.write_bytes(data)
        assert path.read_bytes() == data, path
    print(f"Reproduced {len(outputs)} numerical files byte for byte.")


if __name__ == "__main__":
    main()
