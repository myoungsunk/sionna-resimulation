from common7 import *
from validation7 import special,check_loso
import shutil
man=read(a/'manifest.json')
cal=a/'cal-2'
runlock=read(a/'replay_lock.json')
for n,h in {**man['code'],**runlock['code']}.items():ck(a/n,h)
finish=read(a/'finish.json')
assert finish['ok']
jobs={p['id']:p for p in finish['processes']}
for p in jobs.values():
 assert p['actual_process']['state']==p['actual_supervisor']['state']==p['job']['state']=='absent' and p['ref_count']==0
def readlog(d):
 verify(d);q=read(d/'receipt.json')
 assert q['manifest']==sha(a/'manifest.json') and jobs[q['resource']]['exit_code']==0
 return q
log=readlog(cal);recs={'cal-2':log}
rep=read(next(cal.glob('01*.json')))
r5=csv(next(cal.glob('02*.csv')))
assert len(r5)==72 and not r5.duplicated(['method','zone','pol_regime']).any() and np.isfinite(r5.select_dtypes('number')).all().all()
checks={'ideal_cases':special(cal),'max_r5_loso_breakdown_error':check_loso(cal,r5),'R5_controls':check_cal(cal)}
rep['drives']={}
ep=[];sp=[];pp=[]
for run in routes:
 ext=a/(run+'-ex-1');d=a/(run+'-ekf-1')
 for f in [ext,d]:recs[f.name]=readlog(f)
 assert recs[d.name]['lock']==sha(a/'replay_lock.json')
 assert len(recs[d.name]['checks'])==9
 rep['drives'][run]=read(ext/'report.json')
 rep['drives'][run]['out_csv']=Path(rep['drives'][run]['out_csv']).name
 rep['drives'][run]['clock_inputs']=recs[ext.name]['clock']
 sp.append(csv(d/'s2.csv'));ep.append(csv(d/'summary.csv'));pp.append(csv(d/'seeds.csv'))
s,e,p=(pd.concat(g,ignore_index=True) for g in (sp,ep,pp))
keys=['run','method','regime','model','basis']
for df,sz,ky in [(s,384,['run','method','slice']),(e,96,keys),(p,1920,keys+['seed'])]:
 assert len(df)==sz and not df.duplicated(ky).any() and set(df.run)==set(routes) and set(df.method)==set(ms)
 assert np.isfinite(df.drop(columns=['lag1_corr'],errors='ignore').select_dtypes('number')).all().all()
assert set(s['slice'])==set('all near mid far xpol_null balanced far_xpol_null near_mid_xpol_null'.split())
assert (s.groupby(['run','slice']).n_txn.nunique()==1).all()
cnt=s[s.method==ms[0]].pivot(index='run',columns='slice',values='n_txn')
assert (cnt['all']==cnt['near']+cnt.mid+cnt.far).all() and (cnt['all']==cnt.xpol_null+cnt.balanced).all() and (cnt.xpol_null==cnt.near_mid_xpol_null+cnt.far_xpol_null).all()
assert cnt['all'].sum()==18079 and set(p.seed)==set(range(10,30)) and set(p.regime)=={'C7_fixed','C6_matched'} and set(p.basis)=={'R2'} and set(p.model)=={'M5'}
assert len(s[s.lag1_corr.isna()])==12 and s[s.lag1_corr.isna()].n_txn.max()<=3
grp=p.groupby(keys)
assert grp.size().eq(20).all()
rebuilt=grp.agg(head_rmse_med_deg=('head_rmse_deg','median'),xy_rmse_med_cm=('xy_rmse_cm','median'),head_rmse_max_deg=('head_rmse_deg','max'),nees3_med=('nees3','median'),last60_rmse_med_deg=('last60_rmse_deg','median'),n_seeds_last60_gt6=('last60_rmse_deg',lambda g:sum(g>6)))
checks['seed_max_reaggregation_error']=diff(rebuilt.sort_index().values,e.set_index(keys).sort_index()[rebuilt.columns].values)
checks['max_control_ekf_error']=max(max(recs[r+'-ekf-1']['checks'].values()) for r in routes)
checks['max_control_txn_error']=max(max(recs[r+'-ex-1']['comparison'].values()) for r in routes)
checks.update(seeds=len(p),summaries=len(e),drive_transactions=int(cnt['all'].sum()),r5_txns=26090,r5_probes=78270,zero_valid_groups=0,undefined_lag1=12)
sums={};pooled={}
for sl,f in s.groupby('slice',sort=False):
 ps=f.pivot(index='run',columns='method',values='rms')
 d=f.assign(sq=f.rms**2*f.n_txn).groupby('method')[['sq','n_txn']].sum()
 rr=(d.sq/d.n_txn)**.5
 sums[sl]={m:{'mean_pct_vs_PRIMARY':round(float((ps[m]/ps[ms[0]]-1).mean()*100),2),'mean_pct_vs_V6_RXBackoff':round(float((ps[m]/ps[ms[2]]-1).mean()*100),2)} for m in ms}
 pooled[sl]={'n_txn':int(d.n_txn.iloc[0]),'min_n_txn_across_drives':int(f.n_txn.min()),'rms':{m:float(rr[m]) for m in ms},'pct_vs_V6_RXBackoff':{m:round(float(rr[m]/rr[ms[2]]-1)*100,3) for m in ms}}
rep['s2_pooled_null_far_summary']=sums
rep['s2_pooled_by_transaction']=pooled
rows=[]
for key,runset in [('All8',routes),('R13',routes[:2]),('R30',routes[2:])]:
 for reg in ['C7_fixed','C6_matched']:
  f=e[(e.regime==reg)&e.run.isin(runset)]
  h,x=[f.pivot(index='run',columns='method',values=c)[ms] for c in ['head_rmse_med_deg','xy_rmse_med_cm']]
  for m in ms:
   g=dict(cohort=key,regime=reg,method=m,n_runs=len(runset),mean_head_deg=h[m].mean(),mean_xy_cm=x[m].mean())
   for lab,n in [('PRIMARY',ms[0]),('V6_RXBackoff',ms[2])]:
    g['head_gain_pct_vs_'+lab]=100*(1-h[m]/h[n]).mean()
    g['xy_gain_pct_vs_'+lab]=100*(1-x[m]/x[n]).mean()
    g['joint_wins_vs_'+lab]=int(((h[m]<h[n])&(x[m]<x[n])).sum())
   rows.append(g)
agg=pd.DataFrame(rows)
rep['ekf_equal_drive_summary']=agg[agg.cohort=='All8'].round(6).to_dict('records')
rep['total_elapsed_s']=round(max(q['time']+q['elapsed_s'] for q in recs.values())-log['time'],2)
rep['replay_scope']=dict(role='Existing data, implementation and self-check only. No new holdout, adoption or independent audit.',limits_R30=read(next((w.parent/'outputs/cir_v6_out').glob('01*.json')))['replay_scope']['limits_R30'],source_version=man['upstream'],thread_run=man['run'],input_methods='V6_ContTpl_MP is the former V5_ContTpl_MP. V6_ContTpl_RXBackoff is frozen. Per-probe dBm mixing. No guide retuning.',adjustments='Use pinned upstream loader and starts for R30. Preserve first 34 columns on export. Split by drive. Added solver counts and seed last-60 s metric. Per-drive out_csv basenames refer to intermediate records.',sign='s2_pooled_null_far_summary as supplied: mean of run-level percentage changes, negative is better. s2_pooled_by_transaction: RMS pooled over transactions, negative change is better. EKF gain is positive for improvement, averaged over per-drive median RMSE ratios.',limits='Primary-defined |s| > 0.70 proxy, not known path labels. R5 by pose, S2 by valid transaction before EKF window. Far-null has 3 records on B Seam055 and 1 on C2T. Lag-one undefined for those 12 rows. Clock fit checks balanced pairs after 2-tap masks. Clock residuals are not measured propagation-delay truth. No empirical false alarm calibration claimed.',verification=checks)
bundle=a/'deliver'
bundle.mkdir(exist_ok=True)
save(bundle/'01_v7_polarimetric_proto_report.json',rep)
shutil.copyfile(next(cal.glob('02*.csv')),bundle/'02_v7_r5_null_far_breakdown.csv')
for df,n in [(s,'03_v7_drive_residuals_S2_null_far.csv'),(e,'04_v7_ekf_summary.csv'),(p,'05_v7_ekf_per_seed.csv'),(agg,'06_v7_ekf_comparison.csv')]:
 df.to_csv(bundle/n,index=False)
 pd.testing.assert_frame_equal(df,csv(bundle/n),check_exact=True)
assert len(list(bundle.iterdir()))==6
print(checks)
print(agg.query("cohort=='All8'").iloc[:,[1,2,6,7,8,9,10,11]].round(3).to_string(index=False))
print('R5 far null gain',100*(1-.24207/.27737))
if not dest.exists():shutil.copytree(bundle,dest)
hashes={f.name:sha(f) for f in bundle.iterdir()}
for n,h in hashes.items():ck(dest/n,h)
save(a/'release.json',dict(question=man['question'],time=stamp(),cmd=sys.argv,manifest=sha(a/'manifest.json'),code={n:sha(a/n) for n in ['combine7.py','validation7.py']},run_id=man['run'],receipts={f:sha(a/f/'receipt.json') for f in recs},result=checks,outputs=hashes,manager=sha(a/'finish.json'),first_attempt='cal-1 supervisor lost to sandbox process cleanup before computation; managed retry cal-2 completed',claim='Existing tracks only, no independent audit. Control comparisons at the observation, aggregate and seed-metric levels only.'))

