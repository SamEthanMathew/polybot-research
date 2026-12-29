"""Seal or dispatch the first phase. Private input and diagnostics stay in runs/."""

import argparse
from collections import Counter
from pathlib import Path

import acg_fixed_runs as fixed
import acg_release_runs as source
import acg_slot_replay_plan as plan
from acg_slot_replay_plan import require

NAME = "slot-replay/first"
SCRIPT = Path(__file__).with_suffix(".mjs").resolve()
LIMIT = sum(n for label, n in plan.MAXIMUM.items() if label != "short")


def prepare():
    jobs, second, history, stops = plan.schedules()
    pairs, arms = source.source()
    replay_file = fixed.ROOT / "results/research/acg-audit/replay.json"
    replay = plan.read(replay_file)
    game = fixed.ROOT / ".cache/polytrack" / replay["game"]
    for name, sha in replay["engine"].items():
        require(plan.digest(game / name) == sha, "cached runtime mismatch")
    for track in plan.TRACKS:
        require(plan.digest(game / "tracks" / f"{track}.json") == replay["tracks"][track]["sha256"], "track mismatch")
    files = fixed.baseline_files(plan.TRACKS) + [
        plan.PLAN, Path(plan.__file__), Path(__file__), SCRIPT, SCRIPT.with_name("acg_slot_replay_core.mjs"),
        Path(source.study.__file__), *source.EXTRA, *(plan.HISTORY / f for f in plan.HISTORICAL),
        *[source.study.path_for("dev", *p) for p in sorted(pairs)],
    ]
    manifest = fixed.make_manifest(
        NAME, jobs, files, max_workers=1, timeout_seconds=3600, minimum_niceness=8,
        budget=plan.MAXIMUM, next_schedule=[list(j) for j in second],
        historical=plan.HISTORICAL, plan_sha256=plan.digest(plan.PLAN),
    )
    return fixed.FixedStudy(NAME, manifest), arms, history, stops


def check_first(job, data, old, prior):
    """Compare independent predictions to old records, then discard private slot details."""
    info, start = data["info"], data["start"]
    label = job[-1]
    h = old["b"] + 8000
    require(all(info[k] == old[k] for k in ("stream", "base_ms", "b", "draws", "prefix_sha256", "lock_sha256")),
            "changed inputs or stream")
    require(info["stop"] == h and start["release"] == old["release"], "different handoff")
    initial = start["initial"]
    require(initial["at"] == old["prefix_ticks"], "different playback duration")
    require(initial["cp"] == len(start["crossings"]) and initial["late"] == (label == "early"), "handoff status")
    if label != "positive":
        require(initial == prior["initial"] and data["final_draws"] == prior["draws"], "old stop mismatch")
        require(prior["ticks"] == old["ticks"] and prior["terminal"] == old["terminal"], "old outcome mismatch")
    slots = data["slots"]
    count = 0 if label == "early" else 129
    require([v["index"] for v in slots] == list(range(count)), "missing or repeated candidate")
    require(data["prefix_steps"] == initial["at"] * max(1, count), "prefix replay charge")
    require(data["rollout_steps"] == sum(s["at"] - h for s in slots), "rollout charge")
    require(data["direct_steps"] == (h + 1000 if label == "positive" else 0), "direct replay charge")
    require(data["ticks"] == old["base_ms"] + sum(data[k] for k in ("prefix_steps", "rollout_steps", "direct_steps"))
            <= plan.bound(old, label), "job charge or bound")
    if label == "early":
        require(data["pool"] is None and data["ticks"] == old["ticks"] and data["original_first_charge"] == 0,
                "unexpected decision before release")
    else:
        decision, pool = old["path"][0], data["pool"]
        require((decision["a"], decision["index"], decision["steps"], decision["draws"]) ==
                (h, pool["winner"], data["original_first_charge"], data["final_draws"]), "first decision mismatch")
        valid = [s for s in slots if s["score"] is not None]
        selected = min(valid, key=lambda s: (s["score"], s["index"]))["index"] if valid else -1
        require(selected == pool["winner"] and len(valid) == pool["finite"], "incorrect argmin")
        require(pool["template_ticks"] == slots[0]["used"], "wrong unedited duration")
        require(pool["planned_count"] == len({s["segment_sha256"] for s in slots}), "planned diversity")
        require(pool["executed_count"] == len({s["executed_sha256"] for s in slots}), "executed diversity")
        require(all(s["used"] == min(1000, s["at"]-h) and h < s["at"] <= h+4000 for s in slots), "slot duration")
        if label == "miss":
            (event,) = prior["stops"]
            require(event["n"] == 129 and event["at"] == event["cutoff"] + 1, "unexpected original stop")
            for slot in slots:
                require(all(slot[k] == event[k] for k in ("cp", "cutoff", "at", "late")), "projected stop mismatch")
                require(not slot["crossings"] and not slot["finish"] and not slot["endpoint_expiry"]
                        and slot["score"] is None and slot["cp"] == initial["cp"], "unexpected projected crossing")
            require(data["ticks"] == old["ticks"] + 128*h, "historical charge identity")
            require(pool["tail_only"] == pool["unchanged_executed"] - pool["unchanged_planned"], "tail count")
        else:
            require(selected >= 0 and data["original_first_charge"] == data["rollout_steps"] + 1000,
                    "positive control failed")
    bins = Counter((s["at"], s["cp"], s["cutoff"], s["late"], s["finish"], s["score"] is not None)
                   for s in slots)
    distribution = [dict(at=t, cp=c, cutoff=d, late=l, finish=f, finite=q, n=n)
                    for (t, c, d, l, f, q), n in bins.items()]
    return dict(row={k: v for k, v in data.items() if k != "slots"}, stop_bins=distribution)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("plan", "seal", "run"))
    args = parser.parse_args()
    study, arms, history, prior = prepare()

    def acquire(job):
        payload = source.payload(job[:6], arms)
        payload.update(cutoff="legacy", max_steps=plan.bound(history[job[:6]], job[-1]))
        return fixed.node(SCRIPT, payload, timeout=3600)

    def validate(job, data):
        return check_first(job, data, history[job[:6]], prior.get(job[:6]))

    def final(rows):
        require(Counter(r["job"][-1] for r in rows) == {"miss": 140, "early": 6, "positive": 10}, "coverage")
        require(sum(r["row"]["ticks"] for r in rows) <= LIMIT, "phase one bound")
        require(sum(r["row"]["pool"]["slots"] for r in rows if r["job"][-1] == "miss") == 18_060,
                "rejected slot coverage")

    if args.command == "plan":
        print("First phase jobs", len(study.jobs), "max ticks", LIMIT, "named inputs", len(study.manifest["files"]))
    elif args.command == "seal":
        study.seal()
    else:
        study.run(acquire, validate, final, workers=1)


if __name__ == "__main__":
    main()
