"""Create figures and a results report from the saved, unmodified raw outputs."""
import csv
import json
from pathlib import Path
import math
import statistics
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from run_experiments import interval

ROOT=Path(__file__).resolve().parent
LABELS={'always':'Always communicate','never':'Never communicate','exact_selective':'Exact selective',
        'exact_sync':'Exact + sync','relaxed_sync':'Relaxed + sync','simp_sync':'SIMP + sync',
        'pac_sync':'Candidate 1 + sync','sprt_sync':'Candidate 2 + sync',
        'exact':'Exact exhaustive','exact_early':'Exact early reject','relaxed':'R-VERIFYAC',
        'simp':'R-VERIFYAC-SIMP','pac':'Candidate 1','sprt':'Candidate 2','hoeffding':'Hoeffding comparator'}
COLORS={'exact':'#17324D','exact_early':'#738494','relaxed':'#789846','simp':'#9365A0',
        'pac':'#008A87','sprt':'#C06B2A','hoeffding':'#B64F66'}


def rows(name):
    with open(ROOT/name,newline='',encoding='utf-8') as f:return list(csv.DictReader(f))


def save(fig,name):
    fig.tight_layout()
    fig.savefig(ROOT/'figures'/f'{name}.png',dpi=180,bbox_inches='tight')
    fig.savefig(ROOT/'figures'/f'{name}.pdf',bbox_inches='tight')
    plt.close(fig)


def aggregate_frozen(data):
    result=[]
    for gap in sorted({int(r['gap']) for r in data}):
        for method in dict.fromkeys(r['method'] for r in data):
            group=[r for r in data if int(r['gap'])==gap and r['method']==method and r['status']!='resource_limit']
            result.append(dict(gap=gap,method=method,n=len(group),
                               median_ms=statistics.median(float(r['elapsed_ms']) for r in group),
                               mean_ms=statistics.mean(float(r['elapsed_ms']) for r in group),
                               mean_evaluations=statistics.mean(float(r['evaluations']) for r in group),
                               accepted=sum(r['status']=='accept' for r in group)))
    return result


def main():
    (ROOT/'figures').mkdir(exist_ok=True)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,
                         'axes.spines.right':False,'axes.titleweight':'bold'})
    main=json.loads((ROOT/'results/main/mission_summary.json').read_text())
    blackout=json.loads((ROOT/'results/blackouts/mission_summary.json').read_text())
    frozen=aggregate_frozen(rows('results/main/frozen.csv'))
    stable=aggregate_frozen(rows('results/extra/stable.csv'))
    cal=rows('results/main/calibration.csv')
    audit=rows('results/extra/grid_certificate_audit.csv')
    missionrows=rows('results/main/missions.csv')
    # Report paired differences rather than inferring comparisons from separate CIs.
    paired={}
    for policy in ['pac_sync','sprt_sync','simp_sync','relaxed_sync']:
        paired[policy]={}
        for metric in ['delivered_messages','planning_seconds','average_entropy']:
            a={int(r['seed']):float(r[metric]) for r in missionrows if r['policy']==policy and r['status']=='complete'}
            b={int(r['seed']):float(r[metric]) for r in missionrows if r['policy']=='exact_sync' and r['status']=='complete'}
            paired[policy][metric]=interval([a[s]-b[s] for s in sorted(a.keys()&b.keys())])
    data=dict(missions=main,blackouts=blackout,frozen=frozen,stable=stable,
              calibration=cal,grid_audit=audit,paired_vs_exact_sync=paired)
    (ROOT/'results/presentation_data.json').write_text(json.dumps(data,indent=2),encoding='utf-8')

    policies=list(main)
    fig,axes=plt.subplots(1,2,figsize=(13,5))
    for ax,metric,title in [(axes[0],'delivered_messages','Delivered messages per 200-step mission'),
                             (axes[1],'planning_seconds','Planning time per mission (seconds)')]:
        means=[main[p]['metrics'][metric]['mean'] for p in policies]
        errors=[main[p]['metrics'][metric]['ci95_high']-main[p]['metrics'][metric]['mean'] for p in policies]
        ax.barh(range(len(policies)),means,xerr=errors,color=['#008A87' if p=='pac_sync' else '#C06B2A' if p=='sprt_sync' else '#738494' for p in policies],capsize=3)
        ax.set_yticks(range(len(policies)),[LABELS[p] for p in policies]);ax.invert_yaxis();ax.set_title(title)
        ax.grid(axis='x',alpha=.15);ax.set_axisbelow(True)
    fig.suptitle('30 paired seeds, 5 × 5 map, 85% sensor accuracy\nError bars: seed-level 95% confidence intervals',fontsize=12)
    save(fig,'mission_comparison')

    for source,name,title in [(frozen,'frozen_runtime','Fixed random-walk histories (10 cases per gap)'),
                              (stable,'stable_runtime','Constructed all-pass histories (5 cases per gap)')]:
        fig,ax=plt.subplots(figsize=(9,5))
        for method in ['exact','exact_early','simp','pac','sprt','hoeffding']:
            a=[r for r in source if r['method']==method]
            ax.plot([r['gap'] for r in a],[r['median_ms'] for r in a],marker='o',label=LABELS[method],color=COLORS[method])
        ax.set_yscale('log');ax.set_xlabel('Missing observations per robot');ax.set_ylabel('Median local verification time (ms, log scale)')
        ax.set_title(title);ax.grid(alpha=.2);ax.legend(fontsize=9,ncol=2)
        save(fig,name)

    fig,axes=plt.subplots(1,2,figsize=(12,4.7))
    for method in ['pac','sprt']:
        a=[r for r in cal if r['method']==method]
        xx=np.array([float(r['true_violation_rate'])*100 for r in a])
        yy=np.array([float(r['acceptance_rate'])*100 for r in a])
        lo=np.array([float(r['accept_ci95_low'])*100 for r in a]);hi=np.array([float(r['accept_ci95_high'])*100 for r in a])
        axes[0].errorbar(xx,yy,yerr=[yy-lo,hi-yy],marker='o',capsize=2,label=LABELS[method],color=COLORS[method])
        axes[1].plot(xx,[float(r['mean_samples_used']) for r in a],marker='o',label=LABELS[method],color=COLORS[method])
    for ax in axes:ax.set_xlabel('True violation rate (%)');ax.grid(alpha=.2);ax.legend()
    axes[0].set_ylabel('Acceptance probability (%)');axes[0].set_title('20,000 trials per rate and method')
    axes[1].set_ylabel('Mean samples consumed');axes[1].set_title('More acceptance can require more samples')
    save(fig,'calibration')

    fig,axes=plt.subplots(1,2,figsize=(12,4.7))
    for p in ['always','never','exact_selective','simp_sync','pac_sync','sprt_sync']:
        trace=rows(f'results/main/trace_{p}_seed0.csv')
        axes[0].plot([int(r['time']) for r in trace],[float(r['entropy']) for r in trace],label=LABELS[p])
    axes[0].set_title('Map uncertainty, seed 0 only');axes[0].set_xlabel('Planning step');axes[0].set_ylabel('Evaluation-only entropy (nats)');axes[0].legend(fontsize=8)
    p='pac_sync';trace=rows(f'results/main/trace_{p}_seed0.csv')
    rng=np.random.default_rng(np.random.SeedSequence([0,701]));world=rng.random(25)<.30
    axes[1].imshow(world.reshape(5,5),cmap='Greys',vmin=0,vmax=1,alpha=.45)
    for robot,color in [(0,'#008A87'),(1,'#C06B2A')]:
        positions=[int(r[f'robot{robot}']) for r in trace[:30]]
        axes[1].plot([c%5 for c in positions],[c//5 for c in positions],'-o',color=color,label=f'Robot {robot}',alpha=.7,markersize=3)
    axes[1].set_title('Candidate 1 paths, first 30 steps\nDark cells contain targets, seed 0');axes[1].set_xticks(range(5));axes[1].set_yticks(range(5));axes[1].legend(fontsize=9)
    save(fig,'environment_and_trace')

    lines=['# Implementation and measured results','',
           'Independent Python reconstruction of the supplied algorithms. These are new simulation results, not a reproduction of the paper’s Table I.','',
           '## Main experiment','',
           '30 paired seeds × 200 steps × 8 policies = 48,000 robot-team planning steps. All 240 episodes completed. The model uses a 5 × 5 grid, four moves, maximum-entropy priors and sensor accuracy 0.85.','',
           '| Policy | Messages (mean ± 95% CI half-width) | Disagreements / 200 | Planning seconds | Mean map entropy (nats) |',
           '|---|---:|---:|---:|---:|']
    for p,r in main.items():
        q=r['metrics'];msg=q['delivered_messages'];lines.append(f"| {LABELS[p]} | {msg['mean']:.2f} ± {msg['ci95_high']-msg['mean']:.2f} | {q['disagreements']['mean']:.2f} | {q['planning_seconds']['mean']:.3f} | {q['average_entropy']['mean']:.3f} |")
    lines += ['', 'Messages include control requests and data packets. Exact selective sends one oldest observation per triggered packet. The other verifier policies use the same full-sync fallback. These protocol differences matter when comparing message totals.', '',
              'Candidate 1 and Candidate 2 had the same communication and entropy outcomes as exact + sync on this suite, but higher runtime. R-VERIFYAC-SIMP matched the relaxed predicate and used fewer messages than the sampled candidates. Zero observed disagreements is an empirical outcome, not a proof of zero mission risk.', '',
              '## Fixed histories','',
              'One local verifier, 10 cases per gap. The early-reject exact comparator is included so sampling is not compared only with exhaustive rejection. Timings are medians and may hide difficult-case tails; raw CSVs also support mean and tail analysis.','',
              '| Method | Gap 1 (ms) | Gap 4 (ms) | Gap 16 (ms) |', '|---|---:|---:|---:|']
    for method in ['exact','exact_early','relaxed','simp','pac','sprt','hoeffding']:
        vals=[next(r['median_ms'] for r in frozen if r['gap']==g and r['method']==method) for g in [1,4,16]]
        lines.append('| '+LABELS[method]+' | '+' | '.join(f'{v:.3f}' for v in vals)+' |')
    lines+=['','The constructed stable-history suite isolates all-pass enumeration. Its missing observations concern a cell outside the next-step action destinations. Sampling has a fixed/statistical cost there, but a relevance-pruning exact method could avoid enumeration altogether. Do not generalize this stress-test speedup to all robot missions.','',
             '## Candidate 2 changes acceptance, not just stopping time','',
             '| True violation rate | Candidate | Acceptance (%) | Mean samples used | Inconclusive (%) |',
             '|---|---|---:|---:|---:|']
    for r in cal:
        if float(r['true_violation_rate']) in [0.,.01,.05]:
            lines.append(f"| {float(r['true_violation_rate']):.0%} | {LABELS[r['method']]} | {100*float(r['acceptance_rate']):.3f} | {float(r['mean_samples_used']):.2f} | {100*int(r['inconclusive'])/int(r['trials']):.3f} |")
    lines+=['','At a 1% true violation rate, Candidate 2 accepts much more often but consumes more samples. At a 5% rate, the observed sequential acceptance fraction is 2.635%, with a 95% binomial interval of 2.417%–2.866%. That interval includes the 2.5% theoretical upper bound. Exact dynamic programming gives 2.4047% acceptance for this capped rule, below 2.5%. A finite Monte Carlo estimate can exceed the bound because of sampling variability.','',
            'The statistical tests concern one observation space. The two-space verifier uses a union bound. Repeated mission decisions require a separate total error budget.','',
            f"The actual-grid audit ran {sum(int(r['repeats']) for r in audit):,} local verifications on 15 fixed cases and recorded {sum(int(r['bad_accepts']) for r in audit)} bad certificates. This finite audit does not establish a universal risk guarantee.",'',
            '## Communication blackout sensitivity','',
            '10 paired seeds, 200 steps, 20 blocked planning instants per episode. During a blackout robots execute their local choices.','',
            '| Policy | Delivered messages | Disagreements / 200 |','|---|---:|---:|']
    for p,r in blackout.items():
        lines.append(f"| {LABELS[p]} | {r['metrics']['delivered_messages']['mean']:.2f} | {r['metrics']['disagreements']['mean']:.2f} |")
    lines+=['','## What this establishes','',
            '- Working original and extended local verifiers, the original selective communication rules, two sampled candidates, and explicit comparison protocols.',
            '- Exact small-case tests check inference, sampled-sequence distributions, deterministic bounds and communication progress.',
            '- Candidate 2 trades additional sampling for fewer statistical rejections in low-but-nonzero violation cases.',
            '- These small missions do not show an end-to-end benefit for the sampled candidates. Larger gaps and realistic communication costs are appropriate next experiments.',
            '- Complete-paper Section 6.2 already uses sampling and Hoeffding bounds. Novelty and full decentralized guarantees are not established here.','',
            '## Reproduce and inspect','',
            'See [README.md](README.md) for commands, source mapping and assumptions. Raw outputs are in `results/main`, `results/extra` and `results/blackouts`. Figures are in `figures` as PNG and PDF. `results/presentation_data.json` supplies every measured value used in the presentation.']
    (ROOT/'RESULTS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('Created RESULTS.md, presentation_data.json and five PNG/PDF figure pairs.')


if __name__=='__main__':main()
