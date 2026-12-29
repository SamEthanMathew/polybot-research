"""Recalculate the PolyTrack exchange paper from reduced records. No simulator required."""

import argparse
import csv
import io
import json
from collections import Counter, defaultdict
from statistics import mean, median

import numpy as np

if __package__:
    from . import acg_departure_runs as departure
    from . import acg_penalty_runs as s
    from . import acg_release_runs as release
    from .acg_transfer_repeat import PAIR, scientific
else:
    import acg_departure_runs as departure
    import acg_penalty_runs as s
    import acg_release_runs as release
    from acg_transfer_repeat import PAIR, scientific

OUT = release.OUT
HISTORY = release.HISTORY
PROV = OUT / "provenance"
ARMS = release.RECEIVERS
ALL_ARMS = (*ARMS, *departure.ARMS)
DURATIONS = (1, 3, 8)
MOMENTS = (0, 1, 3, 5, 8)
key = departure.key
LABELS = [(seed, worker) for seed in range(7, 12) for worker in range(8)]


def record(path, rows, write):
    path = OUT / path
    if path.suffix == ".csv":
        stream = io.StringIO()
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        content = stream.getvalue().encode()
    else:
        content = (json.dumps(rows, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    if write:
        path.write_bytes(content)
    else:
        assert path.read_bytes() == content, f"Mismatch in {path.name}"
    print("Wrote" if write else "Reproduced", path.name)


def manifest(phase, digest):
    path = PROV / f"{phase}-manifest.json"
    assert s.digest(path) == digest
    spec = s.read(path)["conditions"]
    assert spec["phase"] == phase and spec["node"] == "v24.11.1"
    assert spec["git"] == "81522d328dadf1003bddf2a1678400949f2de0d9"
    for rel, expected in spec["sha256"].items():
        p = s.ROOT / rel
        # The original manifest fingerprints every .mjs in the directory.
        # The reduced bundle omits private files and unrelated scripts.
        if rel.startswith("runs/") or (not p.exists() and p.parent == s.JS.parent and not p.name.startswith("acg_")):
            continue
        assert s.digest(p) == expected, rel
    return [tuple(job) for job in spec["schedule"]]


def load_study(driver):
    export = s.read(OUT / f"{driver.PHASE}.json")
    expected = {str(p.relative_to(s.ROOT)): s.digest(p) for p in driver.EXTRA}
    assert export["hashes"] == expected
    rows = export["rows"]
    assert export["verified"] == sum(r["verified"] is True for r in rows)
    assert not any("recording" in r for r in rows)
    for r in rows:
        assert (r["verified"] is True) == (r["finish_ms"] is not None) == (r["input_sha256"] is not None)
    jobs = manifest(driver.PHASE, export["manifest_sha256"])
    assert len(rows) == len(jobs) == len(set(jobs))
    return rows, jobs


def triples():
    path = PROV / "distances.sha256"
    expected = {name: sha for sha, name in (line.split() for line in path.read_text().splitlines())}
    assert len(expected) == len(s.DEV)
    for t in s.DEV:
        file = HISTORY / f"distance-{t}.json"
        assert s.digest(file) == expected[str(file.relative_to(s.ROOT))]
        x = s.read(file)
        assert x["name"] == t and x["script"] == s.digest(s.JS.with_name("acg_divergence.mjs"))
        assert x["plan"] == s.digest(release.PLAN.parent.parent / "dec24/divergence-plan.md")
        for z in x["results"]:
            yield (t, z["seed"], z["worker"], z["donor"]), z


def close(sample):
    return sample["d"] <= 2 and sample["angle"] <= 30


def profiles(pairs, arms):
    """Index by donor. Distance is to the other car executing the identical tape."""
    data = {}
    for job, x in triples():
        k = job[:3]
        assert arms[job]["verified"]
        if k not in pairs:
            continue
        assert job not in data
        pair = pairs[k]
        assert x["prefix"] == pair["prefix"] and pair["b"] == arms[job]["first_split"] + 1000
        assert [d["elapsed"] for d in x["samples"]] == [h * 1000 for h in MOMENTS]
        data[job] = {d["elapsed"] // 1000: d for d in x["samples"]}
        assert data[job][0]["d"] == pair["position"] and data[job][0]["angle"] == pair["heading"]
    assert len(data) == 2 * len(pairs) == 244
    return data


def interval(data):
    values = np.percentile(data, [25, 50, 75])
    return dict(q25=float(values[0]), median=float(values[1]), q75=float(values[2]))


def paired_history(write):
    old = s.read(release.DEV)
    assert len(manifest("dev", old["provenance"]["manifest_sha256"])) == 400
    pairs, arms = release.source()
    assert all(not r["same_suffix"] for r in pairs.values())
    data = profiles(pairs, arms)
    long = [
        dict(
            track=t,
            seed=i,
            worker=j,
            donor=d,
            b=pairs[t, i, j]["b"],
            seconds=h,
            separation_m=z["d"],
            heading_deg=z["angle"],
            close=int(close(z)),
        )
        for (t, i, j, d), v in sorted(data.items())
        for h, z in v.items()
    ]
    panels = {}
    for t in ["all", *s.DEV]:
        prefix = {k: r for k, r in pairs.items() if t in ("all", k[0])}
        group = [v for k, v in data.items() if k[:3] in prefix]
        panels[t] = dict(
            pairs=len(prefix),
            labels=len({k[1:] for k in prefix}),
            split_end=Counter(r["b"] for r in prefix.values()),
            separation={
                h: dict(
                    n=len(group),
                    close=sum(close(v[h]) for v in group),
                    distance_m=interval([v[h]["d"] for v in group]),
                    heading_deg=interval([v[h]["angle"] for v in group]),
                )
                for h in MOMENTS
            },
            prefixes={
                a: len({(k[0], r["b"], r["prefix"][ix]) for k, r in prefix.items()}) for ix, a in enumerate(ARMS)
            },
        )
    assert sum(x["close"] for x in long if x["seconds"] == 0) == 244
    assert panels["all"]["labels"] == 40
    record("paired_separation.csv", long, write)
    record("paired_history.json", panels, write)


def repeat_check(write):
    old = s.read(s.OUT / "transfer.json")
    replay = s.read(s.OUT / "repetition.json")
    seal = replay["transfer_manifest_sha256"]
    assert seal == old["provenance"]["manifest_sha256"]
    assert len(manifest("transfer", seal)) == 110
    assert manifest("repetition", replay["manifest_sha256"]) == PAIR
    old_rows = {(r["track"], r["rep"], r["scheme"]): r for r in old["rows"]}
    assert replay["matched"] and len(old_rows) == 110
    for k, r in zip(PAIR, replay["checks"], strict=True):
        assert scientific(old_rows[k]) == scientific(r)
    summary = dict(
        repeated=len(PAIR),
        steps=sum(x["ticks"] for x in replay["checks"]),
        passes=sum(len(x["passes"]) for x in replay["checks"]),
        matches=True,
    )
    record("repeat_check.json", summary, write)


def wins(differences):
    return dict(wins=sum(d > 0 for d in differences), ties=differences.count(0), losses=sum(d < 0 for d in differences))


def gain_stats(gains):
    return dict(improvements=sum(g > 0 for g in gains), sum_ms=sum(gains), mean_ms=mean(gains), median_ms=median(gains))


def outcome(row):
    return row["finish_ms"] is not None


def benefit(differences):
    return dict(**wins(differences), sum_ms=sum(differences), mean_ms=mean(differences), median_ms=median(differences))


def edit_summary(group):
    result = dict(n=len(group), arms={}, once_minus={})
    for arm in ALL_ARMS:
        laps = [x[arm] for x in group]
        result["arms"][arm] = dict(
            **gain_stats([s.gain(r) for r in laps]),
            finishes=sum(map(outcome, laps)),
            steps=sum(r["ticks"] for r in laps),
        )
        if arm != "once":
            result["once_minus"][arm] = benefit([s.gain(x["once"]) - s.gain(x[arm]) for x in group])
    return result


def all_edits(write):
    cases = departure.inputs()
    _, arms = release.source()
    rows, jobs = load_study(departure)
    joint = defaultdict(dict)
    for k, r in arms.items():
        joint[k[:3]][k[3]] = r
    for job, r in zip(jobs, rows, strict=True):
        k = key(r)
        assert k == job[:3] and r["scheme"] == job[3]
        departure.verify(r, job[3], **cases[k])
        joint[k][r["scheme"]] = r
    flat = []
    same_once = same_forced = 0
    for k, laps in sorted(joint.items()):
        assert set(laps) == set(ALL_ARMS)
        r = laps["uniform"]
        if r["selected"]["index"] == laps["forced"]["selected"]["index"]:
            departure.same_run(r, laps["forced"])
            same_forced += 1
        if r["selected"]["index"] == cases[k]["prior"]["once"]:
            departure.same_run(r, laps["once"])
            same_once += 1
        log = dict(
            track=k[0],
            seed=k[1],
            worker=k[2],
            b=r["first_split"] + 1000,
            T=r["base_ms"],
            eligible=len(r["selected"]["eligible"]),
        )
        for j in ALL_ARMS:
            x = laps[j]
            if j in departure.ARMS:
                choice = x["selected"]["index"]
            else:
                choice = x["decisions"][r["first_split"] // 1000]["choices"][ARMS.index(j)]
            log[j + "_choice"] = choice
            log[j + "_finish_ms"] = x["finish_ms"]
            log[j + "_gain_ms"] = s.gain(x)
            log[j + "_steps"] = x["ticks"]
        assert log["standard_choice"] == 0 and log["forced_choice"] != log["once_choice"] != 0
        flat.append(log)
    assert len(flat) == 200 and (same_once, same_forced) == (4, 5)
    summary = {t: edit_summary([x for k, x in joint.items() if t in ("all", k[0])]) for t in ["all", *s.DEV]}
    summary["matches"] = dict(uniform_once=same_once, uniform_forced=same_forced)
    summary["eligible"] = interval([r["eligible"] for r in flat])
    record("departure_cases.csv", flat, write)
    record("departure_summary.json", summary, write)
    return joint


def edited_exchange(write):
    joint = all_edits(write)
    seen = set()
    trials = []
    steps = 0
    for t in s.DEV:
        data = s.read(OUT / f"edited-{t}.json")
        assert data["name"] == t and data["source"] == s.digest(release.DEV)
        assert data["plan"] == s.digest(departure.PLAN)
        assert data["script"] == s.digest(s.JS.with_name("acg_departure_exchange.mjs"))
        assert data["departure"] == s.digest(OUT / "departure.json")
        counted = 0
        for x in data["cases"]:
            k = (t, x["seed"], x["worker"])
            assert k not in seen and x["distance"] >= 0 and 0 <= x["angle"] <= 180
            seen.add(k)
            assert x["once"]["prefix"] != x["forced"]["prefix"]
            for arm in ("once", "forced"):
                y = x[arm]
                original = joint[k][arm]
                assert y["self"] == dict(finish=original["finish_ms"], digest=original["input_sha256"])
                T = data["T"]
                assert T == original["base_ms"] and x["b"] == original["first_split"] + 1000
                f = y["cross"]["finish"]
                assert f is None or x["b"] < f <= T + 2000
                counted += y["self"]["finish"] + (f or T + 2000)
                trials.append(
                    dict(
                        track=t,
                        seed=k[1],
                        worker=k[2],
                        b=x["b"],
                        donor=arm,
                        T=T,
                        distance_m=x["distance"],
                        heading_deg=x["angle"],
                        self_ms=y["self"]["finish"],
                        cross_ms=f,
                        own_gain_ms=s.gain(original),
                        cross_gain_ms=max(0, T - (f or T)),
                        same_suffix=int(x["once"]["suffix"] == x["forced"]["suffix"]),
                    )
                )
        assert counted == data["ticks"]
        steps += counted
    assert seen == {k for k, x in joint.items() if outcome(x["once"]) and outcome(x["forced"])}
    earlier, _ = release.source()
    summary = {}
    for name in ["all", *s.DEV]:
        group = [r for r in trials if name in ("all", r["track"])]
        summary[name] = dict(
            pairs=len(group) // 2,
            shared_once=len({key(r) for r in group} & set(earlier)),
            assignments=len(group),
            distinct_tapes=sum(1 - r["same_suffix"] for r in group) // 2,
            own_gains=sum(r["own_gain_ms"] > 0 for r in group),
            cross_gains=sum(r["cross_gain_ms"] > 0 for r in group),
            retained=sum(r["own_gain_ms"] > 0 and r["cross_gain_ms"] > 0 for r in group),
            cross_finishes=sum(r["cross_ms"] is not None for r in group),
            distance_m=interval([r["distance_m"] for r in group[::2]]) if group else None,
            heading_deg=interval([r["heading_deg"] for r in group[::2]]) if group else None,
        )
    summary["steps"] = steps
    if trials:
        record("edited_cases.csv", trials, write)
    record("edited_summary.json", summary, write)


def paired_counts(a, b):
    assert len(a) == len(b) > 0
    n = len(a)
    table = Counter(zip(a, b, strict=True))
    return dict(
        n=n,
        both=table[True, True],
        first_only=table[True, False],
        second_only=table[False, True],
        neither=table[False, False],
        first=sum(a),
        second=sum(b),
        difference_pp=100 * (sum(a) - sum(b)) / n,
    )


def gap_summary(group):
    out = {}
    for h in DURATIONS:
        out[str(h)] = paired_counts([x[f"own_{h}"] for x in group], [x[f"exchange_{h}"] for x in group])
    out["change_pp"] = 100 * sum(r["change"] for r in group) / len(group)
    assert abs(out["change_pp"] - (out["8"]["difference_pp"] - out["3"]["difference_pp"])) < 1e-10
    return out


def cluster_interval(rows, *, seed=0, draws=20000):
    """Each draw samples labels, retaining the actual number of receiver pairs per label."""
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["seed"], row["worker"]].append(row["change"])
    groups = [grouped[label] for label in sorted(grouped)]
    n = np.array([len(g) for g in groups])
    totals = np.array([sum(g) for g in groups])
    rng = np.random.default_rng(seed)
    ix = rng.integers(0, len(groups), size=(draws, len(groups)))
    sampled = 100 * totals[ix].sum(axis=1) / n[ix].sum(axis=1)
    return dict(
        n_labels=len(groups),
        n_draws=draws,
        seed=seed,
        unit="percentage points",
        observed=100 * int(totals.sum()) / int(n.sum()),
        percentile_95=np.percentile(sampled, [2.5, 97.5]).tolist(),
    )


def run_totals(rows):
    stops = Counter(r["terminal"] for r in rows)
    return dict(
        n=len(rows),
        finish=stops["finish"],
        by_deadline=stops["deadline"],
        no_candidate=stops["no_candidate"],
        limit=stops["limit"],
        steps=sum(r["steps"] for r in rows),
        **gain_stats([r["gain_ms"] for r in rows]),
    )


def recovery_data(records, profiles):
    """Make two flat files. Column labels with a duration are binary finishes."""
    rows = []
    wide = {}
    for r in records:
        if r["control"]:
            continue
        receiver = r["receiver"]
        k = key(r)
        h = r["h"] // 1000
        mode = r["mode"]
        donor = ARMS[1 - ARMS.index(receiver)] if mode == "exchange" else receiver
        z = profiles[*k, donor][h]
        observed = r["release"] is not None
        if mode != "exchange":
            assert observed
        field = "immediate" if h == 0 else f"{mode}_{h}"
        panel = wide.setdefault((*k, receiver), dict(track=k[0], seed=k[1], worker=k[2], receiver=receiver, b=r["b"]))
        assert field not in panel
        panel[field] = int(outcome(r))
        rows.append(
            dict(
                track=k[0],
                seed=k[1],
                worker=k[2],
                receiver=receiver,
                b=r["b"],
                seconds=h,
                assignment=mode,
                donor=donor,
                stream=r["stream"],
                released=int(observed),
                terminal=r["terminal"],
                finish_ms=r["finish_ms"],
                T=r["base_ms"],
                gain_ms=s.gain(r),
                steps=r["ticks"],
                lock=r["lock_sha256"],
                donor_distance_m=z["d"] if mode == "exchange" and observed else None,
                donor_heading_deg=z["angle"] if mode == "exchange" and observed else None,
                donor_close=int(close(z)) if mode == "exchange" and observed else None,
            )
        )
    digests = {(key(r), r["receiver"], r["seconds"]): r["lock"] for r in rows if r["assignment"] == "own"}
    for r in rows:
        h = r["seconds"]
        changed = h > 0 and digests[key(r), r["receiver"], h] != digests[key(r), ARMS[1 - ARMS.index(r["receiver"])], h]
        r["changed"] = int(changed)
        if h:
            wide[*key(r), r["receiver"]][f"changed_{h}"] = int(changed)
        r.pop("lock")
    columns = ["track", "seed", "worker", "receiver", "b", "immediate"]
    for h in DURATIONS:
        columns.extend([f"own_{h}", f"exchange_{h}", f"changed_{h}"])
    table = [{col: x[col] for col in columns} for _, x in sorted(wide.items())]
    for x in table:
        for h in DURATIONS:
            x[f"d_{h}"] = x[f"own_{h}"] - x[f"exchange_{h}"]
        x["change"] = x["d_8"] - x["d_3"]
    rows.sort(key=lambda r: (key(r), r["receiver"], r["seconds"], r["assignment"]))
    return table, rows


def recovery(write):
    pairs, arms = release.source()
    records, jobs = load_study(release)
    controls, planned = release.schedule(pairs, arms)
    assert jobs == controls + planned
    for job, r in zip(jobs, records, strict=True):
        release.verify(r, job, pairs, arms)
    release.consistency(records)
    table, rows = recovery_data(records, profiles(pairs, arms))
    assert len(table) == 244 and len(rows) == 1708
    assert sorted({(x["seed"], x["worker"]) for x in table}) == LABELS
    assert sorted({key(x) for x in table}) == sorted(pairs)
    assert all({x["receiver"] for x in table if key(x) == k} == set(ARMS) for k in pairs)
    assert [sum(x[f"changed_{h}"] for x in table) for h in DURATIONS] == [212, 244, 244]
    full = gap_summary(table)
    directions = {j: gap_summary([x for x in table if x["receiver"] == j]) for j in ARMS}
    tracks = {t: gap_summary([x for x in table if x["track"] == t]) for t in s.DEV}
    equal = {str(h): mean(v[str(h)]["difference_pp"] for v in tracks.values()) for h in DURATIONS}
    equal["change_pp"] = mean(v["change_pp"] for v in tracks.values())
    omissions = {t: gap_summary([x for x in table if x["track"] != t]) for t in s.DEV}
    uncertainty = cluster_interval(table)
    assert uncertainty["observed"] == full["change_pp"]
    by_cell = {}
    for ms, j in release.CELLS:
        h = ms // 1000
        part = [r for r in rows if r["assignment"] == j and r["seconds"] == h]
        assert len(part) == 244
        by_cell[f"{j}_{h}"] = run_totals(part)
    matching = {}
    changes = {}
    for h in DURATIONS:
        changed = [x for x in table if x[f"changed_{h}"]]
        changes[h] = paired_counts([x[f"own_{h}"] for x in changed], [x[f"exchange_{h}"] for x in changed])
        exchange = [r for r in rows if r["assignment"] == "exchange" and r["seconds"] == h]
        matching[h] = {}
        for label, value in [("near", 1), ("far", 0), ("early", None)]:
            g = [x for x in exchange if x["donor_close"] == value]
            matching[h][label] = dict(n=len(g), finishes=sum(map(outcome, g)))
    transitions = {
        j: paired_counts([x[f"{j}_3"] for x in table], [x[f"{j}_8"] for x in table]) for j in ("own", "exchange")
    }
    transitions["paired_d"] = {
        i: {j: sum(x["d_3"] == i and x["d_8"] == j for x in table) for j in (-1, 0, 1)} for i in (-1, 0, 1)
    }
    summary = dict(
        overall=full,
        by_receiver=directions,
        by_track=tracks,
        equal_track=equal,
        omit_track=omissions,
        interval=uncertainty,
        cells=by_cell,
        changed_only=changes,
        donor_proximity=matching,
        three_to_eight=transitions,
        totals=run_totals(rows),
        historical_controls=dict(n=len(controls), steps=sum(r["ticks"] for r in records if r["control"])),
    )
    record("release_runs.csv", rows, write)
    record("release_pairs.csv", table, write)
    record("release_summary.json", summary, write)


def main():
    stages = dict(
        history=paired_history, repeat=repeat_check, departure=all_edits, edited=edited_exchange, release=recovery
    )
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=list(stages))
    parser.add_argument("--write", action="store_true", help="Replace derived outputs. By default compare bytes.")
    args = parser.parse_args()
    if args.stage:
        stages[args.stage](args.write)
    else:
        for fn in (paired_history, repeat_check, edited_exchange, recovery):
            fn(args.write)


if __name__ == "__main__":
    main()
