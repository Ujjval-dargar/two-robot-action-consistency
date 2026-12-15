"""A shared reference plan and conditional sending, for synchronous links only."""
import numpy as np
from mrac.algorithms import sampled_space
from mrac.spaces import shared_rng,sample_sequences,reconstruct

def predict(model, view, actions, settings, seed, time, rnd, sequential, stats, mode):
    # Both robots independently use only common data and aligned random streams.
    # An owner without pending readings has a known plan. Prefer that plan.
    base=int(model.winners(view.common,actions)[0])
    if any(not h for h in view.missing): return base
    # No relevant slots for either owner means any different proposal must fail
    # confirmation on that owner, because its winner is always the common plan.
    if 'fast' in mode:
        relevant=set(actions.ravel())
        if any(not any(slot.cell in relevant for slot in h) for h in view.missing): return base
    # Pilot proposes an alternative without reusing the confirmation draws.
    votes=np.zeros(len(actions),int)
    for o,slots in enumerate(view.missing):
        rng=shared_rng(seed,time,rnd,o+2)
        seq=sample_sequences(view.common,slots,model.accuracy,8,rng)
        b,_=reconstruct(view.common,slots,seq,model.accuracy)
        votes+=np.bincount(model.winners(b,actions),minlength=len(actions))
        stats['sample_draws']+=8
        stats['verifier_evaluations']+=8
    alt=int(votes.argmax())
    if alt==base: return base
    for o in (0,1):
        res=sampled_space(model,view,o,actions,alt,settings,shared_rng(seed,time,rnd,o),sequential)
        stats['sampled_spaces']+=1
        stats['sample_draws']+=res.evaluated
        stats['used_samples']+=res.used
        stats['verifier_evaluations']+=res.evaluated
        stats['inconclusive']+=int(res.status=='inconclusive')
        if res.status!='accept': return base
    return alt

def reference_plan(model,ledger,policy,settings,seed,time,blocked=False):
    stats=dict(data_messages=0,control_messages=0,attempted_messages=0,records=0,
          verifier_evaluations=0,j_evaluations=0,used_samples=0,rounds=0,
          inconclusive=0,conflicting_accepts=0,rejection_events=0,exact_risk_spaces=0,
          sampled_spaces=0,pruned_readings=0,sample_draws=0)
    actions=model.actions(ledger.positions)
    for rnd in range(3):
        stats['rounds']+=1
        choices=[]; senders=[]; refs=[]
        for r in range(2):
            v=ledger.view(r)
            local=int(model.winners(v.belief(model),actions)[0])
            choices.append(local)
            ref=(int(model.winners(v.common,actions)[0]) if policy=='refbase' else
                 predict(model,v,actions,settings,seed,time,rnd,policy.endswith('sprt'),stats,policy))
            refs.append(ref)
            if local!=ref:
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
