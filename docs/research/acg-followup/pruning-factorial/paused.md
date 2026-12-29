# Pause and safe resumption

The user requested a pause on 27 December 2026. Dispatch was stopped and the in-flight worker was terminated. Nine of the 16 fixed jobs are complete, one was interrupted, and six remain pending. The interrupted job is Winter 3 / Once, seed 7, worker 0, short horizon with legacy cutoff. It has **no scientific outcome**; its ledger status is `technical_interruption`. The completed Summer 7 original + disabled-cutoff job is **budget censored**, not a failed finish. The complete reduced [ledger](../../../../results/research/acg-followup/pruning-factorial/factorial.json) and [interruption event](../../../../results/research/acg-followup/pruning-factorial/interruption.json) preserve all entries. The pre-interruption ledger snapshot is stored privately in `runs/research/acg-followup/pruning-factorial/interrupted-ledger-before.json`.

After stopping, the complete original input seal was rechecked and all nine completed private rows were matched to their reduced rows and existing pilot/historical comparator checks. No worker remains running. The manifest SHA-256 is `5734e2ad17cfc6ea16a6dd886495011a092db6835b81735f495f5b5b25d5a77e`. No original sealed source study was changed. The [original fixed protocol](protocol.md) remains in force, including the 8M cap and one low-priority worker.

To resume, first verify the manifest and completed comparisons using the following read-only commands; they start no simulations:

```bash
python3 - <<'PY'
import sys
sys.path.insert(0, 'tools')
import acg_pruning_factorial_runs as f
import acg_pruning_runs as p
pairs, arms, manifest = f.prepare()
seal = f.sealcheck(manifest)
data = p.read(f.OUT / 'factorial.json')
assert data['manifest_sha256'] == seal
assert [e['job'] for e in data['jobs']] == [list(j) for j in f.SCHEDULE]
old = p.read(p.OUT / 'pilot.json')
historical = p.read(f.R / 'results/research/acg-exchange/deadline.json')
for e in data['jobs']:
    if e['status'] != 'completed':
        continue
    job = tuple(e['job'])
    private = p.read(f.RAW / ('-'.join(map(str, job)) + '.json'))
    assert private['manifest_sha256'] == seal
    assert {k: v for k, v in private['row'].items() if k != 'recording'} == e['row']
    assert f.validate(private['row'], job, pairs, arms, old, historical) == e['comparison']
print('Seal and completed comparisons verified.')
PY
```

After confirming the prior process is absent and that this check passes, change only the one `technical_interruption` status back to `pending` and remove its `interruption_reason`; retain the top-level interruption event, snapshot, and all completed entries. Then run `python3 tools/acg_pruning_factorial_runs.py --run`. The driver restarts that entire arm from scratch, completes all six later arms in their original order, and continues to refuse unexplained running or error states. Never invent or retain a partially generated outcome. Run the report script only after all 16 jobs are completed, and independently audit the final ledger and comparator checks before making claims.

A separate [uniform-16M protocol draft](../pruning-factorial-16m/protocol.md), cap-only driver and engineering test were started but were **not sealed, completed or run**. The 8M results have now been observed; any 16M continuation is explicitly adaptive. The draft's two-stage source/data commitment and predetermined reuse rules require completion, testing and a new local seal before any 16M data are collected. Do not treat it as a finished or preregistered study.
