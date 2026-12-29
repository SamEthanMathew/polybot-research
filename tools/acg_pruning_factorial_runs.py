"""Locally sealed adaptive cutoff-factorial follow-up; never publish recordings."""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
import acg_pruning_runs as pilot

R = pilot.ROOT
DOC = R / 'docs/research/acg-followup/pruning-factorial/protocol.md'
RAW = R / 'runs/research/acg-followup/pruning-factorial'
OUT = R / 'results/research/acg-followup/pruning-factorial'
DRIVER = R / 'tools/acg_pruning_factorial_run.mjs'
SCHEDULE = [
    (track, seed, worker, receiver, 8000, 'exchange', policy, cutoff)
    for track,seed,worker,receiver in [('desert-1',7,0,'once'),('summer-7',8,1,'standard'),
                                        ('winter-3',7,0,'once'),('winter-5',7,2,'standard')]
    for policy,cutoff in [('original','legacy'),('short','legacy'),('original','disabled'),('short','disabled')]
]

def prepare():
    _, pairs, arms, base, _ = pilot.prepare()
    files = dict(base['files'])
    extra = [DOC, DRIVER, Path(__file__).resolve(), R/'tools/acg_pruning_factorial_contract.mjs',
             R/'tools/acg_pruning_factorial_test.mjs', pilot.OUT/'pilot.json', pilot.OUT/'audit.json',
             R/'results/research/acg-exchange/deadline.json']
    for p in extra:
        files[str(p.resolve())] = pilot.sha(p)
    return pairs, arms, {'schedule':[list(j) for j in SCHEDULE], 'cap':8000000,
                         'node':base['node'], 'python':base['python'], 'git':base['git'],
                         'files':dict(sorted(files.items()))}

def sealcheck(manifest):
    assert pilot.read(RAW/'manifest.json') == manifest, 'manifest mismatch'
    for p,h in manifest['files'].items():
        assert pilot.sha(Path(p)) == h, f'input changed: {p}'
    return pilot.sha(RAW/'manifest.json')

def comparable(row):
    return {k:v for k,v in row.items() if k not in ('recording','cpu_us','wall_ms','cutoff')}

def validate(row, job, pairs, arms, oldpilot, historical):
    track,seed,worker,receiver,h,mode,policy,cutoff=job
    assert [row[k] for k in ('track','seed','worker','receiver','h','mode','policy','cutoff')] == list(job)
    assert row['base_ms']==arms[track,seed,worker,receiver]['base_ms']
    assert row['b']==pairs[track,seed,worker]['b'] and row['cap']==8000000
    assert row['ticks']==row['base_ms']+row['prefix_ticks']+sum(p['steps'] for p in row['path']) <= row['cap']
    assert row['terminal'] in ('finish','no_candidate','limit','budget')
    assert (row['finish_ms'] is not None)==(row['terminal']=='finish')==(row['verified'] is True)==('recording' in row)
    assert row['finish_ms'] is None or row['finish_ms']<=row['base_ms']+300
    assert all(0<=p['finite']<=129 and 0<=p['expired_at_horizon']<=129 for p in row['path'])
    assert all(p['a']==row['b']+h+1000*i for i,p in enumerate(row['path']))
    old=next(x['row'] for x in oldpilot['jobs'] if x['job']==list(job[:7]))
    assert all(row[k]==old[k] for k in ('stream','base_ms','prefix_ticks','draws','prefix_sha256','lock_sha256'))
    comparison={}
    if cutoff=='legacy':
        assert comparable(row)=={k:v for k,v in old.items() if k not in ('cpu_us','wall_ms')}, 'legacy pilot mismatch'
        comparison['pilot_complete_non_timing_match']=True
    if cutoff=='disabled' and policy=='original':
        found=[x for x in historical['rows'] if all(x[k]==row[k] for k in ('track','seed','worker','receiver','h','mode'))]
        assert len(found)==1
        prior=found[0]
        fields=('a','steps','draws','index')
        observed=[{k:p[k] for k in fields} for p in row['path']]
        assert observed==prior['path'][:len(observed)], 'historical path mismatch'
        assert all(row[k]==prior[k] for k in ('stream','base_ms','prefix_ticks','draws','prefix_sha256','lock_sha256'))
        comparison['historical_decision_prefix_match']=True
        comparison['historical_decisions_matched']=len(observed)
        if row['terminal']!='budget':
            assert len(observed)==len(prior['path'])
            assert all(row[k]==prior[k] for k in ('terminal','end_frame','ticks','finish_ms','input_sha256'))
            comparison['historical_complete_match']=True
        else:
            comparison['historical_complete_match']=None
    return comparison

def run(pairs, arms, manifest):
    seal=sealcheck(manifest)
    ledger=OUT/'factorial.json'
    if ledger.exists():
        result=pilot.read(ledger)
        assert result['manifest_sha256']==seal and [x['job'] for x in result['jobs']]==[list(j) for j in SCHEDULE]
    else:
        result={'protocol':'adaptive-pruning-cutoff-factorial','manifest_sha256':seal,'completed':False,
                'jobs':[{'job':list(j),'status':'pending'} for j in SCHEDULE]}
        pilot.write(ledger,result)
    oldpilot=pilot.read(pilot.OUT/'pilot.json')
    assert oldpilot['completed'] and pilot.read(pilot.OUT/'audit.json')['all_matched']
    historical=pilot.read(R/'results/research/acg-exchange/deadline.json')
    for job,entry in zip(SCHEDULE,result['jobs'],strict=True):
        if entry['status']=='completed': continue
        assert entry['status']=='pending', 'interrupted/error job requires inspection; dispatch stopped'
        sealcheck(manifest)
        entry['status']='running'
        pilot.write(ledger,result)
        start=time.monotonic()
        name='-'.join(map(str,job))
        try:
            payload=pilot.release.payload(job[:6],arms)
            payload.update(policy=job[6],cutoff=job[7])
            proc=subprocess.run(['nice','-n','8',str(pilot.NODE),str(DRIVER)],cwd=R,input=json.dumps(payload),
                                capture_output=True,text=True,check=True,timeout=2400)
            row=json.loads(proc.stdout)
            comparison=validate(row,job,pairs,arms,oldpilot,historical)
            pilot.write(RAW/(name+'.json'),{'row':row,'manifest_sha256':seal})
            verification=None
            if row['finish_ms'] is not None:
                proc=subprocess.run(['nice','-n','8',str(pilot.NODE),str(pilot.VERIFY)],cwd=R,input=json.dumps(row),
                                    capture_output=True,text=True,check=True,timeout=300)
                verification=json.loads(proc.stdout)
                assert verification['fresh_process_verified']
                if job[7]=='legacy':
                    assert verification['strict_violations']==[], 'legacy strict checkpoint violation; inspection required'
            entry.update(status='completed',row={k:v for k,v in row.items() if k!='recording'},comparison=comparison,
                         verification=verification,acquisition_verification_replay_ticks=row['finish_ms'] or 0,
                         acquisition_verifier_calls=int(row['finish_ms'] is not None),
                         total_wall_ms=round(1000*(time.monotonic()-start)))
            pilot.write(ledger,result)
            print(name, row['terminal'], 'ticks', row['ticks'],flush=True)
        except Exception as exc:
            entry.update(status='technical_error',error_type=type(exc).__name__)
            pilot.write(ledger,result)
            pilot.write(RAW/(name+'-error.json'),{'error':repr(exc)})
            print(name,'technical error; dispatch stopped',flush=True)
            raise
    sealcheck(manifest)
    result['completed']=True
    pilot.write(ledger,result)
    print('Completed 16 fixed jobs.',flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--seal',action='store_true')
    g.add_argument('--run',action='store_true')
    args=p.parse_args()
    os.chdir(R)
    pairs,arms,manifest=prepare()
    if args.seal:
        assert not RAW.exists() and not (OUT/'factorial.json').exists()
        RAW.mkdir(parents=True,mode=0o700)
        RAW.chmod(0o700)
        pilot.write(RAW/'manifest.json',manifest)
        print('Sealed',len(SCHEDULE),'fixed jobs; manifest',pilot.sha(RAW/'manifest.json'))
    else:
        run(pairs,arms,manifest)

if __name__=='__main__': main()
