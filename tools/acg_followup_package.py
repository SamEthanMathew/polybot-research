"""Build a deterministic, allowlisted reduced numerical follow-up archive."""

from __future__ import annotations

import hashlib
import io
import os
import subprocess
import tempfile
import zipfile
from pathlib import Path

import acg_followup_manifest as inventory

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "results/research/acg-followup/followup-numerical.zip"
FILES = (
    "tools/acg_followup_verify.py",
    "tools/acg_deadline_labels.py",
    "tools/acg_crossref_audit.py",
    "tools/acg_crossref_handoff_check.mjs",
    "tools/acg_crossref_resume.py",
    "tools/acg_crossref_run.mjs",
    "tools/acg_crossref_run.py",
    "tools/acg_crossref_source.mjs",
    "tools/acg_crossref_source.py",
    "tools/acg_crossref_source_audit.py",
    "tools/acg_crossref_source_check.mjs",
    "tools/acg_crossref_source_core.mjs",
    "tools/acg_handoff_memory_probe.mjs",
    "tools/acg_handoff_memory_probe.py",
    "tools/acg_handoff_review_replay.mjs",
    "tools/acg_handoff_review_replay.py",
    "tools/acg_handoff_state.mjs",
    "tools/acg_handoff_state.py",
    "tools/acg_independent_pair.mjs",
    "tools/acg_independent_pair_check.mjs",
    "tools/acg_independent_recovery.mjs",
    "tools/acg_independent_recovery.py",
    "tools/acg_independent_recovery_audit.py",
    "tools/acg_proximity_audit.py",
    "tools/acg_reference_grid.py",
    "tools/acg_pruning_audit.py",
    "tools/acg_pruning_contract.mjs",
    "tools/acg_pruning_contract_test.mjs",
    "tools/acg_pruning_figure.py",
    "tools/acg_pruning_run.mjs",
    "tools/acg_pruning_runs.py",
    "tools/acg_pruning_stop_run.mjs",
    "tools/acg_pruning_stop_runs.py",
    "tools/acg_pruning_verify.mjs",
    "tools/acg_slack_figure.py",
    "tools/acg_slack_independent_replay.mjs",
    "tools/acg_slack_independent_review.py",
    "tools/acg_slack_runs.py",
    "tools/acg_slack_sim.mjs",
    "tools/acg_snapshot_stress.mjs",
    "tools/acg_snapshot_stress.py",
    "docs/research/acg-followup/independent/paired-feasibility-plan.md",
    "docs/research/acg-followup/independent/paired-feasibility-report.md",
    "docs/research/acg-followup/independent/recovery-plan.md",
    "docs/research/acg-followup/independent/recovery-report.md",
    "docs/research/acg-followup/independent/recovery-review.md",
    "docs/research/acg-followup/independent/source-generation-plan.md",
    "docs/research/acg-followup/independent/source-generation-report.md",
    "docs/research/acg-followup/crossref/protocol.md",
    "docs/research/acg-followup/crossref/report.md",
    "docs/research/acg-followup/crossref/independent-review.md",
    "docs/research/acg-followup/crossref/handoff-methods.md",
    "docs/research/acg-followup/crossref/figure-plan.md",
    "docs/research/acg-followup/crossref/source-discovery.md",
    "docs/research/acg-followup/crossref/source-protocol.md",
    "docs/research/acg-followup/crossref/source-report.md",
    "docs/research/acg-followup/crossref/source-independent-review.md",
    "docs/research/acg-followup/crossref/pair-protocol.md",
    "docs/research/acg-followup/memory-probe/PROTOCOL.md",
    "docs/research/acg-followup/memory-probe/report.md",
    "docs/research/acg-followup/memory-probe/independent-review.md",
    "docs/research/acg-followup/proximity/PROTOCOL.md",
    "docs/research/acg-followup/proximity/README.md",
    "docs/research/acg-followup/pruning/protocol.md",
    "docs/research/acg-followup/pruning/report.md",
    "docs/research/acg-followup/pruning/independent-review.md",
    "docs/research/acg-followup/pruning-stop/protocol.md",
    "docs/research/acg-followup/pruning-stop/report.md",
    "docs/research/acg-followup/pruning-stop/independent-review.md",
    "docs/research/acg-followup/slack/protocol.md",
    "docs/research/acg-followup/slack/figure-plan.md",
    "docs/research/acg-followup/slack/report.md",
    "docs/research/acg-followup/slack/independent-review.md",
    "docs/research/acg-followup/slack/same-trajectory-plan.md",
    "docs/research/acg-followup/snapshot/PROTOCOL.md",
    "docs/research/acg-followup/snapshot/report.md",
    "docs/research/acg-followup/snapshot/independent-review.md",
    "docs/research/acg-followup/state/PROTOCOL.md",
    "docs/research/acg-followup/state/README.md",
    "docs/research/acg-followup/state/review.md",
    "results/research/acg-exchange/paired_separation.csv",
    "results/research/acg-exchange/donor_pairs.csv",
    "results/research/acg-exchange/reference_locks.csv",
    "results/research/acg-exchange/stops.json",
    "results/research/acg-followup/independent/paired-feasibility.json",
    "results/research/acg-followup/independent/recovery.json",
    "results/research/acg-followup/independent/source-generation.json",
    "results/research/acg-followup/crossref/pilot.json",
    "results/research/acg-followup/crossref/audit.json",
    "results/research/acg-followup/crossref/source.json",
    "results/research/acg-followup/crossref/source-audit.json",
    "results/research/acg-followup/crossref/figure-summary.json",
    "results/research/acg-followup/crossref/reference-grid.pdf",
    "results/research/acg-followup/crossref/reference-grid.png",
    "results/research/acg-followup/memory-probe/results.json",
    "results/research/acg-followup/proximity/summary.json",
    "results/research/acg-followup/proximity/proximity.pdf",
    "results/research/acg-followup/proximity/proximity.png",
    "results/research/acg-followup/pruning/pilot.json",
    "results/research/acg-followup/pruning/audit.json",
    "results/research/acg-followup/pruning/eligibility.json",
    "results/research/acg-followup/pruning/pilot.pdf",
    "results/research/acg-followup/pruning/pilot.png",
    "results/research/acg-followup/pruning-stop/results.json",
    "results/research/acg-followup/slack/pilot.json",
    "results/research/acg-followup/slack/independent-audit.json",
    "results/research/acg-followup/slack/figure-summary.json",
    "results/research/acg-followup/slack/pilot-grid.pdf",
    "results/research/acg-followup/slack/pilot-grid.png",
    "results/research/acg-followup/slack/same-trajectory.json",
    "results/research/acg-followup/snapshot/results.json",
    "results/research/acg-followup/state/handoff_states.csv",
    "results/research/acg-followup/state/summary.json",
)


def build(*, all_phases=True):
    paths = [*FILES, *inventory.BASE]
    if all_phases:
        paths.extend(inventory.MORE)
    contents = {name: (ROOT / name).read_bytes() for name in inventory.checked_paths(paths)}
    contents["README.md"] = (ROOT / "docs/research/acg-followup/numerical-package.md").read_bytes()
    for name, raw in contents.items():
        inventory.inspect(name, raw)
    contents["SHA256SUMS"] = "".join(
        f"{hashlib.sha256(contents[name]).hexdigest()}  {name}\n" for name in sorted(contents)
    ).encode()
    result = io.BytesIO()
    with zipfile.ZipFile(result, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in sorted(contents):
            member = zipfile.ZipInfo(name, (2026, 12, 29, 0, 0, 0))
            member.create_system = 3
            member.external_attr = 0o100644 << 16
            member.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(member, contents[name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return result.getvalue(), contents


def isolated_check(data, contents, *, all_phases=True):
    with tempfile.TemporaryDirectory(prefix="acg-followup-check-") as directory:
        root = Path(directory)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if len(archive.namelist()) != len(contents) or set(archive.namelist()) != set(contents):
                raise ValueError("unexpected archive members")
            for name in contents:
                if Path(name).is_absolute() or ".." in Path(name).parts:
                    raise ValueError(f"unsafe archive path: {name}")
                if archive.read(name) != contents[name]:
                    raise ValueError(f"archive mismatch: {name}")
            archive.extractall(root)
        env = {k: os.environ[k] for k in ("PATH", "HOME", "LANG") if k in os.environ}
        # No site packages and no PYTHONPATH from the author's checkout.
        cmd = ["python3", "-E", "-S", "-B"]
        if all_phases:
            cmd += ["tools/acg_followup_verify.py"]
        else:
            code = (
                "import sys\nsys.path.insert(0,'tools')\nimport acg_followup_verify as v\n"
                "import acg_followup_analysis as a\nv.initial_pilots()\na.initial()"
            )
            cmd += ["-c", code]
        subprocess.run(cmd, cwd=root, check=True, env=env)
        subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=root, check=True, stdout=subprocess.DEVNULL)


def main():
    data, contents = build()
    isolated_check(data, contents)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    staged = OUTPUT.with_name(OUTPUT.name + ".tmp")
    staged.write_bytes(data)
    staged.replace(OUTPUT)
    print(f"Wrote {OUTPUT.relative_to(ROOT)}; SHA-256 {hashlib.sha256(data).hexdigest()}")


if __name__ == "__main__":
    main()
