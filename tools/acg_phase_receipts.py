"""Redacted provenance for the fixed studies. "check" uses only reduced files.

The operator's local "write" and "audit" verify every named private input,
completed job and interrupted dispatch. The public copy omits paths, raw
recordings and cache contents. It is an integrity aid, not outside attestation.
"""

import argparse
import hashlib
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

from acg_report_io import DOC, OUT, ROOT, emit, json_text, read, require, sha

PHASES = (
    "pruning-factorial-16m",
    "short-panel",
    "fallback/controls",
    "fallback/empty",
    "placement/controls",
    "placement/switches",
    "restarts/baseline",
    "restarts/fresh",
    "layouts/generation",
    "layouts/qualification",
    "layouts/prediction",
    "layouts/recovery",
    "layouts/immediate",
    "layouts/finish",
    "layouts/verify-immediate",
    "layouts/verify-finish",
    "layouts/blocks",
    "layouts/retries",
    "layouts/verify-blocks",
    "layouts/verify-retries",
    "layouts/mixed-guides",
    "layouts/verify-mixed-guides",
    "layouts/trace-control",
    "layouts/segments",
    "layouts/verify-segments",
    "stock-replay/short",
    "stock-replay/fallback",
    "stock-replay/placement",
    "stock-replay/layouts",
    "stock-replay/restarts",
    "browser/history",
    "browser/short",
    "browser/fallback",
    "browser/placement",
    "browser/layouts",
    "browser/restarts",
    "browser/extension",
    "fast/generation",
    "fast/qualification",
    "fast/probes",
    "fast/play",
    "fast/verify",
    "fast/record-check",
    "fast/streams",
    "fast/verify-streams",
    "fast/segments",
    "fast/verify-segments",
)
PRIVATE = ROOT / "runs/research/acg-followup"


def digest(obj):
    value = json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(value.encode()).hexdigest()


def grouping(path):
    if not path.is_relative_to(ROOT):
        return "runtime"
    parts = path.relative_to(ROOT).parts
    return {
        ".cache": "cached inputs",
        "tools": "programs",
        "runs": "local inputs",
        "docs": "study plans",
        "tests": "tests",
        "results": "prior results",
    }.get(parts[0], "other")


def disclosed(path):
    if not path.is_relative_to(ROOT):
        return False
    name = path.relative_to(ROOT).as_posix()
    return (
        name.startswith("tools/acg_")
        or name == "tools/polysim/acg_verify_gjs.js"
        or name.startswith("docs/research/acg-followup/")
        or name.startswith("tests/test_acg_")
        or name == "docs/paper/acg2027/exchange/release-plan.md"
    )


def interruption_trace(idx, entry, raw, manifest, dispatch):
    result = []
    for stop in entry.get("interruptions", []):
        label = stop["dispatch_sha256"]
        path = raw / f"interrupted-{label[:12]}.json"
        require(sha(path) == label, "changed interrupted ledger")
        old = read(path)
        require(old["manifest_sha256"] == manifest and not old["completed"], "bad interrupted ledger")
        require([j["job"] for j in old["jobs"]] == [j["job"] for j in dispatch["jobs"]], "old order changed")
        target = old["jobs"][idx]
        require(target["started"] == stop["started"] and target["status"] == "running", "wrong unfinished attempt")
        require("private_sha256" not in target, "previous attempt already completed")
        require(stop["started"] <= stop["inspected"] <= entry["started"], "bad restart timing")
        for previous, current in zip(old["jobs"], dispatch["jobs"], strict=True):
            if previous["status"] == "completed":
                require(previous == current, "a completed record was changed during recovery")
        result.append(dict(index=idx, **stop))
    return result


def private_receipt(phase):
    raw = PRIVATE / phase
    path = OUT / phase / "results.json"
    record = read(path)
    plan, ledger = raw / "manifest.json", raw / "dispatch.json"
    manifest, dispatch = read(plan), read(ledger)
    seal = sha(plan)
    require(seal == dispatch["manifest_sha256"] == record["manifest_sha256"], "seal changed")
    require(record["completed"] and dispatch["completed"] and dispatch["result_sha256"] == sha(path), "bad output")
    require(manifest["schedule"] == [e["job"] for e in record["jobs"]], "wrong published order")
    require(manifest["study"] == record["study"] == phase, "wrong study")
    require(manifest["parameters"] == record["parameters"], "wrong parameters")
    public = {}
    inventory = Counter()
    for name, expected in manifest["files"].items():
        item = Path(name)
        require(sha(item) == expected, "a named local input changed")
        inventory[grouping(item)] += 1
        if disclosed(item):
            public[item.relative_to(ROOT).as_posix()] = expected
    history = []
    for i, (entry, item) in enumerate(zip(dispatch["jobs"], record["jobs"], strict=True)):
        stored = raw / f"job-{i:04d}.json"
        require(entry["private_sha256"] == sha(stored), "bad raw row digest")
        local = read(stored)
        require(local["job"] == entry["job"] == item["job"], "mismatched jobs")
        require(
            local["manifest_sha256"] == seal and item["status"] == entry["status"] == "completed", "unverified status"
        )
        require(entry["wall_ms"] == item["wall_ms"], "wrong wall time")
        require(dispatch["started"] <= entry["started"] <= entry["ended"] <= dispatch["ended"], "bad dispatch timeline")
        history.extend(interruption_trace(i, entry, raw, seal, dispatch))
    require(not list(raw.glob("error-*.json")), "technical stop requires manual documentation")
    return dict(
        phase=phase,
        plan_sha256=record["parameters"]["plan_sha256"],
        manifest_sha256=seal,
        result_sha256=sha(path),
        dispatch_sha256=sha(ledger),
        schedule_sha256=digest(manifest["schedule"]),
        first_sealed_utc=dispatch["started"],
        last_completed_utc=dispatch["ended"],
        git_head_at_acquisition=manifest["git"],
        node=manifest["node"],
        python=manifest["python"].split()[0],
        input_count=len(manifest["files"]),
        input_groups=dict(inventory),
        disclosed_sources=public,
        inputs_by_digest_sha256=digest(sorted(manifest["files"].values())),
        completed_jobs=len(record["jobs"]),
        interrupted_attempts=history,
    )


def verify_phase(phase, *, write=False, local=False):
    require(phase in PHASES, "unplanned phase")
    receipt = OUT / phase / "receipt.json"
    if write or local:
        emit({receipt: json_text(private_receipt(phase))}, write)
    r = read(receipt)
    path = OUT / phase / "results.json"
    data = read(path)
    require(data["study"] == r["phase"] == phase and data["completed"], "bad study")
    require(r["manifest_sha256"] == data["manifest_sha256"] and r["result_sha256"] == sha(path), "mismatched seal")
    plan = {
        "layouts/prediction": "choice-plan.md",
        "layouts/immediate": "incumbent-plan.md",
        "layouts/verify-immediate": "incumbent-plan.md",
        "layouts/finish": "finish-plan.md",
        "layouts/verify-finish": "finish-plan.md",
        "layouts/blocks": "blocks-plan.md",
        "layouts/verify-blocks": "blocks-plan.md",
        "layouts/retries": "retries-plan.md",
        "layouts/verify-retries": "retries-plan.md",
        "layouts/mixed-guides": "mixed-guides-plan.md",
        "layouts/verify-mixed-guides": "mixed-guides-plan.md",
        "layouts/trace-control": "trace-control-plan.md",
        "layouts/segments": "segments-plan.md",
        "layouts/verify-segments": "segments-plan.md",
        "fast/record-check": "record-plan.md",
        "fast/streams": "streams-plan.md",
        "fast/verify-streams": "streams-plan.md",
        "fast/segments": "segments-plan.md",
        "fast/verify-segments": "segments-plan.md",
    }.get(phase, "protocol.md")
    require(
        sha(DOC / phase.split("/")[0] / plan) == r["plan_sha256"] == data["parameters"]["plan_sha256"],
        "changed protocol",
    )
    require(
        r["input_count"] == sum(r["input_groups"].values()) >= len(r["disclosed_sources"]) > 0, "wrong source count"
    )
    for name, identity in r["disclosed_sources"].items():
        file = (ROOT / name).resolve()
        require(disclosed(file) and sha(file) == identity, "changed published source " + name)
    jobs = data["jobs"]
    require(r["completed_jobs"] == len(jobs) and all(e["status"] == "completed" for e in jobs), "missing jobs")
    require(digest([e["job"] for e in jobs]) == r["schedule_sha256"], "changed schedule")
    require(
        datetime.fromisoformat(r["first_sealed_utc"]) <= datetime.fromisoformat(r["last_completed_utc"]),
        "impossible phase time",
    )
    for k in ("dispatch_sha256", "manifest_sha256", "inputs_by_digest_sha256"):
        require(re.fullmatch("[a-f0-9]{64}", r[k]), "invalid digest")
    require(re.fullmatch("[a-f0-9]{40}", r["git_head_at_acquisition"]), "invalid git reference")
    for stop in r["interrupted_attempts"]:
        require(0 <= stop["index"] < len(jobs), "interrupted job not found")
        require(
            r["first_sealed_utc"] <= stop["started"] <= stop["inspected"] <= r["last_completed_utc"],
            "bad interruption record",
        )
    return r


def verify(write=False, local=False):
    receipts = {phase: verify_phase(phase, write=write, local=local) for phase in PHASES}
    stages = ("layouts/generation", "layouts/qualification", "layouts/prediction", "layouts/recovery")
    intent_file = OUT / "layouts/choice-intent.json"
    intent = read(intent_file)
    prediction = read(OUT / "layouts/prediction/results.json")
    require(intent["generation_manifest"] == receipts[stages[0]]["manifest_sha256"], "generation changed")
    require(
        intent["plan_sha256"] == receipts[stages[2]]["plan_sha256"]
        and sha(intent_file) == prediction["parameters"]["intent_sha256"],
        "guide rule changed",
    )
    require(not intent["qualification_started"] and not intent["recovery_started"], "late choice plan")
    require(
        datetime.fromisoformat(receipts[stages[0]]["first_sealed_utc"])
        <= datetime.fromisoformat(intent["recorded_utc"])
        < datetime.fromisoformat(receipts[stages[1]]["first_sealed_utc"]),
        "guide choice was not planned during generation",
    )
    require(
        receipts[stages[2]]["manifest_sha256"]
        == read(OUT / "layouts/recovery/results.json")["parameters"]["prediction_manifest"],
        "predictor manifest changed",
    )
    for name in ("finish", "incumbent"):
        note = read(OUT / f"layouts/{name}-intent.json")
        require(
            note["plan_sha256"] == sha(DOC / f"layouts/{name}-plan.md")
            and note["generation_manifest_sha256"] == receipts[stages[0]]["manifest_sha256"]
            and not any(note[k + "_started"] for k in ("qualification", "prediction", "recovery"))
            and receipts[stages[0]]["first_sealed_utc"]
            <= note["recorded_utc"]
            < receipts[stages[1]]["first_sealed_utc"],
            "added plans must precede qualification",
        )
    for phase in ("layouts/immediate", "layouts/recovery"):
        p = read(OUT / phase / "results.json")["parameters"]
        require(
            p["policy_sha256"] == sha(OUT / "layouts/incumbent-policy.json")
            and receipts[stages[2]]["result_sha256"] == p["prediction_sha256"]
            and receipts[stages[2]]["last_completed_utc"] <= receipts[phase]["first_sealed_utc"],
            "probe choices not committed before outcomes",
        )
    for phase, precursor in (("layouts/blocks", "placement/switches"), ("layouts/retries", "restarts/fresh")):
        earlier = max(receipts[p]["last_completed_utc"] for p in ("layouts/prediction", "layouts/immediate", precursor))
        require(earlier <= receipts[phase]["first_sealed_utc"], "additional study start out of order")
    mixed = receipts["layouts/mixed-guides"]
    params = read(OUT / "layouts/mixed-guides/results.json")["parameters"]
    require(
        max(receipts[f"layouts/{k}"]["last_completed_utc"] for k in ("blocks", "retries"))
        <= mixed["first_sealed_utc"]
        <= receipts[stages[3]]["last_completed_utc"],
        "incorrect timing of added guides",
    )
    for k in ("generation", "qualification", "prediction", "blocks"):
        require(params[k + "_sha256"] == receipts["layouts/" + k]["result_sha256"], "wrong guide input")
    require(params["blocks_manifest"] == receipts["layouts/blocks"]["manifest_sha256"], "wrong mixed schedule")
    for first, second in (
        ("recovery", "finish"),
        ("immediate", "verify-immediate"),
        ("finish", "verify-finish"),
        ("blocks", "verify-blocks"),
        ("retries", "verify-retries"),
        ("mixed-guides", "verify-mixed-guides"),
        ("segments", "verify-segments"),
    ):
        earlier, later = receipts["layouts/" + first], receipts["layouts/" + second]
        require(earlier["last_completed_utc"] <= later["first_sealed_utc"], "extra phases out of order")
        require(
            read(OUT / "layouts" / second / "results.json")["parameters"]["parent_sha256"] == earlier["result_sha256"],
            "wrong previous layout ledger",
        )
    trace = receipts["layouts/trace-control"]
    params = read(OUT / "layouts/trace-control/results.json")["parameters"]
    for k in ("recovery", "blocks"):
        earlier = receipts["layouts/" + k]
        require(earlier["last_completed_utc"] <= trace["first_sealed_utc"], "diagnostic preceded original")
        require(params["parent_sha256"][k] == earlier["result_sha256"], "wrong original for diagnostic")
    require(params["qualification_sha256"] == receipts[stages[1]]["result_sha256"], "wrong diagnostic panel")
    segments = receipts["layouts/segments"]
    params = read(OUT / "layouts/segments/results.json")["parameters"]
    require(
        max(trace["last_completed_utc"], receipts["layouts/mixed-guides"]["last_completed_utc"])
        <= segments["first_sealed_utc"],
        "four-block study must follow original mixed guides and trace control",
    )
    require(
        params["parent_sha256"] == {k: receipts["layouts/" + k]["result_sha256"] for k in ("blocks", "recovery")}
        and params["qualification_sha256"] == receipts[stages[1]]["result_sha256"],
        "wrong original grid for the four-block study",
    )
    screen = read(OUT / "layouts/screen-intent.json")
    cutoff = read(OUT / "layouts/screen-flags.json")
    require(
        screen["generation_manifest"] == receipts[stages[0]]["manifest_sha256"]
        and screen["choice_intent_sha256"] == sha(intent_file),
        "screen context changed",
    )
    require(
        datetime.fromisoformat(intent["recorded_utc"])
        < datetime.fromisoformat(screen["recorded_utc"])
        < datetime.fromisoformat(receipts[stages[1]]["first_sealed_utc"]),
        "screen not fixed before qualification",
    )
    require(
        cutoff["prediction_sha256"] == receipts[stages[2]]["result_sha256"]
        and cutoff["intent_sha256"] == sha(OUT / "layouts/screen-intent.json")
        and cutoff["plan_sha256"] == sha(DOC / "layouts/screen-plan.md"),
        "wrong screen inputs",
    )
    require(
        sha(OUT / "layouts/screen-flags.json")
        == read(OUT / "layouts/recovery/results.json")["parameters"]["screen_sha256"],
        "screen not bound before recovery",
    )
    for a, b in zip(stages[:-1], stages[1:], strict=True):
        require(receipts[a]["last_completed_utc"] <= receipts[b]["first_sealed_utc"], "overlapping acquisition phases")
        require(
            receipts[a]["result_sha256"] == read(OUT / b / "results.json")["parameters"][a.split("/")[1] + "_sha256"],
            "wrong previous layout result",
        )
    require(
        receipts["placement/switches"]["first_sealed_utc"] <= receipts["placement/controls"]["last_completed_utc"],
        "placement was not jointly sealed",
    )
    require(
        receipts["fallback/empty"]["first_sealed_utc"] <= receipts["fallback/controls"]["last_completed_utc"],
        "fallback was not jointly sealed",
    )
    require(
        receipts["restarts/fresh"]["first_sealed_utc"] <= receipts["restarts/baseline"]["last_completed_utc"],
        "restart schedules not jointly committed",
    )
    order = ("generation", "qualification", "probes", "play", "verify")
    previous = receipts["layouts/retries"]
    fixed = read(OUT / "fast/decisions.json")
    for i, name in enumerate(order):
        step = receipts["fast/" + name]
        require(previous["last_completed_utc"] <= step["first_sealed_utc"], "prospective phase order")
        params = read(OUT / "fast" / name / "results.json")["parameters"]
        if i == 0:
            require(params["retries_sha256"] == previous["result_sha256"], "stream history changed")
        elif name != "verify":
            for prior in order[:i]:
                observed = receipts["fast/" + prior]["result_sha256"]
                require(params[prior + "_sha256"] == observed == fixed[prior + "_sha256"], "fast input mismatch")
        if name == "play":
            require(
                params["decisions_sha256"] == sha(OUT / "fast/decisions.json")
                and fixed["plan_sha256"] == params["plan_sha256"]
                and fixed["program_sha256"] == sha(ROOT / "tools/acg_fast_trials.py")
                and step["disclosed_sources"]["tools/acg_fast_trials.py"] == fixed["program_sha256"],
                "incorrectly fixed prospective choices",
            )
        previous = step
    check = receipts["fast/record-check"]
    parent = receipts["fast/play"]
    params = read(OUT / "fast/record-check/results.json")["parameters"]
    require(
        parent["last_completed_utc"] <= check["first_sealed_utc"]
        and params["parent_sha256"] == parent["result_sha256"],
        "wrong original for repeated handoffs",
    )
    streams = receipts["fast/streams"]
    more = read(OUT / "fast/streams/results.json")["parameters"]
    require(
        max(check["last_completed_utc"], receipts["fast/verify"]["last_completed_utc"]) <= streams["first_sealed_utc"]
        and more["parent_sha256"] == parent["result_sha256"]
        and more["decisions_sha256"] == sha(OUT / "fast/decisions.json")
        and more["generation_sha256"] == receipts["fast/generation"]["result_sha256"],
        "unbound repeated searches",
    )
    note = read(OUT / "layouts/sharing-counts-intent.json")
    require(
        note["streams_manifest"] == streams["manifest_sha256"]
        and note["note_sha256"] == sha(DOC / "layouts/sharing-counts-note.md")
        and 0 < note["streams_completed"] < streams["completed_jobs"]
        and streams["first_sealed_utc"] < note["recorded_utc"] < streams["last_completed_utc"],
        "untimed supplementary analysis",
    )
    supplemental = read(OUT / "fast/recipient-intent.json")
    require(
        supplemental["streams_manifest"] == streams["manifest_sha256"]
        and supplemental["note_sha256"] == sha(DOC / "fast/recipient-note.md")
        and note["streams_completed"] <= supplemental["streams_completed"] < streams["completed_jobs"]
        and note["recorded_utc"]
        <= supplemental["recorded_utc"]
        <= segments["first_sealed_utc"]
        <= streams["last_completed_utc"],
        "four-block timing relative to extra rounds",
    )
    follow = receipts["fast/verify-streams"]
    require(
        streams["last_completed_utc"] <= follow["first_sealed_utc"]
        and read(OUT / "fast/verify-streams/results.json")["parameters"]["parent_sha256"] == streams["result_sha256"],
        "verification of new streams out of order",
    )
    finer = receipts["fast/segments"]
    finish = receipts["fast/verify-segments"]
    params = read(OUT / "fast/segments/results.json")["parameters"]
    require(
        max(follow["last_completed_utc"], receipts["layouts/verify-segments"]["last_completed_utc"])
        <= finer["first_sealed_utc"]
        and finer["last_completed_utc"] <= finish["first_sealed_utc"],
        "matched search timing relative to earlier studies",
    )
    require(
        params["parent_sha256"] == parent["result_sha256"]
        and params["qualification_sha256"] == receipts["fast/qualification"]["result_sha256"]
        and params["decisions_sha256"] == sha(OUT / "fast/decisions.json")
        and read(OUT / "fast/verify-segments/results.json")["parameters"]["parent_sha256"] == finer["result_sha256"],
        "matched search sources changed",
    )
    return receipts


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("write", "audit", "check"), default="check", nargs="?")
    p.add_argument("--phase", choices=PHASES)
    args = p.parse_args()
    opts = {"write": args.action == "write", "local": args.action == "audit"}
    checks = {args.phase: verify_phase(args.phase, **opts)} if args.phase else verify(**opts)
    for phase, info in checks.items():
        print(
            phase,
            info["input_count"],
            "inputs,",
            info["completed_jobs"],
            "completed jobs,",
            len(info["interrupted_attempts"]),
            "interrupted attempts",
        )
