"""Run the one-case state-layout diagnostic after the first technical stop."""

from pathlib import Path
import acg_fixed_runs as fixed
import acg_release_runs as source
import acg_slot_replay_first as first

study, arms, _, _ = first.prepare()
folder = study.raw.parent / "diagnostic"
folder.mkdir(mode=0o700, exist_ok=False)
script = Path(__file__).resolve().with_suffix(".mjs")
files = [script, Path(__file__), script.with_name("acg_slot_replay_payload.mjs"), study.plan, study.ledger,
         study.raw / "job-0000.json", study.raw / "error-0001.json",
         fixed.DOC / "slot-replay/diagnostic-plan.md"]
seal = study.check(full=True)
job = study.jobs[1]
assert job == ("desert-1", 7, 0, "standard", 8000, "own", "positive")
fixed.write(folder / "manifest.json", dict(first=seal, job=job, cap=1702139, started=fixed.now(),
                                          files={str(p): fixed.sha(p) for p in files}))
payload = source.payload(job[:6], arms)
payload.update(cutoff="legacy", max_steps=1702139)
try:
    out = fixed.node(script, payload, timeout=3600)
except Exception as e:
    fixed.write(folder / "error.json", dict(name=type(e).__name__, stderr=getattr(e, "stderr", None)))
    raise
fixed.write(folder / "result.json", dict(ended=fixed.now(), data=out))
assert study.check(full=True) == seal
assert out["ticks"] <= 1702139
print("Diagnostic complete", len(out["changes"]), "record differences")
