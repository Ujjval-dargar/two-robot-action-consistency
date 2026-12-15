"""Stable-history scaling and repeated certificates on exact small grid cases."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
from time import perf_counter
import numpy as np

from mrac.algorithms import Settings, verify, exact_violation_masses
from mrac.model import GridModel, HistoryLedger, Observation
from run_experiments import make_frozen, write_csv


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',default='results/extra')
    parser.add_argument('--audit-repeats',type=int,default=200)
    args=parser.parse_args()
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    m=GridModel();settings=Settings()
    stable=[]
    for gap in [1,2,4,8,12,16]:
        for seed in range(5):
            rng=np.random.default_rng(seed+710)
            ledger=HistoryLedger(rng.uniform(.15,.85,m.cells),(0,m.cells-1))
            # Cell 12 cannot be observed by any one-step move from the corners.
            # This deliberately constructed stress case isolates an all-pass path.
            for t in range(gap):
                for r in range(2):
                    ledger.add(Observation(t,r,12,int(rng.integers(2))))
            view=ledger.view(0)
            for method in ['exact','exact_early','relaxed','simp','pac','sprt','hoeffding']:
                before=perf_counter();d=verify(m,view,method,settings,seed=seed+999,time=gap)
                stable.append(dict(method=method,seed=seed,gap=gap,status=d.status,
                                   elapsed_ms=(perf_counter()-before)*1000,
                                   evaluations=d.evaluations,used_samples=d.used_samples,
                                   scenario='irrelevant_to_one_step_action'))
        write_csv(out/'stable.csv',stable)
        print('stable gap',gap,flush=True)
    audit=[]
    for seed in range(15):
        gap=[2,4,6][seed%3]
        ledger=make_frozen(seed+1900,gap,m)
        view=ledger.view(0)
        a=int(m.winners(view.belief(m),m.actions(view.positions))[0])
        masses=exact_violation_masses(m,view,a,settings)
        for method in ['pac','sprt']:
            accepted=bad=unclear=0
            for rep in range(args.audit_repeats):
                d=verify(m,view,method,settings,seed=100000+seed*args.audit_repeats+rep)
                accepted+=d.status=='accept'
                bad+=d.status=='accept' and max(masses)>settings.delta
                unclear+=d.status=='inconclusive'
            audit.append(dict(case=seed,gap=gap,method=method,repeats=args.audit_repeats,
                              violation0=masses[0],violation1=masses[1],accepts=accepted,
                              bad_accepts=bad,inconclusive=unclear))
    write_csv(out/'grid_certificate_audit.csv',audit)
    (out/'config.json').write_text(json.dumps(dict(audit_repeats=args.audit_repeats,
        stable_seeds=list(range(5)),gaps=[1,2,4,8,12,16],
        stable_caveat='Constructed irrelevant-history case. A future relevance-aware exact method could prune this history without enumeration.'),indent=2))
    print('grid certificate audit complete',flush=True)


if __name__=='__main__':main()
