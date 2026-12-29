"""Offline reconstruction of the first pass in the scoring experiment (see pass-plan.md).

Default analysis uses reduced data, no game or recordings. --extract requires private
reports and --replay also needs the matching engine and base laps. Never writes inputs.
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

try:
    from .acg_audit import AUDIT, BENCH, RAW, RESEARCH, ROOT, check, read_json, write_json, write_table
except ImportError:
    from acg_audit import AUDIT, BENCH, RAW, RESEARCH, ROOT, check, read_json, write_json, write_table

SCRIPTS = ROOT / "tools/polysim"
SPEC = ROOT / "docs/paper/acg2027/pass-plan.md"
CACHE = RAW / "acg2027/first-pass"
METHODS = {"g1-pulse": "standard", "g1-pulse-ss": "multi", "g1-pulse-tube": "single",
           "g1-keymix": "keymix", "g1-solid": "solid", "g1-colored": "coloured"}
IDENTITY = ["track", "seed", "worker"]
SCHEMES = ["standard", "single"]


def extract():
    runs = pd.read_csv(RESEARCH / "acg2027/runs.csv")
    first = []
    records = []
    for r in runs.itertuples():
        if not (r.cohort == "mechanism" or (r.cohort == "known" and r.arm in ("g1-pulse", "g1-pulse-ss"))):
            continue
        d = read_json(RAW / r.run)
        passes = d["passes"]
        check(len(passes) == r.passes and sum(p["finished"] for p in passes) == r.finished, r.run)
        seen = set()
        better = 0
        for p in passes:
            check(p["finished"] == (p["frames"] is not None), r.run)
            better += int(p["finished"] and p["frames"] < p["ref_frames"])
            if p["worker"] not in seen:
                check(p["ref_frames"] == r.base_ms, r.run)
                first.append(dict(track=r.track, seed=r.seed, worker=p["worker"], scheme=METHODS[r.arm],
                                  base_ms=r.base_ms, finish_ms=p["frames"] if p["finished"] else ""))
                seen.add(p["worker"])
        check(seen == set(range(16)), r.run)
        updates = len(d["trajectory"]) - 1
        check(updates <= better <= r.finished, r.run)
        records.append(dict(run=r.run, improved_on_reference=better, accepted=updates))
    write_table(AUDIT / "initial.csv", sorted(first, key=lambda d: tuple(d[c] for c in [*IDENTITY, "scheme"])))
    write_table(AUDIT / "pass_updates.csv", records)


def load_initial():
    f = pd.read_csv(AUDIT / "initial.csv", dtype={"finish_ms": "Int64"})
    check(len(f) == 3200 and not f.duplicated([*IDENTITY, "scheme"]).any(), "first-pass design")
    f["gain"] = (f.base_ms - f.finish_ms).clip(lower=0).fillna(0)
    f["tie"] = (f.finish_ms == f.base_ms).fillna(False)
    f["improved"] = f.gain > 0
    f["cohort"] = f.seed.map(lambda s: "known" if s <= 6 else "mechanism")
    for (track, seed, scheme), group in f.groupby(["track", "seed", "scheme"]):
        check(track in BENCH and 2 <= seed <= 11 and scheme in METHODS.values(), (track, seed, scheme))
        check(set(group.worker) == set(range(16)), (track, seed, scheme))
        if seed < 7:
            check(scheme in ("standard", "multi"), (track, seed, scheme))
    by_method = f[f.seed >= 7].pivot(index=IDENTITY, columns="scheme", values="finish_ms")
    check(len(by_method) == 400 and by_method["single"].equals(by_method["multi"]), "memory at first pass")
    return f


def describe(f, out):
    f = f.copy()
    f["finished"] = f.finish_ms.notna()
    group = ["cohort", "scheme", "track"]
    totals = f.groupby(group).agg(workers=("worker", "size"), finishes=("finished", "sum"), ties=("tie", "sum"),
                                  improved=("improved", "sum"), gain_ms=("gain", "sum"))
    early = f.groupby(group + ["seed"]).gain.max().reset_index()
    runs = pd.read_csv(RESEARCH / "acg2027/runs.csv")
    runs["scheme"] = runs.arm.map(METHODS)
    counts = pd.read_csv(AUDIT / "pass_updates.csv")
    runs = counts.merge(runs, on="run", validate="1:1")
    check(len(runs) == len(early) == 200, "coverage")
    steps = pd.read_csv(AUDIT / "updates.csv")
    check(all(steps.groupby("run").size()[runs.run].values - 1 == runs.accepted), "acceptance")
    per_run = runs.merge(early, on=group + ["seed"], validate="1:1")
    check((per_run.gain <= per_run.verified_gain_ms).all(), "incumbent monotonicity")
    cols = group + ["seed", "passes", "finished", "improved_on_reference", "accepted", "gain", "verified_gain_ms"]
    write_table(out / "by_run.csv", per_run[cols].rename(columns={"gain": "best_initial_gain_ms"}))
    pairs = early.pivot(index=["cohort", "track", "seed"], columns="scheme", values="gain")
    pairs["diff_ms"] = pairs.single.fillna(pairs.multi) - pairs.standard
    write_table(out / "initial_best.csv", pairs.reset_index())
    totals["best_initial_median_ms"] = early.groupby(group).gain.median()
    for col in ("passes", "finished", "improved_on_reference", "accepted", "verified_gain_ms"):
        totals["run_" + col] = per_run.groupby(group)[col].sum()
    write_table(out / "pass_summary.csv", totals.reset_index())


def expected(f):
    pop = f[(f.seed >= 7) & f.scheme.isin(SCHEMES)]
    return {tuple(getattr(r, col) for col in [*IDENTITY, "scheme"]):
            (r.base_ms, None if pd.isna(r.finish_ms) else r.finish_ms) for r in pop.itertuples()}


def validate(rows, outcomes, key):
    check(len(rows) == 2 and {r["scheme"] for r in rows} == set(SCHEMES), key)
    for r in rows:
        check(tuple(r[k] for k in IDENTITY) == key, key)
        check((r["base_ms"], r["finish_ms"]) == outcomes[(*key, r["scheme"])], (key, r))
        check(r["ticks"] > r["base_ms"] and r["cpu_us"] > 0 and r["wall_ms"] > 0, key)
        if r["finish_ms"] is not None:
            check(r["verified"] is True and (r["first_changed"] < 0) == (r["n_changed"] == 0), key)
            check(r["first_changed"] >= 0 or r["finish_ms"] == r["base_ms"], key)
        else:
            check(r["verified"] is None and r["n_changed"] is None, key)


def replay(f, jobs, limit):
    """Bounded parallel execution with one pair per isolated low-priority child."""
    node = shutil.which("node") or str(Path.home() / ".local/node/bin/node")
    script = SCRIPTS / "acg_first_pass.mjs"
    names = ["acg_first_pass", "edits", "mechanism", "polysim", "provenance", "pulse",
             "repair", "safeset", "search_g1", "transcript"]
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in [SPEC, *(SCRIPTS / (name + ".mjs") for name in names)]}
    provenance = dict(node=subprocess.check_output([node, "--version"], text=True).strip(), hashes=hashes,
                      game=read_json(AUDIT / "replay.json")["game"], jobs=jobs,
                      cpu=next(line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                               if line.startswith("model name")))
    check(1 <= jobs <= (os.cpu_count() or 1), "job count")
    CACHE.mkdir(parents=True, exist_ok=True)
    if (CACHE / "provenance.json").is_file():
        old = read_json(CACHE / "provenance.json")
        check(old["hashes"] == hashes and old["node"] == provenance["node"], "replay sources changed")
    write_json(CACHE / "provenance.json", provenance)
    outcomes = expected(f)
    keys = list(dict.fromkeys(k[:3] for k in outcomes))

    def priority(key):
        has_gain = any(ms is not None and ms < b for b, ms in [outcomes[(*key, a)] for a in SCHEMES])
        return (0 if key[2] == 0 else 1 if has_gain else 2, key[2], key[1], BENCH.index(key[0]))

    def run(key):
        parts = list(map(str, key))
        filename = CACHE / ("-".join(parts) + ".json")
        if filename.exists():
            rows = read_json(filename)
        else:
            output = subprocess.check_output(["nice", "-n", "10", node, script, *parts], cwd=ROOT, text=True)
            rows = json.loads(output)
            temp = filename.with_suffix(".tmp")
            write_json(temp, rows)
            temp.replace(filename)
        validate(rows, outcomes, key)
        return rows

    todo = sorted(keys, key=priority)[:limit]
    start = time.monotonic()
    data = []
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        pending = [pool.submit(run, k) for k in todo]
        try:
            for i, future in enumerate(as_completed(pending), 1):
                data.extend(future.result())
                if i == 1 or i % 10 == 0 or i == len(todo):
                    print(f"{i}/{len(todo)} pairs, {sum(r['ticks'] for r in data)/1e9:.3f} billion ticks,"
                          f" {time.monotonic() - start:.0f}s since launch", flush=True)
        except BaseException:
            for future in pending:
                future.cancel()
            raise
    if len(data) == 800:
        data.sort(key=lambda r: tuple(r[name] for name in [*IDENTITY, "scheme"]))
        write_json(AUDIT / "first_replay.json", dict(provenance=provenance, rows=data))


def check_replay(f, out):
    result = read_json(AUDIT / "first_replay.json")
    for name, value in result["provenance"]["hashes"].items():
        src = SPEC if name == SPEC.name else SCRIPTS / name
        if src.exists():
            check(hashlib.sha256(src.read_bytes()).hexdigest() == value, name)
    outcomes = expected(f)
    rows = result["rows"]
    check(len(rows) == len(outcomes) == 800, "replication coverage")
    for key in {k[:3] for k in outcomes}:
        validate([r for r in rows if tuple(r[k] for k in IDENTITY) == key], outcomes, key)
    v = pd.DataFrame(rows)
    v["identical"] = v.n_changed == 0
    v["cpu_us_per_tick"] = v.cpu_us / v.ticks
    v["finished"] = v.finish_ms.notna()
    v["tied"] = v.finish_ms == v.base_ms
    v["improved"] = v.finish_ms < v.base_ms
    summary = v.groupby(["track", "scheme"]).agg(
        sweeps=("order", "size"), finishes=("finished", "sum"), improved=("improved", "sum"),
        tied=("tied", "sum"), identical=("identical", "sum"), ticks=("ticks", "sum"),
        process_us=("cpu_us", "sum"), wall_ms=("wall_ms", "sum"), median_us_per_tick=("cpu_us_per_tick", "median"))
    write_table(out / "first_replay_summary.csv", summary.reset_index())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extract", action="store_true")
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--jobs", type=int, default=10)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--out", type=Path, default=AUDIT)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    if args.extract:
        extract()
    first = load_initial()
    describe(first, args.out)
    if args.replay:
        replay(first, args.jobs, args.limit)
    if (AUDIT / "first_replay.json").is_file():
        check_replay(first, args.out)


if __name__ == "__main__":
    main()
