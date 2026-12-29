"""Repeat the complete schedule after the documented variable-length state check."""
import argparse
from collections import Counter
from pathlib import Path

import acg_fixed_runs as fixed
import acg_release_runs as source
import acg_slot_replay_first as first
import acg_slot_replay_plan as plan
from acg_slot_replay_plan import require

NAME = "slot-replay/first-recheck"
SCRIPT = Path(__file__).resolve().with_suffix(".mjs")
PREVIOUS = "42a6b22b1773e1fe00705d4f00de8ddd82f357ccbef51bdd36dfb7912b7b543d"


def prepare():
    original, arms, history, prior = first.prepare()
    require(original.check(full=True) == PREVIOUS, "changed first seal")
    status = plan.read(original.ledger)
    require([s["status"] for s in status["jobs"]] == ["completed", "technical_error"] + ["pending"]*154,
            "prior interruption differs")
    require(plan.digest(original.row_path(0)) == status["jobs"][0]["private_sha256"], "prior control changed")
    earlier = plan.read(original.row_path(0))["data"]
    folder = original.raw.parent / "diagnostic"
    diagnosis = plan.read(folder / "result.json")["data"]
    require(diagnosis["ticks"] == 1_696_448 and diagnosis["ends"] == [208] and diagnosis["length"] == 227,
            "wrong diagnostic timing or record length")
    require(len(diagnosis["changes"]) == 126 and all(r["decoded_equal"] and min(r["offsets"]) >= 208
            for r in diagnosis["changes"]), "diagnostic includes different fields")
    inputs = [
        *original.manifest["files"], original.plan, original.ledger, original.row_path(0), original.raw / "error-0001.json",
        folder / "manifest.json", folder / "result.json", Path(__file__), SCRIPT,
        SCRIPT.with_name("acg_slot_replay_payload.mjs"), SCRIPT.with_name("acg_slot_replay_probe.mjs"),
        SCRIPT.with_name("acg_slot_replay_probe.py"), plan.PLAN.with_name("restart.md"),
        plan.PLAN.with_name("diagnostic-plan.md"),
    ]
    params = dict(original.manifest["parameters"], first_manifest=PREVIOUS, restart_sha256=plan.digest(inputs[-2]),
                  interrupted_dispatch=plan.digest(original.ledger), initial_control_ticks=earlier["ticks"],
                  incomplete_bound=plan.bound(history[original.jobs[1][:6]], "positive"),
                  diagnostic_ticks=diagnosis["ticks"], diagnostic_padding=126)
    manifest = fixed.make_manifest(NAME, original.jobs, inputs, **params)
    return fixed.FixedStudy(NAME, manifest), arms, history, prior, earlier


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("plan", "seal", "run"))
    options = parser.parse_args()
    study, arms, history, prior, earlier = prepare()

    def acquire(job):
        payload = source.payload(job[:6], arms)
        payload.update(cutoff="legacy", max_steps=plan.bound(history[job[:6]], job[-1]))
        return fixed.node(SCRIPT, payload, timeout=3600)

    def validate(job, data):
        result = first.check_first(job, data, history[job[:6]], prior.get(job[:6]))
        state = data["state_check"]
        require(state["repeated"] == {"positive":129, "early":0, "miss":128}[job[-1]], "fresh handoff count")
        require(0 <= state["different_padding"] <= state["repeated"], "padding count")
        if job == study.jobs[0]:
            require(all(data[k] == v for k, v in earlier.items() if k not in ("wall_ms", "cpu_us")),
                    "original completed control changed")
        return result

    def final(rows):
        require(Counter(r["job"][-1] for r in rows) == {"miss":140,"early":6,"positive":10}, "coverage")
        require(sum(r["row"]["ticks"] for r in rows) <= first.LIMIT, "first phase bound")
        require(sum(r["row"]["pool"]["slots"] for r in rows if r["job"][-1] == "miss") == 18_060,
                "rejected slot coverage")

    if options.command == "seal":
        study.seal()
    elif options.command == "run":
        study.run(acquire, validate, final, workers=1)
    else:
        print("Planned", len(study.jobs), "inputs", len(study.manifest["files"]))


if __name__ == "__main__":
    main()
