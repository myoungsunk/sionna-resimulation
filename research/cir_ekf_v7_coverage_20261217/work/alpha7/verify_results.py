from results import *
from PIL import Image
import re
checks=read(p/'checks.json')
for n,h in checks['files'].items():ck(dest/n,h)
jobs=read(p/'finish.json')['processes']
assert all(z['ref_count']==0 and z['actual_process']['state']==z['actual_supervisor']['state']==z['job']['state']=='absent' and not z['job'].get('active') for z in jobs)
ok={z['id'] for z in jobs if z['exit_code']==0 and z['state']=='exited'}
assert len(ok)==17
assert ok=={read(p/name/'receipt.json')['resource'] for name in checks['evidence']}
assert checks['n_v7_seed_rows']==1920 and checks['v7_perseed_max']==0 and checks['seed_reaggregation_max']==0 and max(checks['max_diff'].values())==0
s=csv(dest/'EKF_per_seed.csv')
o=csv(dest/'EKF_summary.csv')
detail=csv(dest/'EKF_by_run.csv')
r=csv(dest/'R5_summary.csv').set_index('method')
cl=csv(dest/'delay.csv')
assert r.loc[list(alpha),'all'].min()>r.at['PRIMARY','all']
assert cl[cl.run=='R5'].set_index('alpha').tauDiff_rms_after_clock_taps.idxmin()==.5
rows=[]
for z in reg:
 for j in (0,1):
  ids=[names(u)[j] for u in seq]
  df=o[(o.regime==z)&(o.group=='All8')&o.method.isin(ids)].set_index('method')
  assert all(df[key].idxmin()==ids[0] for key in ['heading_deg','position_cm'])
  assert all(df[key].idxmax()==ids[0] for key in ['H_gain_pct_vs_PRIMARY','P_gain_pct_vs_PRIMARY'])
 for m in order:
  by=s[(s.regime==z)&(s.method==m)]
  b=s[(s.regime==z)&(s.method=='PRIMARY')]
  expected=o[(o.regime==z)&(o.group=='All8')&(o.method==m)].iloc[0]
  gains=[]
  for j,col in enumerate(['head_rmse_deg','xy_rmse_cm']):
   vals=[100*(1-np.median(by[by.run==run][col])/np.median(b[b.run==run][col])) for run in routes]
   key=['H_gain_pct_vs_PRIMARY','P_gain_pct_vs_PRIMARY'][j]
   diff(np.mean(vals),expected[key],1e-12);gains.append(np.array(vals))
  assert int(((gains[0]>0)&(gains[1]>0)).sum())==expected.both_wins_vs_PRIMARY
  for i,run in enumerate(routes):
   rows.append(dict(regime=z,method=m,omitted_run=run,remaining_runs=7,H_gain_pct_vs_PRIMARY=np.delete(gains[0],i).mean(),P_gain_pct_vs_PRIMARY=np.delete(gains[1],i).mean()))
out(decorate(pd.DataFrame(rows)),'sensitivity_7runs')
print(pd.DataFrame(rows).query("method=='SG000' and omitted_run=='r30_b_seam055'"))
for f in dest.glob('*.png'):
 with Image.open(f) as pic:pic.verify()
assert len(list(dest.glob('*.png')))==5
a1=read(p/'contract.json')
checks.update(contract=a1,ekf_code=sha(p/'filter.py'),graphs=sha(p/'plot.py'),selfcheck=sha(p/'verify_results.py'),scope='Only timing correction scaled in software. No firmware, hardware, or repository edits. No independent audit. Secondary leave-one-run-out diagnostic for sensitivity of observed gains. Existing R30 reference limits apply.',management=dict(successful=17,attempts=18,supervisor_lost_before_workload=1,processes_active=0),executions={})
for name in checks['evidence']:
 d=read(p/name/'receipt.json')
 checks['executions'][name]={k:d[k] for k in ['resource','cmd','started','completed','elapsed_s','sha256']}
 checks['executions'][name]['exit_code']=0
checks['files']={f.name:sha(f) for f in dest.iterdir() if f.suffix in {'.csv','.png','.md'}}
save(dest/'verification.json',checks)
print('PASS',len(checks['files']),checks['totals'])

