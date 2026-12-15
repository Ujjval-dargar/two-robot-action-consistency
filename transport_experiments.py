"""Paired transport ablation. Run after improvement_experiments.py."""
import csv, json, hashlib
from pathlib import Path
import numpy as np
from mrac.simulation import BUNDLED_POLICIES, run_episode
from run_experiments import write_csv, interval

def main():
    out=Path('results/improved')
    rows=[]
    for blocked in (0,20):
        for seed in range(10 if blocked else 30):
            times=np.random.default_rng(seed+404).choice(200,blocked,replace=False).tolist()
            for p in BUNDLED_POLICIES:
                data,trace=run_episode(p, seed, blocked_steps=times, trace=True)
                assert data['status']=='complete'
                if blocked:
                    ref,original=run_episode(p.replace('_bundle','_sync'),seed,blocked_steps=times,trace=True)
                    rows.append(ref)
                else:
                    original=refs[p.replace('_bundle','_sync'),seed]
                assert len(original)==len(trace)==200
                for a,b in zip(original,trace):
                    for k in ['action0','action1','records','data_messages','disagreement','entropy']:
                        assert float(a[k])==float(b[k]),(p,seed,k)
                rows.append(data)
            write_csv(out/'transport.csv',rows)
        print('completed',blocked,flush=True)
    (out/'transport_config.json').write_text(json.dumps(dict(steps=200,main_seeds=30,blocked_seeds=10,blocked_steps=20,
        hashes={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in Path('mrac').glob('*.py')}),indent=2))

if __name__=='__main__':
    from collections import defaultdict
    refs=defaultdict(list)
    with open('results/improved/traces.csv') as f:
        for r in csv.DictReader(f):refs[r['policy'],int(r['seed'])].append(r)
    main()
