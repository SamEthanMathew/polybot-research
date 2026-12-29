"""Rerun all eight fixed pruning jobs in fresh processes; never publish controls."""

import json
import subprocess
import time

import acg_pruning_runs as pilot


def main():
    jobs, pairs, arms, manifest, flow = pilot.prepare()
    seal = pilot.assert_seal(manifest)
    data = pilot.read(pilot.OUT / "pilot.json")
    assert data["completed"] and data["manifest_sha256"] == seal
    assert [x["job"] for x in data["jobs"]] == [list(job) for job in jobs]
    checks = []
    for job, previous in zip(jobs, data["jobs"], strict=True):
        assert previous["status"] == "completed"
        pilot.assert_seal(manifest)
        payload = pilot.release.payload(job[:6], arms)
        payload["policy"] = job[6]
        start = time.monotonic()
        proc = subprocess.run(
            ["nice", "-n", "8", str(pilot.NODE), str(pilot.SCRIPT)],
            cwd=pilot.ROOT,
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            check=True,
            timeout=2400,
        )
        raw = json.loads(proc.stdout)
        pilot.validate(raw, job, pairs, arms)
        # The private recordings are not included in the reduced artifact.
        fresh = {k: v for k, v in raw.items() if k not in ("recording", "cpu_us", "wall_ms")}
        old = {k: v for k, v in previous["row"].items() if k not in ("cpu_us", "wall_ms")}
        assert fresh == old, f"replayed result changed: {job}"
        check = {
            "job": list(job),
            "matched_non_timing_fields": True,
            "ticks": raw["ticks"],
            "replay_wall_ms": round((time.monotonic() - start) * 1000),
        }
        if raw["finish_ms"] is not None:
            verify = subprocess.run(
                ["nice", "-n", "8", str(pilot.NODE), str(pilot.VERIFY)],
                cwd=pilot.ROOT,
                input=json.dumps(raw),
                text=True,
                capture_output=True,
                check=True,
                timeout=300,
            )
            result = json.loads(verify.stdout)
            assert result["fresh_process_verified"] and not result["strict_violations"]
            check["fresh_success_verified"] = True
        checks.append(check)
        print(pilot.track_label(job), "matches", flush=True)
    pilot.assert_seal(manifest)
    out = {
        "manifest_sha256": seal,
        "pilot_sha256": pilot.sha(pilot.OUT / "pilot.json"),
        "jobs": checks,
        "scope": "same simulator and same planner code in fresh processes; no independent physics",
        "all_matched": True,
        "eligible_count": flow["continuation_pruned"],
    }
    pilot.write(pilot.OUT / "audit.json", out)
    print("Matched all eight non-timing records in fresh processes.", flush=True)


if __name__ == "__main__":
    main()
