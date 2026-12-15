from sampling_trial import out,write_csv,np
from run_experiments import interval
import csv,statistics as st
from pathlib import Path
def read(name):
    with (out/(name+'.csv')).open() as f:return list(csv.DictReader(f))
rows=read('main')+read('reference')+read('holdout')
assert len(rows)==690
traces={}
for r in rows:
    s,i,m=r['scenario'],int(r['seed']),r['method']
    b={'clear':[], 'random':np.random.default_rng(i+404).choice(200,20,replace=False).tolist(),
       'bursts':list(range(40,50))+list(range(120,130))}[s]
    a=read(f'{s}_{i}_{m}')
    assert len(a)==200 and all(int(x['time'])==j for j,x in enumerate(a))
    assert all(int(a[j]['data_messages'])+int(a[j]['control_messages'])==0 for j in b)
    assert sum(int(x['action0']!=x['action1']) for x in a)==int(r['disagreements'])
    assert sum(int(x['action0']!=x['action1']) for j,x in enumerate(a) if j not in b)==int(r['open_errors'])==0
    for k in 'records data_messages control_messages sample_draws sampled_spaces'.split():
        assert sum(int(x[k]) for x in a)==int(r[k])
    if m in ('pac','sprt'):assert int(r['sample_draws'])>0
    assert int(r['delivered_messages'])==int(r['data_messages'])+int(r['control_messages'])
    traces[s,i,m]=[(x['action0'],x['action1'],x['data_messages'],x['records']) for x in a]
assert len(traces)==690
lines=['# Can sampling reduce communication?','',
'With reliable links, the revised candidates averaged 142.6 packets, down from 184.2 for the previous hybrids and 172.4 for bundled ENFORCEAC. All three approaches had zero disagreements. Scattered outages increased disagreements for the revised candidates. The unsampled version was close in packet count and faster.','','## How the new rule works','',
'Both robots independently predict the same reference plan from shared information. Each robot sends all pending readings only if its own preferred plan differs from that reference. They repeat after delivery. When nobody sends on a working link, both local plans match the reference. During an outage, each robot uses its own plan. This assumes synchronous rounds, shared random seeds, known positions and reliable detection of silence when communication works. It checks agreement on the actual step. It does not certify every possible missing history as VERIFYAC does.','',
'The unsampled control uses the plan based on shared readings. The sampled versions draw eight hypothetical histories per robot and propose the most frequent plan. If that differs from the shared plan, they test it on fresh draws from both histories. PAC requires 74 passes per history. SPRT tests 1% against 5% violation probability with a 500-draw cap. If either check fails or is inconclusive they use the shared plan. The optimized versions skip sampling if either history cannot affect any destination.','',
'Each run has 200 steps on a 5 × 5 grid. Reliable links use four moves. Both outage conditions use eight moves. Scattered outages block 20 random steps. Two bursts block steps 40–49 and 120–129, counting from zero. Comparisons use matched maps, sensor noise and outages within each setting. ENFORCEAC is our independent implementation using all pending readings per selected sender.','']
names={'exact_all':'Bundled ENFORCEAC','exact_bundle':'VERIFYAC + full exchange','hybridpac_bundle':'Previous hybrid PAC','hybridsprt_bundle':'Previous hybrid SPRT','refbase':'Reference without sampling','reffastpac':'Revised PAC','reffastsprt':'Revised SPRT','refpac':'Pilot reference PAC','refsprt':'Pilot reference SPRT','pac':'Pure PAC','sprt':'Pure SPRT','pac4':'PAC cutoff 4','sprt4':'SPRT cutoff 4'}
summary=[]; diffs=[]
for hold in (True,False):
    lines+=['## '+('Additional maps, seeds 10–29' if hold else 'Initial experiments, seeds 0–9'),'']
    for s,label in [('clear','Reliable link'),('random','Scattered outages'),('bursts','Two long outages')]:
        lines+=['### '+label,'','| Method | Packets | Disagreements | Readings | Draws | Planning seconds | Mean entropy |','|---|---:|---:|---:|---:|---:|---:|']
        group={}
        for m,name in names.items():
            a=sorted([r for r in rows if r['method']==m and r['scenario']==s and (int(r['seed'])>=10)==hold],key=lambda x:int(x['seed']))
            if not a:continue
            assert [int(x['seed']) for x in a]==list(range(10,30) if hold else range(10))
            group[m]=a
            means={k:st.mean(float(x[k]) for x in a) for k in 'delivered_messages disagreements records sample_draws planning_seconds average_entropy'.split()}
            summary.append(dict(phase='additional' if hold else 'initial',scenario=s,method=name,**means))
            lines.append('| '+name+' | '+' | '.join(f'{x:.3f}' for x in means.values())+' |')
        lines+=['']
        if hold:
            n=sum(x!=y for i in range(10,30) for x,y in zip(traces[s,i,'reffastpac'],traces[s,i,'reffastsprt']))
            lines+=[f'PAC and SPRT differed on {n} of 4,000 steps in their joint choices, packet counts or reading counts.','']
            for m in ['hybridpac_bundle','exact_all','refbase']:
                for k in ['delivered_messages','disagreements']:
                    d=interval([float(x[k])-float(y[k]) for x,y in zip(group[m],group['reffastpac'])])
                    diffs.append(dict(scenario=s,baseline=m,metric=k,**d))
                    if k=='delivered_messages':
                        lines.append(f"- {names[m]} minus revised PAC averaged {d['mean']:.2f} packets. The paired 95% t interval was [{d['ci95_low']:.2f}, {d['ci95_high']:.2f}].")
            lines+=['']
lines+=['## Interpretation','','The change in who sends explains most of the packet reduction. Sampling alone gave no clear additional packet benefit. The original pure methods used different numbers of draws and still produced the same mean packet counts. The 4-group threshold increased sampling during outages. Counts include delivered one-way packets, excluding network overhead. Similar reading counts mean smaller packet counts do not establish equivalent byte savings. Draws include both robots, pilot samples and vectorized batches. Planning times are approximate wall-clock measurements with five parallel workers. Lower entropy means less remaining uncertainty. The additional seeds were separate from this pilot, not a new external dataset. Intervals describe variability over paired maps.','','## Reproduce from mrac_sim','','~~~','python sampling_trial.py main pac sprt pac4 sprt4 exact_all exact_bundle hybridpac_bundle hybridsprt_bundle','python sampling_trial.py reference refbase refpac refsprt','python sampling_trial.py holdout reffastpac reffastsprt refbase exact_all hybridpac_bundle hybridsprt_bundle','python audit_sampling.py','~~~']
write_csv(out/'means.csv',summary)
write_csv(out/'paired.csv',diffs)
Path('SAMPLING_TRIAL.md').write_text('\n'.join(lines),encoding='utf8')
print('Verified',len(rows)*200,'steps')
