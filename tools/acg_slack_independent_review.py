"""Review the complete fixed pilot and independently replay all finishes.

Guard against looking at incomplete outcomes: no result row is read before
all sixteen scheduled private records and the aggregate file exist.
"""
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import subprocess
import acg_slack_runs as pilot

s = pilot.S
tasks, arms, manifest, seal = pilot.prepare()
paths = [pilot.private_path(t) for t in tasks]
assert len(tasks) == 16 and len(set(tasks)) == 16
assert all(p.exists() for p in paths), 'Do not inspect outcomes until every scheduled job exists'
assert (pilot.OUT/'pilot.json').exists(), 'Wait for the aggregate acquisition checks'
public = s.read(pilot.OUT/'pilot.json')
assert public['manifest'] == manifest and public['manifest_sha256'] == seal
assert len(public['rows']) == 16
old = s.read(s.ROOT/'results/research/acg-exchange/deadline.json')['rows']
lookup = {(r['track'],r['seed'],r['worker'],r['receiver'],r['h'],r['mode']):r for r in old}
rows=[]
finish_by_track=defaultdict(list)
releases={}
draws={}
orig_matches=[]
for task,path,published in zip(tasks,paths,public['rows'],strict=True):
    saved=s.read(path)
    assert saved['manifest_sha256']==seal
    row=saved['row']; pilot.validate(row,task)
    assert {k:v for k,v in row.items() if k!='recording'}==published
    assert ('recording' in row)==(row['verified'] is True)
    assert row['game_verify_ticks']=='unmetered'
    assert (row['verification_replay_ticks']==row['finish_ms']) if row['finish_ms'] else row['verification_replay_ticks']==0
    pair=(row['track'],row['seed'],row['worker'])
    assert draws.setdefault(pair,row['draws_at_release'])==row['draws_at_release']
    release_key=(*pair,row['mode'])
    assert releases.setdefault(release_key,row['release'])==row['release']
    prev=row['draws_at_release']
    for i,decision in enumerate(row['path']):
        assert decision['a']==row['b']+row['h']+1000*i
        n=decision['members']; assert 1<=n<=row['width']
        assert decision['candidates']==128+n
        a=decision['a']; end_segment=min(a+1000,row['base_ms']+row['allowance'])
        end=min(end_segment+3000,row['base_ms']+row['allowance'])
        bound=(128+n)*(end-a)+row['width']*(end_segment-a)
        assert 0<decision['ticks']<=bound
        assert decision['draws']>prev; prev=decision['draws']
        chosen=decision['chosen']; assert len(chosen)<=row['width']
        assert len({tuple(x) for x in chosen})==len(chosen)
        for parent,index in chosen:
            assert 0<=parent<n and 0<=index<=128//n+(parent<128%n)
    assert row['ticks']==row['base_ms']+row['b']+row['h']+sum(d['ticks'] for d in row['path'])
    earlier=lookup[(*pair,row['receiver'],row['h'],row['mode'])]
    assert row['prefix_sha256']==earlier['prefix_sha256'] and row['lock_sha256']==earlier['lock_sha256']
    if row['width']==1 and row['allowance']==300 and row['terminal']!='budget':
        assert row['terminal']==earlier['terminal'] and row['finish_ms']==earlier['finish_ms']
        assert row['ticks']==earlier['ticks']
        assert [(x['a'],x['chosen'][0][1] if x['chosen'] else -1,x['draws'],x['ticks']) for x in row['path']]==[(x['a'],x['index'],x['draws'],x['steps']) for x in earlier['path']]
        assert row['input_sha256']==earlier['input_sha256']
        orig_matches.append(list(task))
    if row['finish_ms'] is not None:
        finish_by_track[row['track']].append({k:row[k] for k in ('finish_ms','input_sha256','recording','end_checkpoint')}|{'id':list(task)})
    rows.append(row)

# The own continuations come from the prior verified sources, and are checked
# separately after acquisition. They are not a 17th/18th pilot assignment.
for task in [tasks[0],tasks[8]]:
    payload=pilot.release.payload(task[:6],arms); original=payload['pair']['standard']
    assert original['finish_ms']<=arms[task[:4]]['base_ms']+300
    finish_by_track[task[0]].append({**original,'id':['post-acquisition-own-reference',task[0]]})
replay=[]
node=Path.home()/'.local/node/bin/node'
for track,entries in sorted(finish_by_track.items()):
    proc=subprocess.run(['nice','-n','10',str(node),str(s.ROOT/'tools/acg_slack_independent_replay.mjs')],
                        input=json.dumps({'name':track,'rows':entries}),text=True,cwd=s.ROOT,
                        check=True,capture_output=True,env={**os.environ,'OMP_NUM_THREADS':'1'})
    results=json.loads(proc.stdout)
    assert len(results)==len(entries)
    replay.extend(results)
    print(track,'independent successful replay checks',len(results),flush=True)

output={'manifest_sha256':seal,'pilot_json_sha256':s.digest(pilot.OUT/'pilot.json'),
        'review_python_sha256':s.digest(Path(__file__)),
        'review_js_sha256':s.digest(s.ROOT/'tools/acg_slack_independent_replay.mjs'),
        'scheduled_jobs':len(tasks),'terminal_counts':dict(Counter(r['terminal'] for r in rows)),
        'width_one_old_path_exact_matches':orig_matches,'verified_replays':replay,
        'post_acquisition_own_reference_checks':2,
        'rows':[{k:v for k,v in row.items() if k!='recording'} for row in rows]}
(pilot.OUT/'independent-audit.json').write_text(json.dumps(output,indent=2,sort_keys=True)+'\n')
print('Independently audited all 16 cells, all saved successful tapes and two old own references.')
