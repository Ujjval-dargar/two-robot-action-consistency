import csv,json,statistics as st,hashlib
from pathlib import Path
from paper_check import out,policies
from run_experiments import interval
def read(p):
 with open(p) as f:return list(csv.DictReader(f))
r=read(out/'missions.csv')
assert len(r)==140
for f,h in json.loads((out/'config.json').read_text())['source'].items():assert hashlib.sha256(Path(f).read_bytes()).hexdigest()==h
data={}
lines=['# VERIFYAC and ENFORCEAC comparison','','The first presentation uses two rows of Table I in the IROS paper. The reliable case uses four moves. The restricted case uses eight moves and 20 blocked instants. Both use a 0.5 prior and 200 planning steps. The earlier four-move blackout run is a different experiment.','','## Published results','','| Setting | Always share | Never share | ENFORCEAC |','|---|---|---|---|','| Four moves, reliable | 400 / 0 | 0 / 181 | 238 / 0 |','| Eight moves, blocked | 360 / 14 | 0 / 194 | 224 / 13 |','','Each entry gives one-way communications / inconsistent planning steps. Source: Kundu et al., IROS 2024, Table I and IP_presentation.pdf, slide 19. The authors’ exact maps, noise realizations and packet grouping are unavailable. Our implementation uses a 5 × 5 grid, 0.85 sensor accuracy and 0.30 target density. Compare methods within each simulation setting.']
for moves in [4,8]:
 d=data[str(moves)]={}
 lines+=['',f'## {moves} moves, {0 if moves==4 else 20} blocked steps','','Mean per 200-step mission across seeds 0–9.','','| Method | Packets | Reading records | Disagreements | Planning seconds | Mean entropy | Hybrid sampled checks |','|---|---:|---:|---:|---:|---:|---:|']
 traces={}
 for p in policies:
  a=sorted([x for x in r if x['moves']==str(moves) and x['policy']==p],key=lambda x:int(x['seed']))
  assert [int(x['seed']) for x in a]==list(range(10))
  traces[p]=[]
  for x in a:
   rows=read(out/f"{moves}_{x['seed']}_{p}.csv")
   assert len(rows)==200
   assert sum(int(t['data_messages'])+int(t['control_messages']) for t in rows)==int(x['delivered_messages'])
   for k in ['disagreements','records','sampled_spaces','verifier_evaluations']:
    assert sum(int(t['disagreement' if k=='disagreements' else k]) for t in rows)==int(x[k])
   traces[p].extend((t['action0'],t['action1'],t['records'],t['data_messages']) for t in rows)
  d[p]={k:st.mean(float(x[k]) for x in a) for k in 'delivered_messages records disagreements planning_seconds average_entropy sampled_spaces'.split()}
  lines.append('| '+p+' | '+' | '.join(f'{v:.3f}' for v in d[p].values())+' |')
 for p in policies[-2:]:
  diff=sum(a!=b for a,b in zip(traces[p],traces['exact_bundle']))
  lines+=['',f'{p} differed from exact verification with the same exchange on {diff} of 2,000 steps when comparing joint choices, records and data packets.']
lines+=['','## How to read the comparison','','VERIFYAC checks whether every possible missing history supports the local joint plan. ENFORCEAC decides who sends information and repeats the check. exact_selective sends one oldest reading per triggered sender. exact_all uses the same sender conditions and sends all pending readings from that sender. exact_bundle uses VERIFYAC with the candidates’ full synchronization rule. The hybrids accept exact violation probability up to 5% for at most 64 groups and otherwise use PAC or SPRT. A packet can carry several readings. Lower packet counts alone cannot establish a saving in bytes.','','To repeat the study, run `python paper_check.py`, `python verify_check.py` and `python audit_paper.py` from the project directory. Raw per-step traces and hashes are in `results/paper_check`.']
v=read(out/'verify.csv')
assert len(v)==128
extra=['','## Verification time','','Median milliseconds per local check on eight paired histories per length. Full VERIFYAC also collects information to select senders. Early exact stops when the decision is known.','','| Missing readings per robot | Full VERIFYAC | Early exact | Hybrid PAC | Hybrid SPRT |','|---|---:|---:|---:|---:|']
for gap in ('4','8','12','16'):
 times=[]
 for m in ['exact','exact_early','hybridpac','hybridsprt']:
  tests=[x for x in v if x['gap']==gap and x['method']==m]
  assert sorted(int(x['seed']) for x in tests)==list(range(8))
  times.append(st.median(float(x['ms']) for x in tests))
 extra.append('| '+gap+' | '+' | '.join(f'{x:.3f}' for x in times)+' |')
extra+=['','Both candidates stayed in the exact branch for all mission checks. Neither demonstrated a saving from sampling. The earlier reliable result of about 185 packets used 30 seeds. This comparison uses ten paired seeds and gives 186.6. Comparing either with the published 238 cannot isolate an algorithm effect.','']
lines[-1:-1]=extra
(out/'summary.json').write_text(json.dumps(data,indent=2))
Path('PAPER_COMPARISON.md').write_text('\n'.join(lines),encoding='utf8')
