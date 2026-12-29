"""Run the bounded, offline recovery pilot; private transcripts stay in runs/."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

import acg_release_runs as release

S = release.study
ROOT = S.ROOT
PLAN = ROOT / 'docs/research/acg-followup/slack/protocol.md'
JS = ROOT / 'tools/acg_slack_sim.mjs'
RAW = ROOT / 'runs/research/acg-followup/slack'
OUT = ROOT / 'results/research/acg-followup/slack'


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def prepare():
    pairs, arms = release.source()
    chosen = [min(k for k in pairs if k[0] == name) for name in ('desert-1', 'winter-5')]
    tasks = [(*k, 'standard', 8000, mode, allowance, width)
             for k in chosen for mode in ('own', 'exchange')
             for allowance in (300, 2000) for width in (1, 4)]
    assert len(tasks) == 16
    files = [PLAN, JS, Path(__file__).resolve(), release.JS, release.DEV,
             ROOT / 'tools/polysim/acg_deadline.mjs', ROOT / 'tools/polysim/acg_penalty.mjs',
             ROOT / 'results/research/acg-exchange/deadline.json', *release.EXTRA,
             *sorted(p for p in (ROOT / 'tools/polysim').glob('*.mjs') if not p.name.startswith('acg_'))]
    files += [S.path_for('dev', *k) for k in chosen]
    files += [ROOT / f'runs/tas/{k[0]}.json' for k in chosen]
    files += [ROOT / 'results/research/acg-audit/replay.json']
    fingerprints = {str(p.relative_to(ROOT)): digest(p) for p in files}
    manifest = {'protocol':str(PLAN.relative_to(ROOT)), 'tasks':[list(t) for t in tasks],
                'files':fingerprints, 'node':subprocess.check_output([S.NODE, '--version'], text=True).strip()}
    assert manifest['node'] == 'v24.11.1', manifest['node']
    encoded = json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode()
    return tasks, arms, manifest, hashlib.sha256(encoded).hexdigest()


def private_path(task):
    return RAW / ('-'.join(map(str,task)) + '.json')


def validate(row, task):
    name, seed, worker, receiver, h, mode, allowance, width = task
    assert [row[k] for k in ('track','seed','worker','receiver','h','mode','allowance','width')] == list(task)
    assert row['ticks'] <= row['budget'] == 16_000_000
    assert row['terminal'] in ('finish','limit','no_candidate','budget')
    assert (row['terminal'] == 'finish') == (row['finish_ms'] is not None) == (row['verified'] is True)
    if row['finish_ms'] is not None:
        assert row['finish_ms'] <= row['base_ms'] + allowance
        assert row['verification_replay_ticks'] == row['finish_ms']
    assert row['ticks'] == row['base_ms'] + row['b'] + h + sum(x['ticks'] for x in row['path'])
    assert len(row['lock_sha256']) == len(row['prefix_sha256']) == 64


def main(jobs, dry_run):
    tasks, arms, manifest, seal = prepare()
    print('manifest', seal, 'jobs', len(tasks), 'schedule', tasks, flush=True)
    if dry_run:
        return
    def run(task):
        path = private_path(task)
        if path.exists():
            saved = S.read(path)
            assert saved['manifest_sha256'] == seal
            row = saved['row']
        else:
            payload = release.payload(task[:6], arms)
            payload.update(allowance=task[6], width=task[7])
            row = S.node(JS, payload=payload)
            validate(row,task)
            S.write(path, {'row':row, 'manifest_sha256':seal})
        validate(row,task)
        print('completed', task, row['terminal'], row['finish_ms'], row['ticks'], flush=True)
        return row
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        rows = list(pool.map(run,tasks))
    assert prepare()[3] == seal, 'inputs changed during acquisition'
    original = S.read(ROOT / 'results/research/acg-exchange/deadline.json')['rows']
    for row in rows:
        matches = [x for x in original if all(x[k] == row[k] for k in
                   ('track','seed','worker','receiver','h','mode'))]
        assert len(matches) == 1
        old = matches[0]
        assert row['prefix_sha256'] == old['prefix_sha256'] and row['lock_sha256'] == old['lock_sha256']
        if row['width'] == 1 and row['allowance'] == 300 and row['terminal'] != 'budget':
            assert row['terminal'] == old['terminal'] and row['finish_ms'] == old['finish_ms']
            assert [(x['a'],x['chosen'][0][1] if x['chosen'] else -1) for x in row['path']] == [
                (x['a'],x['index']) for x in old['path']]
    groups = {}
    for r in rows:
        k = tuple(r[x] for x in ('track','seed','worker','receiver','h','mode'))
        state = r['release']
        assert groups.setdefault(k,state) == state
    reduced = [{k:v for k,v in row.items() if k != 'recording'} for row in rows]
    S.write(OUT / 'pilot.json', {'manifest':manifest, 'manifest_sha256':seal, 'rows':reduced})
    print('validated all',len(rows),'runs, including replay checks',flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs',type=int,default=1)
    parser.add_argument('--dry-run',action='store_true')
    args = parser.parse_args()
    assert 1 <= args.jobs <= 2
    main(args.jobs,args.dry_run)
