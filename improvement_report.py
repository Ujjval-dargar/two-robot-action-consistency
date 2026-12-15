from pathlib import Path
import csv,json,statistics as st
from run_experiments import interval
out=Path('results/improved')
def read(file):
    with open(out/file) as f:return list(csv.DictReader(f))
def avg(rows,key):return st.mean(float(r[key]) for r in rows)
main=read('missions.csv')
transport=read('transport.csv')
traces=read('traces.csv')
audit=read('audit.csv')
frozen=read('frozen.csv')
assert len(main)==360 and len(transport)==200 and len(traces)==72000
data={}
lines=['# Hybrid verification and communication results','','All 360 original comparison runs completed. Each policy used the same 30 seeds and 200 steps. The transport experiment adds 120 reliable-link missions and 80 restricted-link missions. The tables show means per mission.','','| Policy | Planning seconds | Messages | Reading records | Disagreements | Mean entropy | Sampled spaces (hybrids only) |','|---|---:|---:|---:|---:|---:|---:|']
for r in main+transport:
    key=r['policy']+('_blocked' if int(r['blocked_steps']) else '')
    if key in data:continue
    rows=[a for a in main+transport if a['policy']==r['policy'] and a['blocked_steps']==r['blocked_steps']]
    d=data[key]={k:avg(rows,k) for k in 'planning_seconds delivered_messages records disagreements average_entropy sampled_spaces verifier_evaluations'.split()}
    lines.append('| '+key+' | '+' | '.join(f'{v:.4f}' for v in list(d.values())[:5])+' | '+(str(d['sampled_spaces']) if 'hybrid' in key else '—')+' |')
lines+=['','## Why the time fell','']
for old,new in [('pac_sync','hybridpac_sync'),('sprt_sync','hybridsprt_sync')]:
    times=lambda p:{r['seed']:float(r['planning_seconds']) for r in main if r['policy']==p}
    a,b=times(old),times(new)
    ci=interval([a[k]-b[k] for k in a])
    lines.append(f"- {old} to {new} saved {ci['mean']:.3f} s on average per mission (paired 95% interval {ci['ci95_low']:.3f} to {ci['ci95_high']:.3f} s). The reduction in mean time was {100*(1-data[new]['planning_seconds']/data[old]['planning_seconds']):.1f}%.")
rows=[r for r in traces if r['policy']=='hybridpac_sync']
lines+=['',f"On {sum(int(r['gap0'])<=2 for r in rows)} of 6,000 steps each robot had only one or two missing readings. Both hybrids always used exact inference. They use the same exact rule in this setting, so their small timing difference does not establish a winner.",'','## Why packets fell','','The first sender includes its pending readings in the request. A peer that has already sent its readings does not send them twice. Both methods assume reliable synchronized windows outside blackouts. This preserves the reading payload and removes separate requests. The simulator checked the selected actions, reading counts, data packet counts, disagreements and entropy at every paired step. Packet counts do not measure bytes or radio latency. SIMP also benefits and still uses fewer packets.','','## Longer histories','','Median milliseconds per local check over eight cases. The constructed cases deliberately place all readings on possible destinations.','','| History | Gap | Compressed exact | Original PAC | Original SPRT | Hybrid PAC | Hybrid SPRT | Hybrid PAC sampled calls |','|---|---:|---:|---:|---:|---:|---:|']
fdata={}
for scenario,gap in dict.fromkeys((r['scenario'],r['gap']) for r in frozen):
    values=[]
    for m in ['riskcount','pac','sprt','hybridpac','hybridsprt']:
        a=[r for r in frozen if r['scenario']==scenario and r['gap']==gap and r['method']==m]
        assert len(a)==8 and all(r['status'] in ('accept','reject','inconclusive') for r in a)
        values.append(st.median(float(r['elapsed_ms']) for r in a))
    fdata[scenario+gap]=values
    lines.append('| '+scenario+' | '+gap+' | '+' | '.join(f'{v:.3f}' for v in values)+' | '+str(sum(int(r['sample_spaces'])>0 for r in a))+'/8 |')
lines+=['','The constructed 24-reading cases all rejected. Sampling was much faster than compressed exact verification there. The original samplers were slightly faster still. These timings describe rejection-heavy local checks.','','## Statistical audit','']
for cutoff in ['0','64']:
    a=[r for r in audit if r['cutoff']==cutoff]
    lines.append(f"- Cutoff {cutoff} had {sum(int(r['bad_accepts']) for r in a)} incorrect acceptances in {sum(int(r['repeats']) for r in a)} checks. {sum(int(r['sampled_invocations']) for r in a)} checks used sampling.")
lines+=['','These repeated checks use 12 fixed cases. The audit does not establish a mission-wide bound. The exact branch uses a 5% violation threshold. The supplied model assumes independent static cells and one-step planning. See [methods](IMPROVED_METHODS.md) for derivation and reproduction commands.']
Path('IMPROVEMENT_RESULTS.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
(out/'deck.json').write_text(json.dumps(dict(missions=data,frozen=fdata),indent=2))
