"""Offline Verify in a second JS engine. Only --collect needs the private game cache or GJS."""

import argparse
import concurrent.futures
import hashlib
import json
import re
import shutil
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

if __package__:
    from . import acg_penalty_runs as s
else:
    import acg_penalty_runs as s

HERE = Path(__file__).resolve()
PLAN = s.ROOT / "docs/paper/acg2027/exchange/runtime-plan.md"
AUDIT = s.AUDIT / "replay.json"
HARNESS = s.JS.with_name("acg_verify_gjs.js")
CONVERT = s.JS.with_name("acg_runtime_inputs.mjs")
OUT = s.ROOT / "results/research/acg-exchange"
LOCAL = s.ROOT / "runs/research/acg-exchange/runtime"
CACHE = s.ROOT / ".cache/polytrack/0.6.3"
PHASES = ("initial", "choices", "all")
GJS = "gjs"


def join(*args):
    return "/".join(map(str, args))


def signed():
    assert s.digest(PLAN) == "e8e238fc68d23a9e18d4ae0c93479693998f3a716695fcfd07647ed70086c577"
    assert s.digest(AUDIT) == "645657538114a8753e6d34af70b2fd36f6a55bbfd2b8d885e961cb27a98905b7"
    return {
        str(p.relative_to(s.ROOT)): s.digest(p)
        for p in (
            HERE,
            PLAN,
            PLAN.with_name("immediate-plan.md"),
            AUDIT,
            HARNESS,
            CONVERT,
            s.JS,
            s.JS.with_name("transcript.mjs"),
            s.JS.with_name("polysim.mjs"),
        )
    }


def ledger(phase="all", private=False):
    """Read the reduced observations. Add private encodings only during acquisition."""
    meta = s.read(AUDIT)
    rows = []
    for name, track in sorted(meta["tracks"].items()):
        if private:
            assert s.digest(CACHE / "tracks" / (name + ".json")) == track["sha256"]
            source = s.read(s.ROOT / "runs/tas" / (name + ".json"))
            assert source["source_commit"] == meta["tas_commit"]
            assert [r["frames"] for r in source["entries"]] == [r["frames"] for r in track["tas"]]
        for i, item in enumerate(track["tas"]):
            for offset in (0, -1, 1):
                ident = join("tas", name, i, offset)
                row = dict(id=ident, track=name, group="tas", finish=item["frames"], offset=offset, digest=None)
                if private:
                    row["replay"] = source["entries"][i]["recording"]
                rows.append(row)
    assert len(rows) == 111

    def searched(group, path):
        export = s.read(path)
        for r in export["rows"]:
            name = r["track"]
            if group == "dev" and r["scheme"] not in ("standard", "once"):
                continue
            if r.get("control") or r["finish_ms"] is None:
                continue
            if group == "transfer":
                job = (name, r["rep"], r["scheme"])
            elif group in ("release", "editable", "immediate"):
                job = (name, r["seed"], r["worker"], r["receiver"], r["h"], r["mode"])
            else:
                job = (name, r["seed"], r["worker"], r["scheme"])
            assert r["verified"] and re.fullmatch("[0-9a-f]{64}", r["input_sha256"])
            row = dict(
                id=join(group, *job), track=name, group=group, finish=r["finish_ms"], offset=0, digest=r["input_sha256"]
            )
            if private:
                raw = s.read(s.path_for(group, *(job[:-1] if group == "dev" else job)))
                seal = export.get("provenance", export)["manifest_sha256"]
                assert raw["manifest_sha256"] == seal
                if group == "dev":
                    (equal,) = (a for a in raw["rows"] if a["scheme"] == job[-1])
                else:
                    equal = raw["row"]
                assert r == {k: v for k, v in equal.items() if k != "recording"}
                row["replay"] = equal["recording"]
            rows.append(row)

    searched("dev", s.OUT / "development.json")
    searched("transfer", s.OUT / "transfer.json")
    assert Counter(r["group"] for r in rows) == dict(tas=111, dev=313, transfer=110)
    for name in s.DEV:
        for pair in s.read(OUT / ("late-" + name + ".json"))["results"]:
            k = (name, pair["seed"], pair["worker"])
            for cut in pair["stages"]:
                for q in cut["trials"]:
                    if q["receiver"] == q["donor"] or q["finish"] is None:
                        continue
                    rows.append(
                        dict(
                            id=join("late", *k, cut["cut"], q["receiver"]),
                            track=name,
                            group="late",
                            finish=q["finish"],
                            offset=0,
                            digest=q["digest"],
                            cut=cut["cut"],
                            receiver=join("dev", *k, q["receiver"]),
                            donor=join("dev", *k, q["donor"]),
                        )
                    )
    if phase != "initial":
        searched("departure", OUT / "departure.json")
        for name in s.DEV:
            for pair in s.read(OUT / ("edited-" + name + ".json"))["cases"]:
                k = (name, pair["seed"], pair["worker"])
                once = join("dev", *k, "once")
                forced = join("departure", *k, "forced")
                for tag, a, b in (("once", forced, once), ("forced", once, forced)):
                    q = pair[tag]["cross"]
                    if q["finish"] is not None:
                        rows.append(
                            dict(
                                id=join("edited", *k, tag),
                                track=name,
                                group="edited",
                                finish=q["finish"],
                                offset=0,
                                digest=q["digest"],
                                cut=pair["b"],
                                receiver=a,
                                donor=b,
                            )
                        )
    if phase == "all":
        for group in ("release", "editable", "immediate"):
            searched(group, OUT / (group + ".json"))
    assert len({r["id"] for r in rows}) == len(rows)
    return rows


def key(row):
    if row["group"] == "tas":
        return row["id"]
    return join(row["track"], row["finish"], row["digest"])


def prepare(rows):
    """The original TAS requests remain separate from deduplicated search results."""
    by_track = defaultdict(list)
    for row in rows:
        if row["group"] != "tas":
            by_track[row["track"]].append(row)
    encoded = {}
    for track, batch in sorted(by_track.items()):
        result = s.node(CONVERT, track, payload=batch)
        for q, r in zip(result, batch, strict=True):
            assert q["id"] == r["id"]
            encoded[r["id"]] = q["recording"]
    requests = {}
    for r in rows:
        recording = r["replay"] if r["group"] == "tas" else encoded[r["id"]]
        requests.setdefault(key(r), dict(recording=recording, target=r["finish"] + r["offset"]))
    return requests


def runtime():
    ldd = subprocess.check_output(["ldd", shutil.which(GJS)], text=True)
    shared = [Path(p).resolve() for p in re.findall(r"=> (/\S+)", ldd) if "libmozjs" in p or "libgjs." in p]
    assert len(shared) == 2
    files = [Path(shutil.which(GJS)), *shared]
    return dict(
        version=subprocess.check_output([GJS, "--version"], text=True).strip(),
        files={f.name: s.digest(f) for f in files},
        source=signed(),
    )


def call_worker(folder, track, requests):
    result = subprocess.run(
        ["nice", "-n", "9", GJS, HARNESS, folder, track],
        cwd=s.ROOT,
        input=json.dumps(requests),
        capture_output=True,
        text=True,
        timeout=90 + len(requests) * 10,
        check=False,
    )
    if result.returncode != 0 or result.stderr:
        # Diagnostics go only to the private run log. Do not echo serialized inputs.
        raise RuntimeError((track, result.returncode, result.stderr[:500]))
    response = json.loads(result.stdout)
    values = response["values"]
    assert response["gjs"] == 18002
    assert len(values) == len(requests) and all(type(v) is bool for v in values)
    return values


def collect(phase, jobs):
    identity = runtime()
    manifest = s.read(AUDIT)
    assert all(s.digest(CACHE / k) == v for k, v in manifest["engine"].items())
    rows = ledger(phase, private=True)
    requests = prepare(rows)
    by_track = defaultdict(list)
    for r in rows:
        by_track[r["track"]].append(key(r))

    def check_batch(track, ids):
        batch = [requests[k] for k in ids]
        digests = [hashlib.sha256(q["recording"].encode()).hexdigest() for q in batch]
        labels = [dict(id=k, encoding=d) for k, d in zip(ids, digests, strict=True)]
        file = LOCAL / (hashlib.sha256(json.dumps(labels, sort_keys=True).encode()).hexdigest() + ".json")
        if not file.exists():
            start = s.now()
            for attempt in range(3):
                try:
                    flags = call_worker(CACHE, track, batch)
                except (RuntimeError, subprocess.TimeoutExpired) as exc:
                    print(
                        s.now(),
                        "Incomplete verification batch",
                        track,
                        len(ids),
                        attempt + 1,
                        str(exc)[:520],
                        flush=True,
                    )
                    if attempt == 2:
                        raise
                else:
                    break
            s.write(file, dict(runtime=identity, labels=labels, flags=flags, start=start, end=s.now()))
        prior = s.read(file)
        assert identity == prior["runtime"] and prior["labels"] == labels
        return [dict(**lab, accepted=v) for lab, v in zip(labels, prior["flags"], strict=True)]

    tasks = []
    for track, ids in by_track.items():
        # Stable groups allow validated batches to resume as new experiments conclude.
        used = set()
        track_rows = [r for r in rows if r["track"] == track]
        for groups in (
            ("tas",),
            ("dev", "transfer", "late"),
            ("departure", "edited"),
            ("release", "editable", "immediate"),
        ):
            items = list(dict.fromkeys(key(r) for r in track_rows if r["group"] in groups and key(r) not in used))
            used.update(items)
            for i in range(0, len(items), 24):
                tasks.append((track, items[i : i + 24]))
        assert used == set(ids)
    output = []
    print(s.now(), len(tasks), "batches for", len(requests), "checks", flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        pending = [pool.submit(check_batch, *task) for task in tasks]
        try:
            for i, item in enumerate(concurrent.futures.as_completed(pending), 1):
                output.extend(item.result())
                print(s.now(), i, "/", len(tasks), len(output), "checks complete", flush=True)
        except Exception:
            for future in pending:
                future.cancel()
            raise
    assert len(output) == len(requests)
    assert runtime() == identity
    path = (OUT / "runtime.json") if phase == "all" else (LOCAL / f"{phase}.json")
    s.write(path, dict(runtime=identity, results=sorted(output, key=lambda r: r["id"])))
    return path


def summarize(rows, records):
    assert len({key(r) for r in rows}) == len(records)
    assert set(records) == {key(r) for r in rows}
    tas = {k: dict(n=0, accepted=0) for k in (-1, 0, 1)}
    counts = {}
    seen = set()
    for r in rows:
        k = key(r)
        z = records[k]
        assert z["id"] == k and re.fullmatch("[0-9a-f]{64}", z["encoding"])
        assert type(z["accepted"]) is bool
        if r["group"] == "tas":
            box = tas[r["offset"]]
        else:
            seen.add(k)
            box = counts.setdefault(r["group"], dict(n=0, accepted=0))
        box["n"] += 1
        box["accepted"] += z["accepted"]
    return dict(
        original=tas,
        by_group=counts,
        observations=sum(q["n"] for q in counts.values()),
        distinct=len(seen),
        accepted=sum(records[k]["accepted"] for k in seen),
        checks=len(records),
    )


def analyze(path, phase="all", write=False):
    data = s.read(path)
    assert data["runtime"]["source"] == signed()
    assert data["runtime"]["version"] == "gjs 1.80.2"
    assert any(k.startswith("libmozjs-115.") for k in data["runtime"]["files"])
    records = {r["id"]: r for r in data["results"]}
    assert len(records) == len(data["results"])
    entries = ledger(phase)
    summary = summarize(entries, records)
    print(json.dumps(summary, sort_keys=True))
    if phase == "all":
        if __package__:
            from .acg_exchange import record
        else:
            from acg_exchange import record
        matches = [
            dict(
                id=r["id"],
                track=r["track"],
                group=r["group"],
                target=r["finish"] + r["offset"],
                offset=r["offset"],
                check=key(r),
                accepted=int(records[key(r)]["accepted"]),
            )
            for r in entries
        ]
        record("runtime_cases.csv", matches, write)
        record("runtime_summary.json", summary, write)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--collect", action="store_true", help="Use the private cache and local GJS.")
    cli.add_argument("--phase", choices=PHASES, default="all")
    cli.add_argument("--jobs", type=int, default=1)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    assert args.jobs > 0
    if args.collect:
        destination = collect(args.phase, args.jobs)
    else:
        assert args.phase == "all"
        destination = OUT / "runtime.json"
    analyze(destination, args.phase, args.write)
