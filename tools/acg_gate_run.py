"""Preseal and run the offline, deliberately tiny gate feasibility pilot."""
import concurrent.futures
import json
import os
from pathlib import Path
import subprocess
import time

import acg_penalty_runs as study
import acg_release_runs as release

ROOT = study.ROOT
PRIVATE = ROOT / 'runs/research/acg-followup/gate'
PUBLIC = ROOT / 'results/research/acg-followup/gate'
PLAN = ROOT / 'docs/research/acg-followup/gate/protocol.md'
SCRIPT = ROOT / 'tools/acg_gate_run.mjs'
NODE = Path.home() / '.local/node/bin/node'
ARMS = ('own', 'immediate', 'donor', 'gate')


def main():
    pairs, arms = release.source()
    selected = [min(k for k in pairs if k[0] == track) for track in ('desert-1', 'winter-5')]
    schedule = [(*pair, receiver, policy) for pair in selected for receiver in release.RECEIVERS for policy in ARMS]
    sources = [PLAN, SCRIPT, Path(__file__).resolve(), release.JS, Path(release.__file__).resolve(),
               study.AUDIT / 'replay.json', release.DEV]
    sources += sorted(p for p in release.JS.parent.glob('*.mjs') if not p.name.startswith('acg_'))
    sources += [ROOT / f'runs/tas/{t}.json' for t in ('desert-1', 'winter-5')]
    sources += [study.path_for('dev', *pair) for pair in selected]
    sources += [release.HISTORY / f'swap-{t}.json' for t in ('desert-1', 'winter-5')]
    manifest = {'schedule': schedule, 'hashes': {str(p.relative_to(ROOT)): study.digest(p) for p in sources},
                'node': subprocess.check_output([str(NODE), '--version'], text=True).strip()}
    PRIVATE.mkdir(parents=True, exist_ok=True)
    PUBLIC.mkdir(parents=True, exist_ok=True)
    seal = PRIVATE / 'manifest.json'
    if seal.exists():
        assert study.read(seal) == manifest, 'Pilot inputs changed after sealing'
    else:
        study.write(seal, manifest)
    fingerprint = study.digest(seal)
    print('sealed', fingerprint, 'selected', selected, flush=True)

    def run(job):
        track, seed, worker, receiver, policy = job
        path = PRIVATE / ('-'.join(map(str, job)) + '.json')
        if path.exists():
            entry = study.read(path)
            assert entry['seal'] == fingerprint
            return entry['row']
        pair = release.payload((track, seed, worker, receiver, 0, 'immediate'), arms)['pair']
        payload = json.dumps({'pair': pair, 'receiver': receiver, 'policy': policy})
        p = subprocess.run(['nice', '-n', '8', str(NODE), str(SCRIPT)], input=payload, text=True,
                           cwd=ROOT, capture_output=True, check=True)
        row = json.loads(p.stdout)
        assert (row['track'],row['seed'],row['worker'],row['receiver'],row['policy']) == job
        assert row['charged_tick_equivalents'] <= row['cap']
        assert row['terminal'] in ('finish','deadline','no_candidate','limit','budget')
        assert (row['finish_ms'] is not None) == row['verified']
        study.write(path, {'seal': fingerprint, 'row': row})
        print('completed', job, row['terminal'], row['finish_ms'], row['wall_ms'], 'ms', flush=True)
        return row

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(run, schedule))
    assert study.digest(seal) == fingerprint
    for name, digest in manifest['hashes'].items():
        assert study.digest(ROOT / name) == digest, name
    study.write(PUBLIC / 'pilot.json', {'seal_sha256': fingerprint, 'protocol_sha256': study.digest(PLAN),
                                       'selected_pairs': selected, 'rows': rows})
    print('saved', len(rows), 'rows to', PUBLIC / 'pilot.json', flush=True)


if __name__ == '__main__':
    main()
