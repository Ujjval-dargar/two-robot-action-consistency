"""Paired comparison. Keep the previously audited simulator files unchanged."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from mrac import simulation as sim
from mrac.algorithms import Settings
from mrac.model import GridModel
from run_experiments import write_csv
import sys
out=Path('results/sampling_trial')
original_verify=sim.verify
def counted_verify(*args,**kwargs):
    d=original_verify(*args,**kwargs)
    for v in d.spaces.values():
        v.engine='sample-pure'
        v.draws=v.evaluated
    return d

def trial(task):
    scenario,seed,method=task
    moves=4 if scenario=='clear' else 8
    blocked={'clear':[], 'random':sorted(np.random.default_rng(seed+404).choice(200,20,replace=False).tolist()),
             'bursts':[i for start in (40,120) for i in range(start,start+10)]}[scenario]
    policy=method
    settings=Settings()
    if method in ('pac','sprt'):
        sim.verify=counted_verify
        policy=method+'_bundle'
        if policy not in sim.BUNDLED_POLICIES: sim.BUNDLED_POLICIES+=(policy,)
    elif method.endswith('4'):
        policy='hybrid'+method[:-1]+'_bundle'
        settings.hybrid_exact_states=4
    elif method.startswith('ref'):
        from reference_trial import reference_plan
        sim.plan=reference_plan
    try:
        r,trace=sim.run_episode(policy,seed,200,GridModel(moves=moves),settings,blocked,True)
    finally:
        sim.plan=original
        sim.verify=original_verify
    assert r['status']=='complete',r
    assert all(not t['data_messages'] and not t['control_messages'] for t in trace if t['time'] in blocked)
    assert r['delivered_messages']==sum(t['data_messages']+t['control_messages'] for t in trace)
    write_csv(out/f'{scenario}_{seed}_{method}.csv',trace)
    return dict(scenario=scenario,method=method,open_errors=sum(t['disagreement'] for t in trace if t['time'] not in blocked),**r)
original=sim.plan
if __name__=='__main__':
    out.mkdir(exist_ok=True,parents=True)
    batch=sys.argv[1]
    methods=sys.argv[2:]
    seeds=range(10,30) if batch=='holdout' else range(10)
    tasks=[(s,i,m) for i in seeds for s in ['clear','random','bursts'] for m in np.roll(methods,i).tolist()]
    with ProcessPoolExecutor(5) as pool:
        rows=[]
        for row in pool.map(trial,tasks):
            rows.append(row)
            if len(rows)%15==0: print(len(rows),flush=True)
    write_csv(out/(batch+'.csv'),rows)
