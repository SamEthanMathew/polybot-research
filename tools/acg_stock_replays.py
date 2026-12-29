"""Replay successful recordings from the expanded studies in the stock offline worker.

verify() and "check" require only the reduced results. The author-only commands
seal, run and audit require the private source data and a local GJS installation.
"""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import time
from collections import Counter, defaultdict
from pathlib import Path

if __package__:
    from .acg_report_io import DOC, OUT, ROOT, read, require, sha
else:
    from acg_report_io import DOC, OUT, ROOT, read, require, sha

SOURCES = {
    "short": ("short-panel",),
    "fallback": ("fallback/controls", "fallback/empty"),
    "placement": ("placement/controls", "placement/switches"),
    "layouts": ("layouts/generation", "layouts/qualification", "layouts/recovery"),
    "restarts": ("restarts/baseline", "restarts/fresh"),
}
RAW = ROOT / "runs/research/acg-followup"
PLAN = DOC / "stock-replay/protocol.md"
HARNESS = ROOT / "tools/polysim/acg_verify_gjs.js"
CACHE = ROOT / ".cache/polytrack/0.6.3"
BATCH = 8
OFFSETS = (0, -1, 1)


def select(phase, data, raw):
    if phase == "layouts/qualification":
        return (data if raw else data["qualification"])["full"]
    return [data]


def hash_list(names):
    return hashlib.sha256(json.dumps(names, separators=(",", ":"), sort_keys=True).encode()).hexdigest()


def inventory(group, private=False, roots=None):
    roots = roots or (RAW, OUT)
    raw, reduced = roots
    counts = Counter()
    encoded = defaultdict(dict)
    checksums = {}
    files = []
    for phase in SOURCES[group]:
        path = reduced / phase / "results.json"
        result = read(path)
        checksums[phase] = sha(path)
        files.append(path)
        require(result["completed"] and result["study"] == phase, "unexpected result inventory")
        if private:
            ledger = raw / phase / "dispatch.json"
            order = read(ledger)
            files.extend([ledger, raw / phase / "manifest.json"])
            require(order["result_sha256"] == checksums[phase] and order["completed"], "incomplete private phase")
            require(order["manifest_sha256"] == result["manifest_sha256"] == sha(files[-1]), "incorrect private seal")
            require(len(order["jobs"]) == len(result["jobs"]), "private schedule length")
        for i, job in enumerate(result["jobs"]):
            entries = select(phase, job, False)
            require(job["status"] == "completed", "unfinished job")
            if private:
                entry = order["jobs"][i]
                src = raw / phase / f"job-{i:04d}.json"
                require(entry["private_sha256"] == sha(src) and entry["status"] == "completed", "private input changed")
                stored = read(src)
                require(stored["job"] == job["job"] == entry["job"], "source order")
                require(stored["manifest_sha256"] == result["manifest_sha256"], "source identity")
                values = select(phase, stored["data"], True)
                require(len(values) == len(entries), "incomplete private output")
                files.append(src)
            for n, p in enumerate(entries):
                r = p["row"]
                if private:
                    local = values[n]["row"]
                    require({k: v for k, v in local.items() if k != "recording"} == r, "private/public mismatch")
                    require(("recording" in local) == (r["finish_ms"] is not None), "unexpected tape status")
                if r["finish_ms"] is None:
                    require(r["terminal"] != "finish" and not r["verified"], "unverified finish")
                    continue
                require(
                    r["terminal"] == "finish" and r["verified"] and p["verification"]["fresh_process_verified"],
                    "missing successful verification",
                )
                key = (r["track"], r["finish_ms"], r["input_sha256"])
                require(
                    isinstance(key[1], int) and key[1] > 1 and re.fullmatch(r"[a-f0-9]{64}", key[2]), "bad identity"
                )
                counts[key] += 1
                if private:
                    tape = local["recording"]
                    require(isinstance(tape, str) and tape, "missing private recording")
                    fingerprint = hashlib.sha256(tape.encode()).hexdigest()
                    require(encoded[key].setdefault(fingerprint, tape) == tape, "encoding collision")
    by_track = defaultdict(list)
    for key in sorted(counts):
        by_track[key[0]].append(key)
    batches = {
        (track, i // BATCH): keys[i : i + BATCH] for track, keys in by_track.items() for i in range(0, len(keys), BATCH)
    }
    if not batches:
        # A completed experiment can yield no successes. This is a single inventory check, no stock request.
        batches[("empty", 0)] = []
    params = dict(
        max_workers=3,
        plan_sha256=sha(PLAN),
        harness_sha256=sha(HARNESS),
        results=checksums,
        identities=len(counts),
        successes=sum(counts.values()),
        schedule_sha256=hash_list(list(batches.items())),
        offsets=list(OFFSETS),
        batch_size=BATCH,
    )
    return batches, counts, encoded, params, files


def check_response(job, keys, data, counts, encoded=None):
    rows = data["verdicts"]
    if not keys:
        require(
            job == ("empty", 0) and not counts and data == {"gjs": None, "verdicts": [], "requests": 0, "worker_ms": 0},
            "bad empty inventory",
        )
        return data
    require(data["gjs"] == 18002 and data["worker_ms"] > 0, "incompatible runtime response")
    expected = Counter()
    previous = -1
    for verdict in rows:
        k = (job[0], verdict["frame"], verdict["input_sha256"])
        require(k in keys and keys.index(k) >= previous, "unexpected response identity or order")
        previous = keys.index(k)
        answers = verdict["answers"]
        require(
            len(answers) == 3 and all(type(v) is bool for v in answers) and answers == [True, False, False],
            "unexpected stock response, inspect restricted job",
        )
        require(expected[k] == verdict["variant"], "encoding sequence changed")
        expected[k] += 1
    require(data["requests"] == 3 * len(rows), "wrong request count")
    for k in keys:
        require(0 < expected[k] <= counts[k], "missing or extra identity")
        if encoded is not None:
            require(expected[k] == len(encoded[k]), "unverified encoding")
    return data


def private_setup(group):
    if __package__:
        from . import acg_fixed_runs as x
    else:
        import acg_fixed_runs as x

    batches, counts, encoded, params, files = inventory(group, private=True)
    exe = Path(shutil.which("gjs")).resolve()
    require(subprocess.check_output([exe, "--version"], text=True).strip() == "gjs 1.80.2", "wrong GJS version")
    libraries = re.findall(r"=> (/\S+)", subprocess.check_output(["ldd", exe], text=True))
    required = [Path(p).resolve() for p in libraries if "libgjs." in p or "libmozjs" in p]
    require(len(required) == 2, "wrong GJS library inventory")
    tracks = sorted({k[0] for k in counts})
    deps = [
        Path(__file__),
        ROOT / "tools/acg_report_io.py",
        PLAN,
        HARNESS,
        exe,
        *required,
        *x.baseline_files(tracks),
        *files,
    ]
    folder = f"stock-replay/{group}"
    study = x.FixedStudy(folder, x.make_manifest(folder, list(batches), deps, **params))

    def acquire(job):
        if not batches[job]:
            return dict(gjs=None, verdicts=[], requests=0, worker_ms=0)
        requests, keys = [], []
        for k in batches[job]:
            for j, tape in enumerate(encoded[k].values()):
                keys.append(dict(frame=k[1], input_sha256=k[2], variant=j))
                requests.extend(dict(target=k[1] + o, recording=tape) for o in OFFSETS)
        start = time.monotonic()
        p = subprocess.run(
            ["nice", "-n", "8", exe, HARNESS, CACHE, job[0]],
            cwd=ROOT,
            text=True,
            input=json.dumps(requests),
            capture_output=True,
            timeout=120 + 20 * len(requests),
            check=True,
        )
        require(not p.stderr, "stock verifier produced a diagnostic")
        result = json.loads(p.stdout)
        require(len(result["values"]) == len(requests), "incomplete stock response")
        for i, k in enumerate(keys):
            k["answers"] = result["values"][i * 3 : i * 3 + 3]
        return dict(
            gjs=result["gjs"], verdicts=keys, requests=len(requests), worker_ms=round(1000 * (time.monotonic() - start))
        )

    def validate(job, data):
        return check_response(job, batches[job], data, counts, encoded)

    def audit(records):
        require([tuple(e["job"]) for e in records] == list(batches), "wrong batch order")
        require(sum(e["requests"] for e in records) == 3 * sum(map(len, encoded.values())), "incorrect total requests")

    return study, acquire, validate, audit


def verify_group(group, local=False):
    batches, counts, _, params, _ = inventory(group)
    folder = f"stock-replay/{group}"
    target = OUT / folder / "results.json"
    result = read(target)
    require(result["completed"] and result["parameters"] == params and result["study"] == folder, "wrong stock ledger")
    require([tuple(e["job"]) for e in result["jobs"]] == list(batches), "wrong batch keys")
    for item in result["jobs"]:
        key = tuple(item["job"])
        require(item["status"] == "completed" and item["wall_ms"] >= 0, "incomplete stock job")
        response = {k: item[k] for k in ("gjs", "worker_ms", "requests", "verdicts")}
        require(set(item) == set(response) | {"job", "status", "wall_ms"}, "unrecognized public fields")
        check_response(key, batches[key], response, counts)
    if local:
        study, _, validate, audit = private_setup(group)
        seal = study.check(full=True)
        dispatch = read(study.ledger)
        require(
            dispatch["completed"] and dispatch["manifest_sha256"] == seal == result["manifest_sha256"], "stock seal"
        )
        require(sha(target) == dispatch["result_sha256"], "corrupted public stock ledger")
        for i, (e, entry) in enumerate(zip(result["jobs"], dispatch["jobs"], strict=True)):
            raw = read(study.row_path(i))
            require(
                entry["private_sha256"] == sha(study.row_path(i)) and raw["job"] == e["job"] == entry["job"],
                "stock row",
            )
            require(raw["manifest_sha256"] == seal, "incorrect stock seal")
            require(
                e
                == dict(
                    job=raw["job"],
                    status="completed",
                    wall_ms=entry["wall_ms"],
                    **validate(tuple(e["job"]), raw["data"]),
                ),
                "stock result mismatch",
            )
        audit(result["jobs"])
    return dict(
        successes=sum(counts.values()),
        groups=len(counts),
        encodings=sum(len(r["verdicts"]) for r in result["jobs"]),
        requests=sum(r["requests"] for r in result["jobs"]),
        worker_ms=sum(r["worker_ms"] for r in result["jobs"]),
        sha256=sha(target),
    )


def verify():
    return {group: verify_group(group) for group in SOURCES}


def main():
    if not __debug__:
        raise RuntimeError("Use Python with assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["seal", "run", "audit", "check"])
    parser.add_argument("group", choices=SOURCES, nargs="?")
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    if args.action in ("check", "audit"):
        for name in [args.group] if args.group else SOURCES:
            print(name, verify_group(name, local=args.action == "audit"))
        return
    require(args.group in SOURCES, "select a source group")
    study, acquire, validate, audit = private_setup(args.group)
    if args.action == "seal":
        study.seal()
    else:
        study.run(acquire, validate, audit, args.workers)


if __name__ == "__main__":
    main()
