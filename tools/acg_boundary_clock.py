"""Audit saved Clock finishes, reusing matching fully replayed release tapes."""
from collections import defaultdict
import json
import os
from pathlib import Path
import subprocess
import time

import acg_boundary_audit as audit
import acg_clock_runs as clock

s = audit.study
release = audit.release
OUT = audit.OUT
public = s.read(clock.OUT / 'clock.json')
manifest_path = s.RAW / 'clock-manifest.json'
seal = s.digest(manifest_path)
assert seal == public['manifest_sha256']
pairs, arms = release.source()
jobs = clock.schedule(pairs, arms)
assert s.read(manifest_path)['conditions']['schedule'] == [list(x) for x in jobs]
assert len(jobs) == len(public['rows']) == 488
base, other = clock.comparisons()
unique = defaultdict(dict)
aliases = defaultdict(list)
for job, recorded in zip(jobs, public['rows'], strict=True):
    state = s.read(s.path_for('clock', *job))
    assert state['manifest_sha256'] == seal
    row = state['row']
    clock.verify(row, job, pairs, arms, base, other)
    assert {k:v for k,v in row.items() if k != 'recording'} == recorded
    if row['finish_ms'] is None:
        assert 'recording' not in row
        continue
    assert row['verified'] is True and 'recording' in row
    key = (row['track'], row['input_sha256'], row['finish_ms'])
    item = {k:row[k] for k in ('input_sha256','finish_ms','recording')}
    assert unique[row['track']].setdefault(key,item) == item
    aliases[key].append(list(job))
assert sum(len(x) for x in aliases.values()) == public['verified']
prior = s.read(OUT / 'full.json')
assert prior['summary']['mode'] == 'full'
lookup = {(t['track'],r['input_sha256'],r['finish_ms']):r
          for t in prior['tracks'] for r in t['rows']}
tic = time.monotonic()
out = []
for track, candidates in sorted(unique.items()):
    reused = [key for key in candidates if key in lookup]
    new = [value for key,value in candidates.items() if key not in lookup]
    # The independently reloaded reference must agree with the earlier one.
    payload = {'track':track,'rows':new}
    data = json.loads(subprocess.check_output([str(audit.NODE),str(audit.JS)],
                       input=json.dumps(payload),text=True,cwd=s.ROOT,
                       env={**os.environ,'OMP_NUM_THREADS':'1'}))
    assert data['reference'] == next(t['reference'] for t in prior['tracks'] if t['track']==track)
    rows = data['rows'] + [{k:v for k,v in lookup[key].items() if k != 'jobs'} for key in reused]
    for row in rows:
        key = (track,row['input_sha256'],row['finish_ms'])
        row['jobs'] = aliases[key]
    out.append({'track':track,'reference':data['reference'],'rows':rows,
                'reused':len(reused),'newly_replayed':len(new)})
    print(track,'reused',len(reused),'newly replayed',len(new),
          'elapsed seconds',round(time.monotonic()-tic,2),flush=True)
all_rows = [r for t in out for r in t['rows']]
late = [r for r in all_rows if max(r['lateness_ms'],default=-999999)>0]
summary = {'clock_manifest_sha256':seal,'clock_public_sha256':s.digest(clock.OUT/'clock.json'),
           'release_audit_sha256':s.digest(OUT/'full.json'),
           'audit_code_sha256':s.digest(Path(__file__)),
           'scheduled_jobs':len(jobs),'successful_jobs':public['verified'],
           'unique_successful_transcripts':len(all_rows),
           'reused_release_transcripts':sum(t['reused'] for t in out),
           'newly_replayed_transcripts':sum(t['newly_replayed'] for t in out),
           'strict_late_unique':len(late),'strict_late_jobs':sum(len(r['jobs']) for r in late),
           'boundary_unique':sum(any(x == 0 for x in r['lateness_ms']) for r in all_rows),
           'seconds':round(time.monotonic()-tic,2)}
(OUT/'clock.json').write_text(json.dumps({'summary':summary,'tracks':out},indent=2)+'\n')
print(json.dumps(summary,indent=2),flush=True)
