"""Paired reproduction of the two PPT 1 settings with explicit packet choices."""
from pathlib import Path
import numpy as np, json, hashlib, platform
from mrac.model import GridModel
from mrac.simulation import run_episode
from run_experiments import write_csv
out=Path('results/paper_check')
policies=['always','never','exact_selective','exact_all','exact_bundle','hybridpac_bundle','hybridsprt_bundle']
if __name__=='__main__':
 out.mkdir(parents=True,exist_ok=True)
 rows=[]
 for moves,blocked in [(4,0),(8,20)]:
  for seed in range(10):
   times=sorted(np.random.default_rng(seed+404).choice(200,blocked,replace=False).tolist())
   for p in np.roll(policies,seed).tolist():
    r,trace=run_episode(p,seed,200,GridModel(moves=moves),blocked_steps=times,trace=True)
    assert r['status']=='complete' and len(trace)==200,r
    assert all(t['data_messages']+t['control_messages']==0 for t in trace if t['time'] in times)
    assert sum(t['action0']!=t['action1'] for t in trace)==r['disagreements']
    rows.append(dict(moves=moves,**r))
    write_csv(out/f'{moves}_{seed}_{p}.csv',trace)
   write_csv(out/'missions.csv',rows)
   print(moves,seed,flush=True)
 (out/'config.json').write_text(json.dumps(dict(policies=policies,python=platform.python_version(),seeds=list(range(10)),steps=200,source={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in Path('mrac').glob('*.py')}),indent=2))
