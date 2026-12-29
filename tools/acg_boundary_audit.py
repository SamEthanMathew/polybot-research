"""Audit recorded release finishes offline, without touching the sealed study.

The pilot processes two distinct inputs per track. --full performs the complete
replay, after verifying every original scheduled job and reduced public row.
"""
import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import subprocess
import time

import acg_release_runs as release
import acg_penalty_runs as study

ROOT = study.ROOT
OUT = ROOT / 'results/research/acg-followup/boundary'
JS = ROOT / 'tools/acg_boundary_replay.mjs'
NODE = Path.home() / '.local/node/bin/node'

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--full', action='store_true')
    args = parser.parse_args()
    public = study.read(release.OUT / 'release.json')
    manifest_path = study.RAW / 'release-manifest.json'
    seal = study.digest(manifest_path)
    assert seal == public['manifest_sha256']
    pairs, arms = release.source()
    controls, jobs = release.schedule(pairs, arms)
    schedule = controls + jobs
    manifest = study.read(manifest_path)['conditions']
    assert manifest['schedule'] == [list(x) for x in schedule]
    assert len(schedule) == len(public['rows']) == 1718
    unique = defaultdict(dict)
    aliases = defaultdict(list)
    for job, recorded in zip(schedule, public['rows'], strict=True):
        state = study.read(study.path_for('release', *job))
        assert state['manifest_sha256'] == seal
        row = state['row']
        release.verify(row, job, pairs, arms)
        assert {k:v for k,v in row.items() if k != 'recording'} == recorded
        if row['finish_ms'] is None:
            assert 'recording' not in row
            continue
        assert row['verified'] is True and 'recording' in row
        key = (row['track'], row['input_sha256'], row['finish_ms'])
        item = {k:row[k] for k in ('input_sha256', 'finish_ms', 'recording')}
        previous = unique[row['track']].setdefault(key, item)
        assert previous == item, 'same hash has different encoded recording'
        aliases[key].append(dict(job=list(job), control=row['control']))
    assert sum(len(x) for x in aliases.values()) == public['verified'] == 1232
    print('validated: scheduled', len(schedule), 'successful 1232, unique',
          sum(map(len, unique.values())), 'per track',
          {t:len(v) for t,v in unique.items()}, flush=True)
    tic = time.monotonic()
    result = []
    for track, candidates in sorted(unique.items()):
        rows = list(candidates.values())
        if not args.full:
            rows = rows[:2]
        payload = {'track':track, 'rows':rows}
        output = json.loads(subprocess.check_output([str(NODE), str(JS)], input=json.dumps(payload),
                              text=True, cwd=ROOT, env={**os.environ, 'OMP_NUM_THREADS':'1'}))
        for row in output['rows']:
            key = (track, row['input_sha256'], row['finish_ms'])
            row['jobs'] = aliases[key]
        result.append(output)
        print(track, 'replayed', len(rows), 'distinct; cumulative seconds',
              round(time.monotonic()-tic, 2), flush=True)
    all_rows = [(t['track'],r) for t in result for r in t['rows']]
    strict_late = [(t,r) for t,r in all_rows if max(r['lateness_ms'], default=-999999)>0]
    on_boundary = sum(any(x == 0 for x in r['lateness_ms']) for _,r in all_rows)
    summary = {'mode':'full' if args.full else 'pilot', 'release_manifest_sha256':seal,
               'release_public_sha256':study.digest(release.OUT / 'release.json'),
               'replay_audit_js_sha256':study.digest(JS),
               'replay_audit_python_sha256':study.digest(Path(__file__)),
               'replay_metadata_sha256':study.digest(study.AUDIT / 'replay.json'),
               'node_sha256':study.digest(NODE),
               'scheduled_jobs':len(schedule), 'successful_jobs':public['verified'],
               'unique_successful_transcripts':sum(map(len,unique.values())),
               'replayed_unique':len(all_rows), 'replayed_jobs':sum(len(r['jobs']) for _,r in all_rows),
               'strict_late_unique':len(strict_late),
               'strict_late_jobs':sum(len(r['jobs']) for _,r in strict_late),
               'boundary_unique':on_boundary, 'seconds':round(time.monotonic()-tic,2)}
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / ('full.json' if args.full else 'pilot.json')
    path.write_text(json.dumps({'summary':summary, 'tracks':result}, indent=2)+'\n')
    print(json.dumps(summary, indent=2), flush=True)

if __name__ == '__main__':
    main()
