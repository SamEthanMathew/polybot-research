"""Reproduce ten handoff records independently; never print private controls."""
import csv
import json
import math
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'results/research/acg-followup/state/handoff_states.csv'
NODE = Path.home()/'.local/node/bin/node'
rows = list(csv.DictReader(OUT.open(newline='')))
tracks = sorted({r['track'] for r in rows})
fields = ('separation_m','heading_deg','speed_standard_mps','speed_once_mps',
          'speed_gap_mps','velocity_gap_10ms_mps')
for track in tracks:
    subset = [r for r in rows if r['track']==track]
    chosen = [min(subset,key=lambda r:(int(r['seed']),int(r['worker']),r['donor'])),
              max(subset,key=lambda r:float(r['speed_gap_mps']))]
    cases=[]
    for r in chosen:
        path=ROOT/f"runs/research/acg-extension/dev/{track}-{r['seed']}-{r['worker']}.json"
        orig=json.loads(path.read_text())['rows']
        arms={x['scheme']:{k:x[k] for k in ('finish_ms','input_sha256','recording')}
              for x in orig if x['scheme'] in ('standard','once')}
        assert len(arms)==2
        split={x['first_split'] for x in orig if x['scheme'] in arms}
        assert split=={int(r['b'])-1000}
        cases.append(dict(seed=int(r['seed']),worker=int(r['worker']),donor=r['donor'],
                          b=int(r['b']),arms=arms))
    proc=subprocess.run(['nice','-n','10',str(NODE),str(ROOT/'tools/acg_handoff_review_replay.mjs')],
                        input=json.dumps(dict(name=track,cases=cases)),text=True,
                        cwd=ROOT,check=True,capture_output=True)
    reconstructed=json.loads(proc.stdout)
    for row,actual in zip(chosen,reconstructed,strict=True):
        assert (int(row['seed']),int(row['worker']),row['donor']) == (actual['seed'],actual['worker'],actual['donor'])
        for key in fields:
            assert math.isclose(float(row[key]),actual[key],rel_tol=1e-11,abs_tol=1e-10),(track,key)
        for key in ('contacts_standard','contacts_once','checkpoint_standard','checkpoint_once'):
            assert row[key]==str(actual[key]),(track,key)
    print(track,'independent replays matched',len(chosen),'cases',flush=True)
print('All ten sampled state measurements independently matched.')
