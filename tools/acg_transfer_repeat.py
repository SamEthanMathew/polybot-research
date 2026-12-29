"""Rerun one preselected pair as an integrity check, without adding an observation."""

from pathlib import Path

if __package__:
    from . import acg_penalty_runs as study
    from . import acg_transfer_runs as short
    from .acg_penalty_export import reduced_run
else:
    import acg_penalty_runs as study
    import acg_transfer_runs as short
    from acg_penalty_export import reduced_run

PAIR = [("summer-2", 0, arm) for arm in ("standard", "relaxed")]


def scientific(row):
    time_keys = {"wall_ms", "cpu_us", "verification_ms", "elapsed_ms"}
    return {
        **{k: v for k, v in row.items() if k not in time_keys and k != "passes"},
        "passes": [{k: v for k, v in p.items() if k not in time_keys} for p in row["passes"]],
    }


def main():
    assert study.read(short.GATE)["proceed"]
    assert min(study.TRANSFER, key=short.initial_ms) == "summer-2"
    manifest = study.manifest("transfer", study.TRANSFER, short.jobs(), short.EXTRA)
    originals = {job: short.load_transfer(job, manifest) for job in PAIR}
    conditions = study.manifest("repetition", ["summer-2"], PAIR, (*short.EXTRA, Path(__file__).resolve()))

    def run(*job):
        path = study.path_for("repetition", *job)
        if not path.exists():
            start = study.now()
            row = study.node(short.JS, *job)
            study.write(path, {"manifest_sha256": conditions, "start": start, "end": study.now(), "row": row})
        raw = study.read(path)
        assert raw["manifest_sha256"] == conditions
        row = raw["row"]
        short.validate(row, job)
        assert scientific(row) == scientific(originals[job])
        return row["ticks"]

    study.launch(PAIR, 2, run)
    duplicates = [study.read(study.path_for("repetition", *job))["row"] for job in PAIR]
    assert study.verify_finished(duplicates, 2) == 2
    assert study.manifest("transfer", study.TRANSFER, short.jobs(), short.EXTRA) == manifest
    summary = {
        "track": "summer-2",
        "rep": 0,
        "manifest_sha256": conditions,
        "transfer_manifest_sha256": manifest,
        "matched": True,
        "checks": [reduced_run(row) for row in duplicates],
    }
    study.write(study.OUT / "repetition.json", summary)
    print("All non-timing fields reproduced, including every pass, input hash, charge and final transcript.")


if __name__ == "__main__":
    main()
