"""Independent worker replies for every successful immediate pass and additional tail."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from collections import defaultdict
from importlib.metadata import version
from pathlib import Path

import acg_browser_inventory as native
import acg_browser_worker as chrome
import acg_stock_replays as stock
from acg_report_io import DOC, OUT, ROOT, read, require, sha

GROUPS = ("immediate", "finish")
BATCH = 8
STEPS = (0, -1, 1)
ARMS = ("aligned", "standard", "extra")


def group_paths(group):
    require(group in GROUPS, "unknown verification group")
    phase = "layouts/verify-" + group
    parent = OUT / "layouts" / group / "results.json"
    plan = DOC / "layouts" / ("incumbent-plan.md" if group == "immediate" else "finish-plan.md")
    return phase, parent, plan


def successes(group, row):
    if group == "immediate":
        if row["finish_ms"] is not None:
            require(row["verified"] is True, "unverified attempt")
            yield "now", row["finish_ms"], row["input_sha256"], row
    elif not row.get("empty"):
        for key in ARMS:
            r = row[key]
            if r and r["endpoint"]["finished"]:
                require(r["verification"]["game_verified"], "unverified extension")
                end = r["endpoint"]
                yield key, end["frame"], end["input_sha256"], r


def inventory(group, private=False):
    phase, parent, plan = group_paths(group)
    history = read(parent)
    require(history["completed"] and history["study"] == "layouts/" + group, "wrong ledger")
    supplied = [parent, plan]
    records = defaultdict(list)
    private_items = {}
    if private:
        raw = stock.RAW / "layouts" / group
        order = read(raw / "dispatch.json")
        require(order["completed"] and order["result_sha256"] == sha(parent), "wrong parent")
        require(order["manifest_sha256"] == history["manifest_sha256"] == sha(raw / "manifest.json"), "changed parent")
        supplied.extend((raw / "dispatch.json", raw / "manifest.json"))
    for idx, e in enumerate(history["jobs"]):
        row = e["row"]
        require(e["status"] == "completed", "unfinished input")
        if private:
            f = raw / f"job-{idx:04d}.json"
            previous = order["jobs"][idx]
            require(previous["private_sha256"] == sha(f) and previous["job"] == e["job"], "changed name or source")
            saved = read(f)
            require(
                saved["manifest_sha256"] == history["manifest_sha256"] and saved["job"] == e["job"], "wrong private row"
            )
            local = saved["data"]["row"] if group == "immediate" else saved["data"]
            supplied.append(f)
        for arm, frame, digest, entry in successes(group, row):
            record = f"{idx}/{arm}"
            require(re.fullmatch(r"[0-9a-f]{64}", digest) and frame > 1, "invalid success")
            if private:
                original = local if arm == "now" else local[arm]
                require(entry == {k: v for k, v in original.items() if k != "recording"}, "record mismatch")
                tape = original["recording"]
                require(isinstance(tape, str) and tape, "missing payload")
                if arm != "now":
                    require(hashlib.sha256(tape.encode()).hexdigest() == entry["recording_sha256"], "invalid encoding")
                private_items[record] = tape
            records[e["job"][0]].append((record, frame, digest))
    batches = {
        (t, i // BATCH): items[i : i + BATCH]
        for t, items in sorted(records.items())
        for i in range(0, len(items), BATCH)
    }
    if not batches:
        batches[("empty", 0)] = []
    return (
        phase,
        batches,
        private_items,
        supplied,
        dict(
            plan_sha256=sha(plan),
            parent_sha256=sha(parent),
            max_workers=2,
            batch=BATCH,
            offsets=list(STEPS),
            labels=sum(map(len, batches.values())),
        ),
    )


def validate(keys, data):
    require(set(data) == {"gjs", "browser"}, "unknown dual response")
    native.validate([(k, t) for k, t, _ in keys], data["browser"])
    g = data["gjs"]
    require(set(g) == {"version", "elapsed_ms", "answers"}, "GJS fields")
    require(len(g["answers"]) == 3 * len(keys) and all(type(v) is bool for v in g["answers"]), "GJS response count")
    if keys:
        require(g["version"] == 18002 and g["elapsed_ms"] > 0, "GJS version")
    else:
        require(g["version"] is None and not g["elapsed_ms"], "empty GJS response")
    return dict(data, ids=[k for k, _, _ in keys])


def prepare(group):
    import acg_fixed_runs as x
    from playwright._impl._driver import compute_driver_executable

    phase, jobs, tapes, deps, params = inventory(group, private=True)
    exe = Path(shutil.which("gjs")).resolve()
    require(subprocess.check_output([exe, "--version"], text=True).strip() == "gjs 1.80.2", "wrong GJS")
    require(version("playwright") == native.PLAYWRIGHT, "wrong Playwright")
    libs = re.findall(r"=> (/\S+)", subprocess.check_output(["ldd", exe], text=True))
    runtime = [Path(p).resolve() for p in libs if "libgjs." in p or "libmozjs" in p]
    require(len(runtime) == 2, "GJS libraries")
    tracks = sorted({t for (t, _), v in jobs.items() if v})
    archive = read(ROOT / "results/research/acg-audit/replay.json")
    for item, identity in archive["engine"].items():
        require(sha(chrome.CACHE / item) == identity, "engine changed")
    for t in tracks:
        require(sha(chrome.CACHE / "tracks" / (t + ".json")) == archive["tracks"][t]["sha256"], "track changed")
    deps.extend(
        [
            Path(__file__),
            ROOT / "tools/acg_report_io.py",
            ROOT / "tools/acg_layout_generate.py",
            Path(native.__file__),
            Path(chrome.__file__),
            Path(stock.__file__),
            stock.HARNESS,
            stock.PLAN,
            native.PLAN,
            exe,
            *runtime,
            *map(Path, compute_driver_executable()),
            chrome.CHROME,
            Path("/usr/lib/x86_64-linux-gnu/libseccomp.so.2"),
            ROOT / "tools/acg_browser_message.js",
            *x.baseline_files(tracks),
        ]
    )
    study = x.FixedStudy(phase, x.make_manifest(phase, list(jobs), deps, **params))

    def acquire(job):
        batch = [dict(recording=tapes[i], target=t + offset) for i, t, _ in jobs[job] for offset in STEPS]
        if not batch:
            return dict(
                gjs=dict(version=None, elapsed_ms=0, answers=[]),
                browser=dict(chrome=None, assets=[], ready=False, restricted=False, elapsed_ms=0, answers=[]),
            )
        args = dict(cwd=ROOT, capture_output=True, text=True, check=True, timeout=1200, input=json.dumps(batch))
        t0 = time.monotonic()
        proc = subprocess.run(["nice", "-n", "8", exe, stock.HARNESS, stock.CACHE, job[0]], **args)
        require(not proc.stderr, "unexpected GJS diagnostic")
        out = json.loads(proc.stdout)
        g = dict(version=out["gjs"], elapsed_ms=round(1000 * (time.monotonic() - t0)), answers=out["values"])
        shell = subprocess.run(["nice", "-n", "12", sys.executable, "-B", chrome.__file__, job[0]], **args)
        return dict(gjs=g, browser=json.loads(shell.stdout))

    def check(job, data):
        return validate(jobs[job], data)

    def end(entries):
        require([tuple(e["job"]) for e in entries] == list(jobs), "changed order")

    return study, acquire, check, end


def verify(group):
    phase, batches, _, _, params = inventory(group)
    r = read(OUT / phase / "results.json")
    require(r["study"] == phase and r["completed"] and r["parameters"] == params, "wrong runtime record")
    mismatches = []
    totals = {"gjs": [0, 0, 0], "browser": [0, 0, 0]}
    identities = set()
    for (job, keys), v in zip(batches.items(), r["jobs"], strict=True):
        require(tuple(v["job"]) == job and v["status"] == "completed", "runtime order")
        row = validate(keys, {k: v[k] for k in totals})
        require(row["ids"] == v["ids"], "case order")
        for j, (k, t, s) in enumerate(keys):
            identities.add((job[0], t, s))
            for backend, n in totals.items():
                a = v[backend]["answers"][3 * j : 3 * j + 3]
                for i, decision in enumerate(a):
                    n[i] += int(decision)
                    if decision != (i == 0):
                        mismatches.append(dict(backend=backend, id=k, offset=STEPS[i], accepted=decision))
    return dict(total=params["labels"], distinct=len(identities), responses=totals, mismatches=mismatches)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "run", "audit", "check"))
    parser.add_argument("group", choices=GROUPS)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    if args.action == "check":
        print(verify(args.group))
    else:
        run, acquire, check, end = prepare(args.group)
        if args.action == "seal":
            run.seal()
        elif args.action == "run":
            run.run(acquire, check, end, workers=args.workers)
        else:
            from acg_layout_generate import check_private

            check_private(run, check, end)
            print(verify(args.group))
