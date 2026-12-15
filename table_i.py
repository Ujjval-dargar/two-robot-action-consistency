from sampling_trial import sim,GridModel,np,ProcessPoolExecutor,write_csv,Path,original
from reference_trial import reference_plan
out=Path('results/table_i')
cases=[(0,4,0),(0,4,1),(0,8,0),(0,8,1),(20,8,0),(20,8,1),(30,8,0)]
names={'never':'Baseline-II','always':'Baseline-I','exact_all':'ENFORCEAC','refbase':'No sampling','reffastpac':'Improved PAC','reffastsprt':'Improved SPRT'}
def run(task):
    k,i,m=task
    n,moves,prior=cases[k]
    b=sorted(np.random.default_rng(i+404).choice(200,n,replace=False).tolist())
    sim.plan=reference_plan if m.startswith('ref') else original
    try:
        r,t=sim.run_episode(m,i,200,GridModel(moves=moves),blocked_steps=b,trace=True,prior_mode='informative_synthetic' if prior else 'maximum_entropy')
    finally:
        sim.plan=original
    assert len(t)==200 and r['status']=='complete',r
    assert all(t[j]['data_messages']+t[j]['control_messages']==0 for j in b)
    assert sum(x['action0']!=x['action1'] for x in t)==r['disagreements']
    assert sum(x['data_messages']+x['control_messages'] for x in t)==r['delivered_messages']
    if m!='never':assert not any(x['disagreement'] for x in t if x['time'] not in b)
    if m=='always':assert r['delivered_messages']==400-2*n
    return dict(case=k,restrictions=n,moves=moves,initialization='Entropy-Init' if prior else 'MaxEntropy-Init',**r)
if __name__=='__main__':
    out.mkdir(exist_ok=True,parents=True)
    tasks=[(k,i,m) for i in range(10,30) for k in range(7) for m in np.roll(list(names),i+k).tolist()]
    with ProcessPoolExecutor(6) as pool:
        rows=[]
        for r in pool.map(run,tasks):
            rows.append(r)
            if len(rows)%84==0:
                write_csv(out/'missions.csv',rows)
                print(len(rows),flush=True)
