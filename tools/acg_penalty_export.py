"""Export white-listed data from the private prospective searches. No re-simulation."""

import argparse
from pathlib import Path

if __package__:
    from . import acg_penalty_runs as study
    from . import acg_transfer_runs as short
else:
    import acg_penalty_runs as study
    import acg_transfer_runs as short

DEV_FIELDS = (
    "track seed worker stream scheme base_ms finish_ms first_changed n_changed ticks cpu_us wall_ms "
    "verified first_split prefix_sha256 path_sha256 input_sha256"
).split()
TRACK_FIELDS = (
    "track rep scheme base_ms finish_ms input_sha256 verified budget ticks unused wall_ms verification_ms cpu_us"
).split()
DECISION_FIELDS = "s draws gated winners choices".split()
PASS_FIELDS = (
    "stream ref_ms trace steps spent segments interrupted finish_ms verified input_sha256 retained_ms elapsed_ms"
).split()


def selected(row, fields):
    return {k: row[k] for k in fields}


def reduced_dev(row):
    export = selected({**row, "input_sha256": row.get("input_sha256")}, DEV_FIELDS)
    export["decisions"] = [selected(d, DECISION_FIELDS) for d in row["decisions"]]
    return export


def reduced_run(row):
    export = selected(row, TRACK_FIELDS)
    export["passes"] = [selected(p, PASS_FIELDS) for p in row["passes"]]
    return export


def provenance(phase):
    source = study.RAW / f"{phase}-manifest.json"
    meta = study.read(source)
    conditions = meta["conditions"]
    # Include the exact local revision digests. No host paths, game content or inputs.
    return {
        "start_utc": meta["start_utc"],
        "manifest_sha256": study.digest(source),
        "engine_manifest_sha256": study.digest(study.AUDIT / "replay.json"),
        "plan_sha256": study.digest(study.PLAN),
        "git": conditions["git"],
        "node": conditions["node"],
        "node_sha256": conditions["node_sha256"],
        "python": conditions["python"].split()[0],
        "hashes": {
            k: v
            for k, v in conditions["sha256"].items()
            if k.startswith("tools/") or k.startswith("results/") or k.startswith("docs/")
        },
    }


def export(dev_only=False):
    gate, dev = short.development()
    data = {"provenance": provenance("dev"), "rows": [reduced_dev(r) for r in dev]}
    study.write(study.OUT / "development.json", data)
    print(f"Reduced {len(dev)} first passes.")
    if not gate["proceed"] or dev_only:
        return
    fingerprint = study.manifest("transfer", study.TRANSFER, short.jobs(), short.EXTRA)
    rows = [short.load_transfer(job, fingerprint) for job in short.jobs()]
    check = study.read(study.OUT / "transfer_check.json")
    assert check["manifest_sha256"] == fingerprint
    assert check["protocol_sha256"] == study.digest(study.PLAN)
    assert check["verified_retained"] == len(rows) == 110
    assert check["steps"] == sum(r["ticks"] for r in rows)
    assert check["nominal"] == sum(r["budget"] for r in rows)
    study.write(
        study.OUT / "transfer.json", {"provenance": provenance("transfer"), "rows": [reduced_run(r) for r in rows]}
    )
    print(f"Reduced {len(rows)} shorter jobs.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dev-only", action="store_true")
    args = parser.parse_args()
    assert Path.cwd() == study.ROOT
    export(args.dev_only)
