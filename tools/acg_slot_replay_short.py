"""Second-phase coordinator. Requires the completed short-scoring ledger."""

import argparse
import hashlib
import json
from pathlib import Path

import acg_fixed_runs as fixed
import acg_release_runs as source
import acg_slot_replay_plan as plan
from acg_slot_replay_plan import require

NAME = "slot-replay/short"
SCRIPT = Path(__file__).resolve().with_suffix(".mjs")
FIRST_SEAL = "54234eb821b2f4e94dfd29ff602b6f366dac1bfa980369515688c4e49de49788"
PANEL_SEAL = "2b3def251d54e3642cf81cde6d9c1126c4dce19d806816741f53854a13dc16fe"


def prepare():
    _, jobs, history, _ = plan.schedules()
    folder = fixed.RAW / "slot-replay/first-recheck"
    first = folder / "manifest.json"
    require(plan.digest(first) == FIRST_SEAL, "different first phase")
    manifest = plan.read(first)
    require(manifest["parameters"]["next_schedule"] == [list(j) for j in jobs], "fixed schedule changed")
    require(plan.read(folder / "dispatch.json")["completed"], "unfinished first phase")
    for file, expected in manifest["files"].items():
        require(plan.digest(Path(file)) == expected, "inputs changed after first phase")
    panel = plan.read(plan.PANEL)
    require(panel["completed"] and panel["manifest_sha256"] == PANEL_SEAL, "wrong or incomplete panel")
    require(len(panel["jobs"]) == 976 and all(e["status"] == "completed" for e in panel["jobs"]), "panel coverage")
    wanted = set(jobs)
    reference = {tuple(j["job"]): j["row"] for j in panel["jobs"] if tuple(j["job"]) in wanted}
    require(len(reference) == 40 and len({tuple(j["job"]) for j in panel["jobs"]}) == 976, "sample selection")
    _, arms = source.source()
    inputs = [*manifest["files"], first, plan.PANEL, Path(__file__), SCRIPT]
    params = dict(
        max_workers=1,
        timeout_seconds=3600,
        minimum_niceness=8,
        budget=plan.MAXIMUM,
        historical=plan.HISTORICAL,
        plan_sha256=plan.digest(plan.PLAN),
        restart_sha256=plan.digest(plan.PLAN.with_name("restart.md")),
        short_sha256=plan.digest(plan.PANEL),
        first_manifest=FIRST_SEAL,
    )
    seal = fixed.make_manifest(NAME, jobs, inputs, **params)
    return fixed.FixedStudy(NAME, seal), history, arms, reference


def pool_digest(slots):
    if slots is None:
        return None
    return hashlib.sha256(json.dumps(slots, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def validate(job, data, recorded):
    start, info = data["start"], data["info"]
    require(plan.key(recorded) + (recorded["cutoff"],) == job, "condition differs")
    require(
        all(info[k] == recorded[k] for k in ("stream", "b", "base_ms", "draws", "prefix_sha256", "lock_sha256")),
        "input or stream mismatch",
    )
    require(
        start["initial"]["at"] == recorded["prefix_ticks"]
        and start["initial"]["cp"] == recorded["playback_end_cp"]
        and start["release"] == recorded["release"],
        "changed release",
    )
    observed = (
        "path",
        "terminal",
        "end_frame",
        "finish_ms",
        "input_sha256",
        "committed_crossings",
        "playback_end_state_sha256",
        "final_pool",
    )
    require(all(data[k] == recorded[k] for k in observed), "recorded outcome, projected expiry or decision changed")
    require(data["search_ticks"] == recorded["ticks"], "work mismatch")
    for step, agg, slots in zip(data["path"], data["pools"], data["vectors"], strict=True):
        require([s["index"] for s in slots] == list(range(129)), "missing decision slot")
        rated = sorted((s["score"], s["index"]) for s in slots if s["score"] is not None)
        best = rated[0][1] if rated else -1
        require(
            best == agg["winner"] == step["index"] and len(rated) == step["finite"] == agg["finite"],
            "argmin or finite count disagrees",
        )
        committed = slots[best]["at"] - step["a"] if best >= 0 else 0
        require(sum(s["at"] - step["a"] for s in slots) + committed == step["steps"], "work disagreement")
    direct, fresh = data["selected"], data["fresh"]
    require(
        direct["end_frame"] == data["end_frame"]
        and direct["finish"] == (data["terminal"] == "finish")
        and direct["crossings"] == len(data["committed_crossings"])
        and direct["body_sha256"] == data["final_payload_sha256"],
        "selected path differs",
    )
    if data["path"]:
        require(
            fresh["slots"] == 129
            and fresh["winner"] == data["path"][-1]["index"]
            and fresh["pool_sha256"] == data["pools"][-1]["pool_sha256"],
            "from-zero pool changed",
        )
        require(fresh["ticks"] == sum(s["at"] for s in data["vectors"][-1]), "from-zero pool charge")
    else:
        require(fresh is None and data["terminal"] == "deadline", "missing final pool")
    total = data["search_ticks"] + direct["end_frame"] + (fresh["ticks"] if fresh else 0)
    require(data["ticks"] == total <= plan.bound(recorded, "short"), "wrong total charge")
    row = {k: v for k, v in data.items() if k not in ("vectors", "final_pool")}
    row["empty_pool_sha256"] = pool_digest(data["final_pool"])
    return dict(row=row)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("plan", "seal", "run"))
    command = parser.parse_args().command
    study, old, arms, reference = prepare()

    def acquire(job):
        payload = source.payload(job[:6], arms)
        payload.update(cutoff=job[-1], max_steps=plan.bound(old[job[:6]], "short"))
        return fixed.node(SCRIPT, payload, timeout=3600)

    def final(rows):
        require(len(rows) == 40 and sum(d["row"]["ticks"] for d in rows) <= plan.MAXIMUM["short"], "coverage")

    if command == "plan":
        print("Planned", len(study.jobs), "inputs", len(study.manifest["files"]))
    elif command == "seal":
        study.seal()
    else:
        study.run(acquire, lambda job, data: validate(job, data, reference[job]), final, workers=1)


if __name__ == "__main__":
    main()
