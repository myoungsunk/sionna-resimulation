from pathlib import Path
import json,sys,shutil,hashlib,warnings
import pandas as pd,numpy as np
v=Path(__file__).resolve().parent;w=v.parent;prev=w/'v4';out=v/'run'
sys.path[:0]=[str(w),str(prev)]
from make_sim import sha,dump,utc
import cir_v4_run_ekf_c2 as r
J=lambda p:json.loads(p.read_bytes())
j=J(v/'manifest.json')
for basis in ['R2','box']:
 rec=J(v/basis/'receipt.json')
 assert rec['status']=='PASS' and rec['code']==sha(v/'replay_b.py') and rec['managed_run']==j['run'] and rec['control_comparisons']==22
for n in ['rf_txn_B_v4.csv','station_model_v4.csv','zone_table_v4.csv']:
 assert sha(out/n)==j['checksums'][n]
def comb(fn,outname):
 df=pd.concat([pd.read_csv(v/basis/fn,float_precision='round_trip') for basis in ['R2','box']],ignore_index=True)
 df.to_csv(out/outname,index=False)
 return df
q=comb('seeds.csv','02_b_ekf_v4_per_seed.csv')
s=comb('summary.csv','03_b_ekf_v4_summary.csv')
shutil.copyfile(v/'R2/04_b_v4_drive_residuals.csv',out/'04_b_v4_drive_residuals.csv')
zone=pd.read_csv(out/'zone_table_v4.csv').set_index(['calibration','model','zone']).sort_index()
r.RUN='B';r.BOX_OFFSET_C2=49.8
verdict=r.evaluate_go_nogo(s,zone)
verdict=json.loads(json.dumps(verdict).replace('c2_','b_'))
verdict.update(run='B',route='R13 b_loop3 (partial second lap)',baseline='PRIMARY',protocol='C2 v4 rules applied separately to B, R2 / H2 / M5. Base R5 LOSO comparisons use the actual unrounded table. The displayed reference differences use the archived six-decimal constants. Tolerances: 1e-6 LOSO and +0.05 deg worst heading. No adoption decision.',start_offset_box_s=49.8)
dump(out/'05_v4_showdown_verdict.json',verdict)
old=pd.read_csv(w/'ekf_refs/ekf_recal_summary.csv')
laps=pd.read_csv(v/'box/laps.csv')
assert len(laps)==12 and not laps.duplicated(['method','segment']).any()
for seg in ['lap1','lap2_partial']:
 c=laps[(laps.method=='PRIMARY') & (laps.segment==seg)].iloc[0]
 e=old.query("run=='B' and arm=='H2' and model=='M5' and basis=='box' and segment==@seg and calibration=='PRIMARY'").iloc[0]
 np.testing.assert_allclose([c.head_rmse_med_deg,c.xy_rmse_med_cm,c.n_eval_txn],[e.head_rmse_deg,e.xy_rmse_cm,e.n_eval_txn],atol=1e-10,rtol=0)
for basis in ('R2','box'):
 for meth in r.METHODS:
  with np.load(v/basis/(meth+'_trace.npz')) as f:
   h=f['head_deg'];xy=f['horizontal_m'];tt=f['time_s']
   assert h.shape==xy.shape==(len(tt),20) and np.all(np.diff(tt)>0)
   rows=q.query("basis==@basis and model=='M5' and arm=='H2' and variance_regime=='matched_rss' and method==@meth").sort_values('seed')
   np.testing.assert_array_equal(f['seed'],rows.seed)
   np.testing.assert_allclose(np.sqrt(np.mean(h*h,axis=0)),rows.head_rmse_deg,atol=1e-10,rtol=0)
   np.testing.assert_allclose(100*np.sqrt(np.mean(xy*xy,axis=0)),rows.xy_rmse_cm,atol=1e-10,rtol=0)
   if basis=='box':
    for seg,g in [('lap1',tt<rec['lap_boundary_s']),('lap2_partial',tt>=rec['lap_boundary_s'])]:
     a=laps[(laps.method==meth)&(laps.segment==seg)].iloc[0]
     np.testing.assert_allclose([a.n_eval_txn,a.head_rmse_med_deg,a.xy_rmse_med_cm],[g.sum(),np.median(np.linalg.norm(h[g],axis=0))/np.sqrt(g.sum()),100*np.median(np.linalg.norm(xy[g],axis=0))/np.sqrt(g.sum())],rtol=0,atol=1e-10)
shutil.copyfile(v/'box/laps.csv',out/'06_b_box_laps.csv')
# Keep the cross-drive comparison in one table, with the old CURRENT record labeled separately.
c2=w.parent/'outputs/cir_v4_out'
for n,h in J(prev/'checked_results.json')['sha256'].items():assert sha(c2/n)==h
pair=pd.concat([q,pd.read_csv(c2/'02_c2_ekf_v4_per_seed.csv')])
summ=pd.concat([s,pd.read_csv(c2/'03_c2_ekf_v4_summary.csv')])
rows=[]
for run in ['B','C2']:
 for basis in ['R2','box']:
  sk=summ.query("run==@run and basis==@basis and arm=='H2' and model=='M5'")
  for regime in r.VARIANCE_REGIMES:
   se=pair.query("run==@run and basis==@basis and model=='M5' and arm=='H2' and variance_regime==@regime")
   z=sk[sk.variance_regime==regime].set_index('method')
   h=se.pivot(index='seed',columns='method',values='head_rmse_deg');x=se.pivot(index='seed',columns='method',values='xy_rmse_cm')
   assert h.shape==x.shape==(20,6) and not h.isna().any().any() and not x.isna().any().any()
   base=z.loc['PRIMARY']
   prior=old.query("run==@run and basis==@basis and model=='M5' and arm=='H2' and calibration=='CURRENT' and segment=='full'").iloc[0]
   for m in r.METHODS:
    hed=z.loc[m,'head_rmse_med_deg'];xy=z.loc[m,'xy_rmse_med_cm']
    rows.append(dict(run=run,basis=basis,model='M5',arm='H2',variance_regime=regime,method=m,head_deg=hed,xy_cm=xy,head_gain_pct=100*(1-hed/base.head_rmse_med_deg),xy_gain_pct=100*(1-xy/base.xy_rmse_med_cm),head_wins=int((h[m]<h.PRIMARY).sum()),xy_wins=int((x[m]<x.PRIMARY).sum()),both_wins=int(((x[m]<x.PRIMARY)&(h[m]<h.PRIMARY)).sum()),head_worst_deg=h[m].max(),xy_worst_cm=x[m].max(),head_peak_abs_deg=z.loc[m,'head_max_abs_max_deg'],historical_CURRENT_head_deg=prior.head_rmse_deg,historical_CURRENT_xy_cm=prior.xy_rmse_cm))
df=pd.DataFrame(rows);df.to_csv(out/'07_B_C2_comparison.csv',index=False)
print(df.query("run=='B' and (basis=='R2' or variance_regime=='matched_rss')").iloc[:,1:15].round(4).to_string(index=False))
print(laps[['method','segment','head_rmse_med_deg','xy_rmse_med_cm']].round(4).to_string(index=False))
print({k:t['verdict'] for k,t in verdict['methods'].items()})

