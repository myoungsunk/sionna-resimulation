from common6 import *
import cir_purification_v6 as v
import itertools
cal=a/'cal-2'
runbook=read(a/'replay_lock.json')
manifest=read(a/'manifest.json')
prev=w.parent/'outputs/r30_blind_v5_out'
roots=[v5/'combined',prev]
reps=read(cal/'01_v6_bench_r5_r13_r30_report.json')
evidence={}
def receipt(p):
 r=read(p/'receipt.json')
 assert r['run']==manifest['run'] and r['manifest']==sha(a/'manifest.json')
 assert r['resource']==read(a/f'start-{p.name}.json')['processes'][0]['id']
 assert r['completed'] and r['elapsed_s']>0
 for n,h in r['sha256'].items():ck(p/n,h)
 evidence[p.name]=sha(p/'receipt.json')
 return r
for n,h in runbook['code'].items():ck(a/n,h)
for n,h in manifest['code'].items():ck(a/n,h)
for n,h in runbook['sources'].items():ck(a/n/'receipt.json',h)
tstart=receipt(cal)['time']
m5ks={}
c0={}
ss=[];summ=[];seeds=[];calz=csv(cal/'zone_table_v6.csv')
reg=list(v.EKF_REGIMES)
assert set(reg)=={'C6_matched','C7_fixed','C6_kratio'}
q=calz[calz.zone=='near'].set_index(['calibration','model']).kappa_s_sweep
ratio=lambda m,md: 7.309*(q[m,md]/q['PRIMARY',md])
for run in routes:
 ext=a/runbook['extractions'][run]
 assert receipt(ext)['old_ContTpl_max_diff']==0
 re=read(ext/'report.json')
 re['out_csv']=Path(re['out_csv']).name
 reps['drives'][run]=re
for job in runbook['jobs']:
 p=a/(job+'-1')
 rr=receipt(p)
 assert rr['replay_lock']==sha(a/'replay_lock.json') and rr['tag']==job
 r,b,m=job.split('__')
 if (p/'s2.csv').exists():ss.append(csv(p/'s2.csv'))
 summ.append(csv(p/'summary.csv'));seeds.append(csv(p/'seeds.csv'))
 meta=read(p/'meta.json')
 c0.update(meta['c0_controls'])
 assert all(meta['kappa_s_ratio_M5'][k]==round(float(ratio(k,'M5')),4) for k in v.METHODS)
 m5ks=meta['kappa_s_ratio_M5']
assert set(c0)==set(routes)
for r,j in read(prev/'01_r30_blind_report.json')['c0_baseline_controls'].items():
 assert j==c0[r],(j,c0[r])
for r,h,x in [('B',5.8514,18.86),('C2',2.1572,14.58)]:
 assert c0[r]['C0_PRIMARY_head_med_deg']==h and c0[r]['C0_PRIMARY_xy_med_cm']==x
df=pd.concat(summ,ignore_index=True)
per=pd.concat(seeds,ignore_index=True)
s2=pd.concat(ss,ignore_index=True)
st=csv(cal/'02_v6_r5_station_summary.csv')
modelkeys=['run','basis','model','method','regime']
sk=modelkeys+['segment']
pk=modelkeys+['seed']
ok=['run','grid','model','method','zone']
def complete(d,keys,expected):
 actual=list(d[keys].itertuples(index=False,name=None))
 assert len(actual)==len(set(actual))==len(expected) and set(actual)==set(expected),(keys,len(actual),len(expected),list(set(expected)-set(actual))[:2])
print('shape',len(st),len(s2),len(df),len(per),flush=True)
bas=[(r,b) for r in routes for b in ('R2','P01' if r in mapping else 'box')]
groups=[(r,b,md,m,k) for (r,b),(md,m,k) in itertools.product(bas,itertools.product(v.MODELS,v.METHODS,reg))]
complete(df,sk,[g+(seg,) for g in groups for seg in (['full','lap1','lap2_partial'] if g[:2]==('B','box') else ['full'])])
complete(per,pk,[g+(n,) for g in groups for n in range(10,30)])
complete(s2,ok,list(itertools.product(routes,['st22','st26'],v.MODELS,v.METHODS,[*v.ZONES,'all'])))
assert st.station.nunique()==26
complete(st,['station','method'],list(itertools.product(st.station.unique(),v.METHODS)))
assert len(st[st.station.str.contains('p019',case=False)])==28
assert all((d.stage_run==d.run.map(nick)).all() for d in [s2,df,per])
for d in [df,per,st]:
 assert np.isfinite(d.select_dtypes('number')).all().all(),d.isna().sum()
assert (df.n_eval_txn>0).all() and df.groupby(['run','basis','segment']).n_eval_txn.nunique().eq(1).all()
assert s2.groupby(['run','zone']).n_txn.nunique().eq(1).all()
assert not s2.loc[s2.n_txn>0,['rms','mean_res']].isna().any().any()
for run in routes:
 tr=s2[(s2.run==run)&(s2.zone=='all')];assert tr.n_txn.eq(reps['drives'][run]['extraction']['common_valid_rows']).all()
 assert (s2[(s2.run==run)&(s2.zone!='all')].groupby(['grid','model','method']).n_txn.sum()==tr.n_txn.iloc[0]).all()
aa=s2[np.isfinite(s2.lag1_corr)&(s2.lag1_corr<.999)]
np.testing.assert_allclose(aa.eff_corr_var,aa.rms**2*(1+aa.lag1_corr)/(1-aa.lag1_corr),atol=1e-11,rtol=1e-12)
for row in df.itertuples():
 assert row.kappa_s_used==(round(float(ratio(row.method,row.model)),4) if row.regime=='C6_kratio' else 7.309)
f=df[df.segment=='full'].set_index(modelkeys).sort_index()
g=per.groupby(modelkeys)
def test(l,r,atol=1e-10):
 np.testing.assert_allclose(l,r,rtol=0,atol=atol,equal_nan=True)
 return float(np.nanmax(np.abs(np.asarray(l)-np.asarray(r))))
reagg=[]
for k,kn in [('head_rmse_deg','head_rmse_med_deg'),('xy_rmse_cm','xy_rmse_med_cm'),('last60_rmse_deg','last60_rmse_med_deg'),('nees3','nees3_med')]:
 reagg.append(test(f[kn],g[k].median().reindex(f.index)))
for k,kn in [('head_rmse_deg','head_rmse_max_deg'),('xy_rmse_cm','xy_rmse_max_cm')]:
 reagg.append(test(f[kn],g[k].max().reindex(f.index)))
reagg.append(test(f.head_rmse_iqr_deg,(g.head_rmse_deg.quantile(.75)-g.head_rmse_deg.quantile(.25)).reindex(f.index)))
reagg.append(test(f.n_seeds_last60_gt6,per.assign(fail=per.last60_rmse_deg>6).groupby(modelkeys).fail.sum().reindex(f.index)))
cols=['head_rmse_deg','xy_rmse_cm','last60_rmse_deg','nees3']
pp=per[per.method=='PRIMARY'].set_index(['run','basis','model','seed','regime'])[cols]
for k in ['C7_fixed','C6_kratio']:
 assert test(pp.xs(k,level=-1).sort_index(),pp.xs('C6_matched',level=-1).sort_index())==0
ctrl={}
def comp(label,new,prior,keys,cols):
 f0=prior[prior.method.isin(refmet.values())].copy()
 f0['method']=f0.method.replace({j:i for i,j in refmet.items()})
 if 'segment' in keys and 'segment' not in f0:f0['segment']='full'
 l=f0.set_index(keys)[cols].sort_index()
 j=new.set_index(keys).loc[l.index,cols]
 assert len(l)==len(j) and len(j)>0
 ctrl[label]={'n':len(l),'max_abs':test(j,l,1e-8)}
for typ,oldp in zip(['R13','R30'],roots):
 comp(typ+'_per_seed',per,csv(next(oldp.glob('*per_seed.csv'))),pk,cols)
 comp(typ+'_summary',df,csv(next(oldp.glob('*C6_summary.csv'))),sk,['n_eval_txn','head_rmse_med_deg','head_rmse_max_deg','last60_rmse_med_deg','xy_rmse_med_cm','xy_rmse_max_cm','nees3_med'])
 comp(typ+'_S2',s2,csv(next(oldp.glob('*residuals_S2.csv'))),ok,['n_txn','rms','mean_res','lag1_corr'])
print('controls',ctrl,'reaggregation',max(reagg))
for d in [s2,per,df]:
 d['_r']=d.run.map({r:i for i,r in enumerate(routes)})
 d['_m']=d.method.map({r:i for i,r in enumerate(v.METHODS)})
 d['_g']=d.regime.map({r:i for i,r in enumerate(reg)}) if 'regime' in d else 0
 d['_b']=(d.basis!='R2').astype(int) if 'basis' in d else 0
 d['_z']=d.zone.map({r:i for i,r in enumerate([*v.ZONES,'all'])}) if 'zone' in d else 0
 d['_k']=d.model.eq('M4').astype(int)
 d.sort_values(['_r','_b','_k','_m','_g','_z'],kind='stable',inplace=True)
 d.drop(columns=['_r','_m','_g','_z','_b','_k'],inplace=True)
m5per=per[per.model=='M5'].copy()
assert len(m5per)==6720
reps['ekf_meta']=dict(c0_controls={r:c0[r] for r in routes},kappa_s_ratio_M5=m5ks)
for cohort,rs in [('R13',routes[:2]),('R30',routes[2:])]:
 rslt=v.evaluate_group_verdict(m5per,df,rs,basis='R2')
 for regname,rows in rslt.items():
  for name,metrics in rows.items():
   print(cohort,regname,name,metrics['mean_head_gain_pct'],metrics['mean_xy_gain_pct'],metrics['runs_both_improved'])
 reps['verdict_'+cohort+'_R2_M5']=rslt
reps['total_elapsed_s']=round(time.time()-tstart,2)
paths=['01_v6_bench_r5_r13_r30_report.json','02_v6_r5_station_summary.csv','03_v6_drive_residuals_S2.csv','04_v6_ekf_C6_summary.csv','05_v6_ekf_C6_per_seed.csv']
tmp=a/'checked'
tmp.mkdir(exist_ok=True)
shutil.copyfile(cal/paths[1],tmp/paths[1])
for d,name in zip([s2,df,m5per],paths[2:]):
 d.to_csv(tmp/name,index=False)
 pd.testing.assert_frame_equal(csv(tmp/name),d.reset_index(drop=True),check_exact=True)
limits=read(w.parent/'outputs/R30_kappa_s/06_replay_checks.json')['source_limits']
check=dict(r5_poses_used=895,s2_rows=len(s2),s2_zones_without_samples=int(s2.n_txn.eq(0).sum()),s2_undefined={k:int(n) for k,n in s2.isna().sum().items() if n},station_rows=len(st),summary_rows=len(df),seed_rows_M5_full=len(m5per),all_full_seed_records_including_M4=len(per),full_summary_max_error=max(reagg),prior_v5_agreement=ctrl,primary_identical_across_regimes=True,distinct_methods=len(v.METHODS),distinct_runs=len(routes),primary_and_v5_contTpl_s_identical_to_prior=True,coverage='R2 all; R13 also box (B split segments); R30 also P01. 05 follows supplied full M5 only. 04 includes M4 and M5. S2 uses pre-window all valid pairs. No omitted jobs.')
reps['replay_checks']=check
reps['replay_scope']={'role':'Implementation and self-check only; no adoption or new blind test. Pooled seed Wilcoxon entries are supplied descriptive diagnostics, not independent drives.', 'limits_R30':limits,'elapsed':'Wall-clock time including coordination between parallel tasks and validation.', 'source':'Pasted v6 script; R30 route starts and references supplied by the previously verified R30 adapter. R5 calibration frozen across all 8 drives. Original fields preserved. No filter tuning on drives.', 'backoff':'Weighted dBm (as implemented in supplied code), one shared weight per transaction. Empty admitted pole set has a three-tap fallback.','eff_corr_var':'Uncentered residual RMS squared times (1+lag1_corr)/(1-lag1_corr), not centered variance.', 'run':manifest['run'],'question':manifest['question'],'code_commit':manifest['upstream'],'branch':manifest['branch'],'raw_commit':manifest['r30_raw_commit'],'cir_commit':manifest['cir_commit'],'governance':manifest['governance'],'supplied_sha256':manifest['code']['as_supplied.py'],'manifest_sha256':sha(a/'manifest.json'),'replay_lock_sha256':sha(a/'replay_lock.json'),'aggregate_sha256':sha(Path(__file__)),'csv_sha256':{k:sha(tmp/k) for k in paths[1:]}}
save(tmp/paths[0],reps)
print('valid',check)
save(a/'validation.json',dict(validated=stamp(),checks=check,inputs=evidence,outputs={n:sha(tmp/n) for n in paths},aggregate=sha(Path(__file__))))

