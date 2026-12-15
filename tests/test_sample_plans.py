import numpy as np
import pytest
import sample_plans as sp
from mrac.model import HistoryLedger,GridModel,Observation
from mrac.algorithms import Settings
from mrac.spaces import shared_rng

@pytest.mark.parametrize("moves",[4,8])
def test_packet_predictions_match_replay(moves):
    model=GridModel(moves=moves)
    common=np.linspace(.1,.9,25)
    positions=(6,8)
    actions=model.actions(positions)
    led=HistoryLedger(common,positions)
    for i,cell in enumerate([7,11,7,9]):
        led.add(Observation(i,i//2,cell,0))
    v=led.view(0)
    z=sp.sample_sequences(common,sum(v.missing,()),model.accuracy,20,shared_rng(1,2,3,4))
    scores=sp.scores(model,v,actions,v.missing,shared_rng(1,2,3,4),20,True,True)
    for row,obs in zip(scores,z):
        hist=HistoryLedger(common,positions)
        for i,cell in enumerate([7,11,7,9]):
            hist.add(Observation(i,i//2,cell,obs[i]))
        def optimal(p):
            g=model.information_gain(p,actions)[0]
            return g>=g.max()-model.tie_tolerance
        accept=[optimal(hist.view(r).belief(model)) for r in range(2)]
        for j in range(len(actions)):
            send=[r for r in range(2) if not accept[r][j]]
            packets=len(send)
            if packets==1:
                h=HistoryLedger(common,positions)
                h.private=[list(x) for x in hist.private]
                h.share(send[0],model)
                second=int(model.winners(h.common,actions)[0])
                packets+=int(not optimal(h.view(1-send[0]).belief(model))[second])
            assert row[j]==2-packets

@pytest.mark.parametrize("method",['vote','cost'])
def test_private_values_do_not_change_public_proposal(method):
    model=GridModel(moves=8)
    h=HistoryLedger(np.full(25,.5),(6,8))
    h.add(Observation(0,0,7,1))
    h.add(Observation(0,1,9,0))
    st=dict(sample_draws=0,sampled_spaces=0,used_samples=0,verifier_evaluations=0)
    refs=[sp.propose(model,h.view(r),model.actions(h.positions),42,0,method,st,True) for r in (0,1)]
    assert refs[0]==refs[1] and st['sample_draws']>0
