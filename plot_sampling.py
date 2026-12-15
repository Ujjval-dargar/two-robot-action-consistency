import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import csv,numpy as np
from pathlib import Path
out=Path('results/sampling_trial')
rows=list(csv.DictReader(open(out/'means.csv')))
fig,axes=plt.subplots(1,2,figsize=(13,5.6))
fig.subplots_adjust(left=.17,right=.95,bottom=.21,top=.72,wspace=.18)
colors=['#193354','#3466a1','#00847f','#ca6525']
methods=['Previous hybrid PAC','Bundled ENFORCEAC','Revised PAC','Reference without sampling']
for j,(ax,k,title,lim) in enumerate(zip(axes,['delivered_messages','disagreements'],['One-way packets','Steps with different plans'],[242,19])):
 for i,m in enumerate(methods):
    v=[float(r[k]) for r in rows if r['phase']=='additional' and r['method']==m]
    y=np.arange(3)*5+i
    ax.barh(y,v,color=colors[i],height=.83,label=['Previous hybrids','Bundled ENFORCEAC','Revised PAC and SPRT','New rule without sampling'][i])
    for a,b in zip(y,v): ax.text(b+lim*.012,a,f'{b:g}',va='center',fontsize=9)
 ax.set(xlim=(0,lim),ylim=(13.8,-.9))
 ax.set_yticks([1.5,6.5,11.5],['Reliable link','Scattered outages','Two long outages'] if not j else [])
 ax.set_title(title,loc='left',weight='bold',color=colors[0])
 ax.spines[:].set_visible(False)
 ax.tick_params(length=0,pad=8)
 ax.set_axisbelow(True); ax.grid(axis='x',alpha=.24)
fig.text(.038,.923,'Fewer packets came with more disagreements during scattered outages',fontsize=18,weight='bold',color=colors[0])
fig.legend(*axes[0].get_legend_handles_labels(),loc='upper left',bbox_to_anchor=(.03,.886),ncol=4,frameon=False)
fig.text(.04,.055,'Mean per 200-step mission on 20 paired maps. Reliable links used four moves. Outage tests used eight moves and 20 blocked steps.',fontsize=10)
fig.savefig(out/'comparison.png',dpi=155)
