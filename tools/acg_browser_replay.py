"""Dispatch private verifier checks in Chrome. Public verification uses acg_browser_inventory only."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

import acg_browser_inventory as rows
import acg_browser_worker as worker
import acg_fixed_runs as fixed
import acg_stock_replays as stock
from acg_report_io import ROOT, read, require, sha

HELPER = ROOT / "tools/acg_browser_inputs.mjs"
SHELL = ROOT / "tools/acg_browser_worker.py"
RAW = fixed.RAW
BRIDGE = ROOT / "runs/research/summer-5/inbrowser"
ORIGINAL_MODULES = """
acg_clock_runs acg_cut_runs acg_deadline_runs acg_departure_runs acg_editable_runs
acg_exchange acg_exchange_validation acg_immediate_runs acg_penalty_export acg_penalty_runs
acg_release_runs acg_runtime_checks acg_transfer_repeat acg_transfer_runs
""".split()


def text_digest(tape):
    return hashlib.sha256(tape.encode()).hexdigest()


def bridge(files):
    reports = [BRIDGE / "wr" / "report.json", BRIDGE / "m1-c128-seed3" / "report.json"]
    files.extend(reports)
    samples = []
    for i, f in enumerate(reports):
        a = read(f)
        file = ROOT / a["result_file"]
        require(file in (BRIDGE / "wr-input.json", BRIDGE.parent / "phase3/study/m1-c128-seed3.json"), "earlier source")
        files.append(file)
        x = read(file)
        n = x["final_frames"]
        require(n == a["headless_frames"] == (49815, 49723)[i] and a["bridge_finish_tick"] == n + 300, "bridge times")
        require(a["bridge_finished"] is False and a["lr_ticks_remapped"] == (0, 122)[i], "bridge control report")
        samples.append(dict(frames=n, recording=x["final_recording"]))
    original = ROOT / "runs/leaderboard/summer-5-top50.json"
    files.append(original)
    require(read(original)["entries"][0]["recording"] == samples[0]["recording"], "reference identity")
    extra = fixed.node(HELPER, samples)
    require(extra["changed"] == [0, 122] and extra["remapped"] != samples[1]["recording"], "neutral steering control")
    return {
        k: v
        for k, v in zip(
            ("bridge/" + k for k in rows.BRIDGE), [s["recording"] for s in samples] + [extra["remapped"]], strict=True
        )
    }


def earlier(files):
    import acg_exchange_validation as extra
    import acg_runtime_checks as old

    files.extend([HELPER, *(ROOT / "tools" / (name + ".py") for name in ORIGINAL_MODULES)])
    old.s.NODE = str(fixed.NODE)
    fingerprints, _ = rows.historical()
    output = {}
    # The original private converters check all stored rows against the historical inputs.
    for mod in [None, *extra.TASKS.values()]:
        batch = old.ledger(private=True) if mod is None else extra.entries(mod, private=True)
        for name, v in old.prepare(batch).items():
            if name.startswith("tas/"):
                name = name.rsplit("/", 1)[0]
            encoded = v["recording"]
            require(text_digest(encoded) == fingerprints[name], "different original encoded recording")
            require(output.setdefault(name, encoded) == encoded, "conflicting encoding")
    require(output.keys() == fingerprints.keys(), "earlier coverage")
    output.update(bridge(files))
    return output


def recent(group, files):
    if group == "extension":
        import acg_tail_validation as tail

        files.extend([Path(tail.__file__), Path(tail.checks.__file__), tail.checks.PHASE_B])
        public = read(tail.checks.PHASE_B)
        raw = RAW / "extension-tail/extend"
        order = read(raw / "dispatch.json")
        files.extend([raw / "dispatch.json", raw / "manifest.json"])
        require(order["completed"] and order["result_sha256"] == sha(tail.checks.PHASE_B), "extension ledger")
        output = {}
        for i, (r, m) in enumerate(zip(public["jobs"], order["jobs"], strict=True)):
            path = raw / f"job-{i:04d}.json"
            files.append(path)
            require(sha(path) == m["private_sha256"], "late recording source")
            private = read(path)
            require(private["job"] == m["job"] == r["job"], "extension order")
            for a in tail.checks.ARMS:
                end = r[a]["endpoint"]
                if not end["finished"]:
                    continue
                k = rows.identifier(r["job"][0], end["frame"], end["input_sha256"], 0)
                local = private["data"][a]["endpoint"]
                require({field: v for field, v in local.items() if field != "recording"} == end, "extension endpoint")
                require(output.setdefault(k, local["recording"]) == local["recording"], "late identity")
        return output
    stock.verify_group(group)
    _, _, encodings, _, dependencies = stock.inventory(group, private=True)
    files.extend(dependencies)
    return {rows.identifier(*k, i): tape for k, bank in encodings.items() for i, tape in enumerate(bank.values())}


def setup(group):
    from playwright._impl._driver import compute_driver_executable

    labels, jobs, params, files = rows.inventory(group)
    node, driver = compute_driver_executable()
    files.extend(
        [
            Path(node),
            Path(driver),
            Path(__file__),
            Path(rows.__file__),
            Path(stock.__file__),
            ROOT / "tools/acg_report_io.py",
            rows.PLAN,
            SHELL,
            ROOT / "tools/acg_browser_message.js",
            worker.CHROME,
            Path("/usr/lib/x86_64-linux-gnu/libseccomp.so.2"),
        ]
    )
    require(version("playwright") == rows.PLAYWRIGHT, "Playwright version")
    active = {t for t, _ in labels.values()}
    files.extend(fixed.baseline_files(active))
    meta = read(ROOT / "results/research/acg-audit/replay.json")
    for name, d in meta["engine"].items():
        require(sha(worker.CACHE / name) == d, "unexpected engine asset")
    for t in active:
        require(sha(worker.CACHE / "tracks" / f"{t}.json") == meta["tracks"][t]["sha256"], "unexpected track")
    pool = earlier(files) if group == "history" else recent(group, files)
    require(pool.keys() == labels.keys(), "browser input inventory")
    require(all(isinstance(v, str) and v for v in pool.values()), "invalid encoding")
    signature = stock.hash_list(sorted((k, text_digest(v)) for k, v in pool.items()))
    folder = "browser/" + group
    manifest = fixed.make_manifest(folder, list(jobs), files, **params)
    manifest["encoding_inventory_sha256"] = signature
    study = fixed.FixedStudy(folder, manifest)

    def launch(job):
        track = job[0]
        batch = [dict(recording=pool[k], target=frame + offset) for k, frame in jobs[job] for offset in rows.OFFSETS]
        if not batch:
            return dict(chrome=None, assets=[], ready=False, restricted=False, elapsed_ms=0, answers=[])
        proc = subprocess.run(
            ["nice", "-n", "12", sys.executable, "-B", SHELL, track],
            cwd=ROOT,
            capture_output=True,
            timeout=1200,
            input=json.dumps(batch),
            text=True,
            check=True,
        )
        return json.loads(proc.stdout)

    def validate(job, result):
        return rows.validate(jobs[job], result)

    def check(entries):
        require([tuple(x["job"]) for x in entries] == list(jobs), "invalid browser jobs")
        require(sum(len(x["answers"]) for x in entries) == 3 * len(labels), "incomplete browser records")

    return study, launch, validate, check


def audit(group):
    study, _, validate, check = setup(group)
    digest = study.check(full=True)
    obj = read(study.target)
    private = read(study.ledger)
    require(obj["manifest_sha256"] == digest == private["manifest_sha256"], "changed browser inputs")
    require(private["result_sha256"] == sha(study.target) and private["completed"], "unpublished browser ledger")
    for i, (row, spec) in enumerate(zip(obj["jobs"], private["jobs"], strict=True)):
        path = study.row_path(i)
        require(sha(path) == spec["private_sha256"], "raw response provenance")
        r = read(path)
        require(r["job"] == row["job"] == spec["job"] and digest == r["manifest_sha256"], "browser raw job")
        data = validate(tuple(row["job"]), r["data"])
        require(
            dict(job=row["job"], wall_ms=spec["wall_ms"], status="completed", **data) == row, "changed browser response"
        )
    check(obj["jobs"])
    return rows.verify_group(group)


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions in the checks.")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("seal", "start", "run", "check", "audit"))
    p.add_argument("group", choices=rows.GROUPS)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    os.chdir(ROOT)
    if a.action in ("check", "audit"):
        print(audit(a.group) if a.action == "audit" else rows.verify_group(a.group))
        return
    study, launch, validate, check = setup(a.group)
    if a.action in ("seal", "start"):
        study.seal()
    if a.action in ("start", "run"):
        study.run(launch, validate, check, a.workers)


if __name__ == "__main__":
    main()
