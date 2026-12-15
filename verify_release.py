"""Run from the supplied mrac_sim folder after extraction."""
import csv,statistics as st,math
from pathlib import Path
from scipy.stats import t
def read(f):
    with Path(f).open(encoding='utf-8-sig') as stream:
        return list(csv.DictReader(stream))
def check(test,label):
    if not test:raise ValueError(label)
root=Path('results/sample_plans')
def keyed(f):
    data=read(f)
    ix={(int(x['case']),x['policy'],int(x['seed'])):x for x in data}
    check(len(data)==len(ix)==1120,'mission coverage')
    return ix
a=keyed(root/'main.csv')
b=keyed('verification/repeat.csv')
clock={'planning_seconds','wall_seconds','median_latency_ms','p95_latency_ms'}
for key,x in a.items():
    check(all(x[k]==b[key][k] for k in x if k not in clock),key)
    check(x['status']=='complete' and int(x['completed_steps'])==200,key)
    check(int(x['delivered_messages'])==int(x['data_messages'])+int(x['control_messages']),key)
def vals(k,p,j):
    return [float(a[k,p,i][j]) for i in range(30,50)]
means=read(root/'means.csv')
check(len(means)==35,'main table')
for i,x in enumerate(means):
    k=i//5
    p=['never','always','exact_all','vote','cost'][i%5]
    for j,v in [('not_ac','disagreements'),('comm','delivered_messages'),('seconds','planning_seconds')]:
        check(abs(st.mean(vals(k,p,v))-float(x[j]))<.0000051,(i,j))
for x in read(root/'paired.csv'):
    k=int(x['case'])
    d=[i-j for i,j in zip(vals(k,x['first'],'delivered_messages'),vals(k,x['second'],'delivered_messages'))]
    mean=st.mean(d)
    half=st.stdev(d)*t.ppf(.975,19)/math.sqrt(20)
    for j,value in [('mean',mean),('ci95_low',mean-half),('ci95_high',mean+half)]:
        check(abs(float(x[j])-value)<1e-8,(k,j))
print('PASS. All 1120 reruns agree outside timing. All 35 main rows and paired packet intervals verified.')
