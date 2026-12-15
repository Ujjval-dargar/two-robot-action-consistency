"""Shared predictive simulation. No observed private value enters the prediction."""
from sampling_trial import sim,GridModel,np,ProcessPoolExecutor,write_csv,Path,original
from mrac.spaces import shared_rng,sample_sequences,reconstruct
from reference_trial import reference_plan,predict
from table_i import cases
import sys
out=Path('results/sample_plans')
def best(g,tol):
    return g>=g.max(axis=1,keepdims=True)-tol

def scores(model,v,actions,slots,rng,n,cost,ties):
    # One latent map per pair, including when both histories visit the same cell.
    z=sample_sequences(v.common,slots[0]+slots[1],model.accuracy,n,rng)
    h=len(slots[0])
    def mask(sl,seq):
        beliefs,_=reconstruct(v.common,sl,seq,model.accuracy)
        g=model.information_gain(beliefs,actions)
        ok=best(g,model.tie_tolerance)
        if not ties:
            ok=np.arange(len(actions))[None,:]==ok.argmax(axis=1)[:,None]
        return ok
    a,b=mask(slots[0],z[:,:h]),mask(slots[1],z[:,h:])
    if not cost:return a.astype(int)+b
    # If B alone sends, the new shared plan is B's first maximizer.
    # A accepts that plan iff it is optimal with all readings.
    both=mask(slots[0]+slots[1],z)
    j=np.arange(n)
    return 2*(a&b)+(a&~b&both[j,b.argmax(1),None])+(b&~a&both[j,a.argmax(1),None])

def propose(model,v,actions,seed,time,mode,stats,ties):
    base=int(model.winners(v.common,actions)[0])
    relevant=set(actions.ravel())
    slots=[tuple(s for s in hist if s.cell in relevant) for hist in v.missing]
    if not any(slots):return base
    rng=shared_rng(seed,time,0,7)
    cost=mode.startswith('cost')
    total=np.zeros(len(actions),int)
    draws=0
    for n in ([8,24,32] if cost else ([1] if mode=='vote1' else [32])):
        total+=scores(model,v,actions,slots,rng,n,cost,ties).sum(0)
        draws+=n
        # Heuristic stopping, no statistical certificate.
        if cost and (total.max()==2*draws or np.sort(total)[-1]-np.sort(total)[-2]>=draws):break
    stats['sample_draws']+=draws
    stats['sampled_spaces']+=1
    stats['used_samples']+=draws
    stats['verifier_evaluations']+=draws*(3 if cost else 2)
    return base if total[base]==total.max() else int(total.argmax())

def plan(model,ledger,policy,settings,seed,time,blocked=False):
    stats=dict(data_messages=0,control_messages=0,attempted_messages=0,records=0,
          verifier_evaluations=0,j_evaluations=0,used_samples=0,rounds=0,
          inconclusive=0,conflicting_accepts=0,rejection_events=0,exact_risk_spaces=0,
          sampled_spaces=0,pruned_readings=0,sample_draws=0)
    actions=model.actions(ledger.positions)
    ties=not policy.endswith('strict')
    for rnd in range(3):
        stats['rounds']+=1
        choices=[];senders=[];refs=[]
        for r in range(2):
            v=ledger.view(r)
            if rnd:ref=int(model.winners(v.common,actions)[0])
            elif policy=='pactie':ref=predict(model,v,actions,settings,seed,time,0,False,stats,'reffastpac')
            else:ref=propose(model,v,actions,seed,time,policy,stats,ties)
            refs.append(ref)
            ok=best(model.information_gain(v.belief(model),actions),model.tie_tolerance)[0]
            choice=ref if ties and ok[ref] else int(ok.argmax())
            choices.append(choice)
            if choice!=ref:
                assert v.private
                senders.append(r)
        assert refs[0]==refs[1]
        stats['j_evaluations']=(4*stats['rounds']+stats['verifier_evaluations'])*len(actions)
        stats['attempted_messages']+=len(senders)
        stats['rejection_events']+=int(bool(senders))
        if not senders or blocked:
            assert blocked or choices[0]==choices[1]
            return choices,stats
        for r in senders:
            stats['records']+=ledger.share(r,model)
            stats['data_messages']+=1
    raise AssertionError('exchange did not terminate')

def run(task):
    k,i,m=task
    n,moves,p=cases[k]
    b=sorted(np.random.default_rng(i+404).choice(200,n,replace=False).tolist())
    sim.plan=reference_plan if m.startswith('ref') else original if m in ('exact_all','always','never') else plan
    try:
        r,t=sim.run_episode(m,i,200,GridModel(moves=moves),blocked_steps=b,trace=True,prior_mode='informative_synthetic' if p else 'maximum_entropy')
    finally:sim.plan=original
    assert r['status']=='complete' and len(t)==200
    assert all(t[j]['data_messages']+t[j]['control_messages']==0 for j in b)
    assert sum(x['action0']!=x['action1'] for x in t)==r['disagreements']
    assert sum(x['data_messages']+x['control_messages'] for x in t)==r['delivered_messages']
    if m!='never':assert not any(x['disagreement'] for x in t if x['time'] not in b)
    if m in ('cost','vote','vote1','pactie'):
        write_csv(out/f'{k}_{i}_{m}.csv',t)
    return dict(case=k,**r)
if __name__=='__main__':
    out.mkdir(parents=True,exist_ok=True)
    batch=sys.argv[1]
    methods=sys.argv[2:]
    tasks=[(k,i,m) for i in (range(4) if batch=='pilot' else range(30,50)) for k in ([0,4] if batch=='pilot' else range(7)) for m in np.roll(methods,i+k).tolist()]
    with ProcessPoolExecutor(6) as pool:
        rows=[]
        for r in pool.map(run,tasks):
            rows.append(r)
            if len(rows)%28==0 or len(rows)==len(tasks):
                write_csv(out/(batch+'.csv'),rows)
                print(len(rows),flush=True)
