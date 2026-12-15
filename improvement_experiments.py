"""Version-2 comparison. Preserves v1 results; reruns references on the same machine.

python improvement_experiments.py --output results/improved --seeds 30
"""
import argparse
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import platform
from time import perf_counter
import numpy as np

from mrac.model import GridModel, HistoryLedger, Observation
from mrac.algorithms import Settings, verify, exhaustive_space
from mrac.improved import make_count_space, count_batches
from mrac.simulation import POLICIES, IMPROVED_POLICIES, run_episode
from mrac.spaces import EnumerationLimit
from run_experiments import write_csv, interval, make_frozen


def support_mass(model, view, owner, candidate, settings):
    actions = model.actions(view.positions)
    space = make_count_space(model, view.common, view.missing[owner], actions)
    bad = 0.
    for _, beliefs, mass in count_batches(view.common, space, 512, 2_000_000):
        bad += float(mass[model.winners(beliefs, actions) != candidate].sum())
    return bad


def relevant_case(seed, gap, model):
    """Hard controlled history: every reading concerns a next-step destination."""
    rng = np.random.default_rng(seed+912)
    positions = (6, 18)
    ledger = HistoryLedger(rng.uniform(.15, .85, model.cells), positions)
    cells = np.unique(model.actions(positions))
    world = rng.random(model.cells) < ledger.common
    for time in range(gap):
        for robot in (0, 1):
            cell = int(cells[(time + robot*3) % len(cells)])
            value = int(world[cell] if rng.random() < model.accuracy else not world[cell])
            ledger.add(Observation(time, robot, cell, value))
    return ledger


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output', default='results/improved')
    ap.add_argument('--seeds', type=int, default=30)
    ap.add_argument('--steps', type=int, default=200)
    ap.add_argument('--frozen-seeds', type=int, default=8)
    ap.add_argument('--mission-only', action='store_true')
    args = ap.parse_args()
    out = Path(args.output); out.mkdir(parents=True, exist_ok=True)
    model, settings = GridModel(), Settings(hybrid_exact_states=64)
    (out/'config.json').write_text(json.dumps(dict(arguments=vars(args), settings=asdict(settings),
        model=asdict(model), python=platform.python_version(), numpy=np.__version__,
        source_sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in Path('mrac').glob('*.py')},
        exact_branch='v <= delta; behavioral change from v1 zero-observed-violation test',
        reduction_scope='independent binary cells, homogeneous sensor, horizon one',
        cutoff='64 count states per space, specified before held-out evaluation',
        time_scope='local computation; network cost only post-hoc sensitivity'), indent=2))
    policies = POLICIES + IMPROVED_POLICIES
    mission, traces = [], []
    for seed in range(args.seeds):
        order = policies[seed % len(policies):] + policies[:seed % len(policies)]
        for policy in order:
            result, trace = run_episode(policy, seed, args.steps, model, settings, trace=True)
            mission.append(result)
            traces.extend(dict(policy=policy,seed=seed,**r) for r in trace)
        write_csv(out/'missions.csv', mission)
        print('missions',seed+1,'/',args.seeds,flush=True)
    write_csv(out/'traces.csv', traces)
    metrics = ['delivered_messages','data_messages','control_messages','records','disagreements',
               'planning_seconds','average_entropy','final_entropy','verifier_evaluations',
               'exact_risk_spaces','sampled_spaces','pruned_readings','sample_draws','inconclusive',
               'conflicting_accepts']
    summary = {p:dict(completed=sum(r['status']=='complete' for r in mission if r['policy']==p),
        metrics={k:interval([r[k] for r in mission if r['policy']==p and r['status']=='complete']) for k in metrics}) for p in policies}
    (out/'mission_summary.json').write_text(json.dumps(summary,indent=2))
    if args.mission_only: return
    # Exact audits sampled from the actual mission traces, outside mission timing.
    # Fixed histories also test fallback branches that short missions rarely enter.
    frozen=[]
    methods=['exact_early','simp','riskcount','pac','sprt','hybridpac','hybridsprt']
    for scenario, gaps in [('walk',[4,8,16,32]),('relevant',[8,16,24])]:
        for gap in gaps:
            for seed in range(args.frozen_seeds):
                ledger = (make_frozen(seed+3100,gap,model) if scenario=='walk'
                          else relevant_case(seed+4100,gap,model))
                view=ledger.view(0); actions=model.actions(view.positions)
                candidate=int(model.winners(view.belief(model),actions)[0])
                masses=[support_mass(model,view,o,candidate,settings) for o in (0,1)]
                spaces=[make_count_space(model,view.common,view.missing[o],actions) for o in (0,1)]
                for method in methods:
                    # Raw-history SIMP at gaps >16 cannot finish and is too expensive
                    # for this comparison. Record it explicitly rather than omit it.
                    if method=='simp' and gap>16:
                        frozen.append(dict(scenario=scenario,gap=gap,seed=seed,method=method,status='not_run_raw_space_limit',
                            elapsed_ms=None,evaluations=None,used=None,draws=None,exact_spaces=None,sample_spaces=None,
                            relevant0=len(spaces[0].slots),states0=spaces[0].size,violation0=masses[0],violation1=masses[1],bad_accept=None))
                        continue
                    before=perf_counter()
                    try:
                        d=verify(model,view,method,settings,seed=seed+5200,time=gap)
                        status=d.status; evaluations=d.evaluations; used=d.used_samples
                        draws=sum(r.draws for r in d.spaces.values())
                        ex=sum(r.engine=='exact-risk' for r in d.spaces.values())
                        sa=sum(r.engine.startswith('sample-') for r in d.spaces.values())
                        bad=int(status=='accept' and max(masses)>.05+1e-12)
                    except EnumerationLimit:
                        status='resource_limit'; evaluations=used=draws=ex=sa=bad=None
                    frozen.append(dict(scenario=scenario,gap=gap,seed=seed,method=method,status=status,
                        elapsed_ms=(perf_counter()-before)*1000,evaluations=evaluations,used=used,draws=draws,
                        exact_spaces=ex,sample_spaces=sa,relevant0=len(spaces[0].slots),states0=spaces[0].size,
                        violation0=masses[0],violation1=masses[1],bad_accept=bad))
            write_csv(out/'frozen.csv',frozen)
            print('frozen',scenario,gap,flush=True)
    # Finite repeated certification audit: deliberately force the sampling path
    # for relevant spaces, plus normal cutoff64, on the SAME held-out views.
    audit=[]
    for case in range(12):
        gap=[4,8,16][case%3]
        ledger=make_frozen(case+6100,gap,model); view=ledger.view(0)
        candidate=int(model.winners(view.belief(model),model.actions(view.positions))[0])
        mass=[support_mass(model,view,o,candidate,settings) for o in (0,1)]
        for cutoff in [0,64]:
            for method in ['hybridpac','hybridsprt']:
                accepted=bad=unclear=sampled=0
                for rep in range(100):
                    d=verify(model,view,method,replace(settings,hybrid_exact_states=cutoff),seed=case*1000+rep+72000)
                    accepted+=d.status=='accept'; bad+=d.status=='accept' and max(mass)>.05+1e-12
                    unclear+=d.status=='inconclusive';sampled+=any(r.draws for r in d.spaces.values())
                audit.append(dict(case=case,gap=gap,method=method,cutoff=cutoff,repeats=100,
                    violation0=mass[0],violation1=mass[1],accepts=accepted,bad_accepts=bad,
                    inconclusive=unclear,sampled_invocations=sampled))
        print('audit',case+1,'/12',flush=True)
    write_csv(out/'audit.csv',audit)
    print('Improvement experiment complete',flush=True)


if __name__=='__main__':main()
