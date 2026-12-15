from table_i import cases,write_csv,Path
out=Path('results/sample_plans')
names={'never':'Baseline-II','always':'Baseline-I','exact_all':'ENFORCEAC','vote':'Sample vote','cost':'Packet cost'}
import csv,statistics as st
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
def read(p):
    with p.open() as f:return list(csv.DictReader(f))
rows=[x for x in read(out/'main.csv') if x['policy'] in names]
index={(int(x['case']),x['policy'],int(x['seed'])):x for x in rows}
assert len(index)==len(rows)==700
for x in rows:
    n,moves,p=cases[int(x['case'])]
    x.update(restrictions=n,moves=moves,initialization='Entropy-Init' if p else 'MaxEntropy-Init')
write_csv(out/'missions.csv',rows)
summary=[]
plt.rcParams.update({'font.family':'Times New Roman','svg.fonttype':'path'})
fig=plt.figure(figsize=(9.1,12.99))
ax=fig.add_axes([0,0,1,1]);ax.axis('off')
ax.set(xlim=(0,910),ylim=(1299,0))
def txt(x,y,s,size=15,**kw):
    ax.text(x,y,s,ha=kw.pop('ha','center'),va='center',fontsize=size,**kw)
def line(x,y,u,v,lw=.7):
    ax.plot([x,u],[y,v],lw=lw,color='black')
txt(455,26,'TABLE I',17)
txt(455,61,'ACTION INCONSISTENCY, COMMUNICATION AND TIME FOR 200 STEPS',14)
xs=[23,278,525,645,769,887]
mid=[(a+b)/2 for a,b in zip(xs,xs[1:])]
for x,h in zip(mid,['Input','Algorithm','Not-AC','COMM','Time']):txt(x,106,h,16)
for top,bot in [(88,684),(694,1114)]:
    for x in xs:line(x,top,x,bot)
    line(xs[0],top,xs[-1],top,1)
    line(xs[0],bot,xs[-1],bot,1)
for k,(n,moves,p) in enumerate(cases):
    y=124+140*k+10*(k>=4)
    if k!=4:line(xs[0],y,xs[-1],y)
    labels=[f'comm-restr = {n}',f'Motion prim. = {moves}','Entropy-Init' if p else 'MaxEntropy-Init']
    for j,s in enumerate(labels):txt(42,y+39+j*31,s,fontstyle='italic',ha='left')
    for j,(m,label) in enumerate(names.items()):
        a=[index[k,m,i] for i in range(30,50)]
        vals=[st.mean(float(r[h]) for r in a) for h in ['disagreements','delivered_messages','planning_seconds']]
        summary.append(dict(blocked=n,moves=moves,prior=labels[-1],algorithm=label,not_ac=vals[0],comm=vals[1],seconds=round(vals[2],5)))
        yy=y+14+j*28
        txt(mid[1],yy,label,color=('#123fba' if m=='exact_all' else '#003eae' if j>=3 else 'black'),weight='bold' if j>=3 else 'normal')
        for x,v in zip(mid[2:],[f'{vals[0]:g}',f'{vals[1]:g}',f'{vals[2]:.3f} s']):txt(x,yy,v,14.5)
write_csv(out/'means.csv',summary)
for j,s in enumerate(['Means over 20 paired simulations per setting, using seeds 30–49 on a 5 × 5 grid.',
'Not-AC counts steps with different joint plans. COMM counts delivered one-way packets.',
'Time is mean planning time per mission on this computer, excluding network delay.',
'Baseline-II never sends. Baseline-I always sends when possible. ENFORCEAC bundles readings.',
'Sample vote uses 32 draws. Packet cost uses 8, 32 or 64 draws when sampling is needed.',
'These results come from our independent implementation of the paper’s seven settings.']):
    txt(24,1142+j*25,s,12.6,ha='left')
for ext in ['png','svg']:fig.savefig(out/('Table_I.'+ext),dpi=200)
fig.savefig(out/'preview.png',dpi=88)
