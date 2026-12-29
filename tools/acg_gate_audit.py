"""Independently rerun each sealed pilot case sequentially in a fresh process."""
import json
import subprocess

import acg_gate_run as pilot
import acg_penalty_runs as study
import acg_release_runs as release


def stable(row):
    return {k: v for k, v in row.items() if k not in ('wall_ms', 'cpu_us')}


def main():
    manifest = study.read(pilot.PRIVATE / 'manifest.json')
    seal = study.digest(pilot.PRIVATE / 'manifest.json')
    for name, digest in manifest['hashes'].items():
        assert study.digest(study.ROOT / name) == digest
    pairs, arms = release.source()
    rows = []
    for raw_job in manifest['schedule']:
        job = tuple(raw_job)
        track, seed, worker, receiver, policy = job
        original = study.read(pilot.PRIVATE / ('-'.join(map(str, job)) + '.json'))
        assert original['seal'] == seal
        pair = release.payload((track, seed, worker, receiver, 0, 'immediate'), arms)['pair']
        result = subprocess.run(['nice', '-n', '8', str(pilot.NODE), str(pilot.SCRIPT)],
                                input=json.dumps({'pair': pair, 'receiver': receiver, 'policy': policy}),
                                text=True, cwd=study.ROOT, capture_output=True, check=True)
        repeated = json.loads(result.stdout)
        assert stable(repeated) == stable(original['row']), job
        rows.append({'track': track, 'seed': seed, 'worker': worker, 'receiver': receiver,
                     'policy': policy, 'wall_ms': repeated['wall_ms'], 'cpu_us': repeated['cpu_us']})
        study.write(pilot.PRIVATE / 'sequential-audit-checkpoint.json', {'seal': seal, 'rows': rows})
        print('reproduced', *job, repeated['terminal'], repeated['wall_ms'], 'ms', flush=True)
    study.write(pilot.PUBLIC / 'audit.json', {'seal_sha256': seal, 'method': 'fresh node process per case, sequential',
                                             'exact_non_timing_matches': len(rows), 'timing_rows': rows})


if __name__ == '__main__':
    main()
