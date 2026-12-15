from paper_check import out,GridModel,write_csv
from run_experiments import make_frozen
from mrac.algorithms import verify
from time import perf_counter
import statistics as st,json
rows=[]
for gap in (4,8,12,16):
 for seed in range(8):
  model=GridModel()
  v=make_frozen(3100+seed,gap,model).view(0)
  methods=['exact','exact_early','hybridpac','hybridsprt']
  for method in methods[seed%4:]+methods[:seed%4]:
   start=perf_counter()
   d=verify(model,v,method,seed=seed+5200,time=gap)
   t=1000*(perf_counter()-start)
   rows.append(dict(gap=gap,seed=seed,method=method,ms=t,evaluations=d.evaluations,status=d.status,sampled=sum(x.draws>0 for x in d.spaces.values())))
  assert next(r['status'] for r in rows[-4:] if r['method']=='exact')==next(r['status'] for r in rows[-4:] if r['method']=='exact_early')
 write_csv(out/'verify.csv',rows)
print({m:[round(st.median(r['ms'] for r in rows if r['gap']==g and r['method']==m),3) for g in (4,8,12,16)] for m in methods})
