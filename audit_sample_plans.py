from sample_plans import out,write_csv,Path,cases
from run_experiments import interval
import statistics as st,csv
def read(p):
    with p.open() as f:return list(csv.DictReader(f))
rows=read(out/'main.csv')
ix={(int(x['case']),x['policy'],int(x['seed'])):x for x in rows}
assert len(ix)==len(rows)==1120
metrics='delivered_messages disagreements records average_entropy planning_seconds sample_draws'.split()
methods={'exact_all':'Bundled ENFORCEAC','reffastpac':'Previous PAC','pactie':'Previous PAC with ties','vote1':'Vote with one draw','vote':'Sample vote','cost':'Packet cost'}
report=['# Two sampling-based communication algorithms','','Both robots use the same map probabilities, public visit locations and shared random seed. A sample is a pair of simulated observation histories from one hypothetical map. Neither robot reads the other’s private observations. Histories that cannot affect the next move are skipped.','','## Candidate 1 • Sample vote','','Draw 32 pairs. For each pair, give each plan one vote per robot that considers it optimal, including ties. Choose the plan with the most votes.','','## Candidate 2 • Packet cost','','Estimate how many one-way packets each possible reference plan would require. If both accept, zero packets are needed. If both reject, two are sent. When only one rejects, simulate whether the other will need to reply. Choose the lowest estimated cost. Start at eight pairs, extend to 32 and then 64 unless the best plan has zero observed cost or leads by at least one packet per pair on average. The stopping rule is a heuristic.','','## Execution','','Each robot checks the proposed plan against its actual local information gain. If equally optimal within 1e-12, it uses that plan. Otherwise it sends all pending readings. After delivery the robots recheck against the updated shared plan. The protocol assumes synchronous rounds and a shared seed. During a blackout each uses a local optimum. On a working link the check enforces current agreement. It provides no VERIFYAC certificate covering all possible histories.','','## What changed','','These replace the earlier PAC and SPRT tests. To isolate sampling budget, compare the same voting algorithm with one and 32 paired draws. To separate tie handling, compare previous PAC with and without acceptance of equally good plans. Each row averages 20 matched missions of 200 steps, seeds 30–49. Lower entropy means less map uncertainty. Seconds are local planning time measured with six workers. Draw counts include both robots generating the same pairs. Packets can carry many readings. Smaller packet counts need not imply proportional byte savings.']
diffs=[];means=[]
for k,(blocked,moves,p) in enumerate(cases):
    report+=['',f'## {moves} moves, {blocked} blocked steps, '+('informative prior' if p else 'uniform prior'),'','| Algorithm | Packets | Not-AC | Readings | Entropy | Seconds | Draws |','|---|---:|---:|---:|---:|---:|---:|']
    def values(m,j):
        return [float(ix[k,m,i][j]) for i in range(30,50)]
    for m,name in methods.items():
        a={j:st.mean(values(m,j)) for j in metrics}
        means.append(dict(case=k,algorithm=name,**a))
        report.append('| '+name+' | '+' | '.join(f'{v:.3f}' for v in a.values())+' |')
    changed=0
    for i in range(30,50):
        runs={}
        for m in ['vote','cost','vote1','pactie']:
            t=read(out/f'{k}_{i}_{m}.csv')
            assert len(t)==200
            for a,b in [('sample_draws','sample_draws'),('data_messages','delivered_messages'),('disagreement','disagreements')]:
                assert sum(int(x[a]) for x in t)==int(ix[k,m,i][b])
            runs[m]=[(x['action0'],x['action1'],x['data_messages']) for x in t]
        changed+=sum(a!=b for a,b in zip(runs['vote'],runs['cost']))
    report+=['',f'The two candidates differed on joint plan choices or packet counts on {changed} of 4,000 steps. Their trajectories can diverge.','']
    for m,n in [('vote1','vote'),('pactie','vote'),('pactie','cost'),('vote','cost')]:
        z=interval([a-b for a,b in zip(values(m,metrics[0]),values(n,metrics[0]))])
        diffs.append(dict(case=k,first=m,second=n,**z))
        report.append(f"- {methods[m]} minus {methods[n]} averaged {z['mean']:.2f} packets. Paired 95% t interval [{z['ci95_low']:.2f}, {z['ci95_high']:.2f}].")
report+=['','## Reproduction','','The 5 × 5 grid uses a 0.85 sensor, a 0.30 occupancy rate and horizon one. Informative priors are set to 0.7 for occupied cells and 0.3 elsewhere. Uniform priors use 0.5. These are independent simulations. The paper’s original maps and timings are separate. The intervals are descriptive, with no multiple comparison correction.','','~~~','python sample_plans.py main never always exact_all reffastpac pactie vote cost vote1','python audit_sample_plans.py','python render_sample_plans.py','~~~']
write_csv(out/'paired.csv',diffs)
write_csv(out/'diagnostics.csv',means)
Path('SAMPLE_PLANS.md').write_text('\n'.join(report),encoding='utf8')
