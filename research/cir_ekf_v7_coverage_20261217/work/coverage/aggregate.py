from coverage_run import *
from collections import Counter
import re
fields=['yaw','xy','pose','x','y']
def rm(x):
 return re.sub(r'^(v5_|v6_)','',x)
def title(x):
 d={'C6_H0':'H0 (odometry + gyro)','C6_H1':'C6 H1 (range)','C6_PRIMARY':'C6 PRIMARY','C6_CURRENT':'C6 CURRENT','V6_ContTpl_MP':'v5 ContTpl','V6_ContTpl_RXBackoff':'v6 ContTpl + RX','V7_CFAR_Only':'v7 CFAR Only','v5_V4_Deconv_MP_indep':'v4 Deconv MP','C0_CURRENT':'C0 CURRENT','k5_PRIMARY':'C6 PRIMARY (R5 kappa)','k5_V5_ContTpl_MP_selfcal':'v5 ContTpl (R5 kappa)'}
 if x in d:return d[x]
 if x.endswith('_fixed'):return title(x[:-6])+' [fixed]'
 if x[:2] in ['SG','RX']:return 'v7 StrongGuide'+(' + RX' if x.startswith('RX') else '')+' a='+str(int(x[-3:])/100.)
 return rm(x).replace('_',' ')
def validate():
 l=read(here/'lock.json');ck(here/'coverage_run.py',l['code'])
 for n,h in l['source_lock'].items():ck(w.parent/n,h)
 jobs=read(here/'recheck.json')['processes']
 assert {j['id'] for j in jobs}=={j['id'] for j in read(here/'finish.json')['processes']}
 # The manager may reap descendants after normal root exit. Require the exit
 # code, a completed receipt, DONE, and a verified data digest in both cases.
 complete={j['id'] for j in jobs if j['exit_code']==0 and (j['state']=='exited' or
    (j['state']=='terminated' and j['stop_reason']=='root_exited' and j['termination']=='cooperative'))}
 assert all(j['ref_count']==0 and j['actual_process']['state']==j['job']['state']=='absent' and
            j['owners'][0]['ownership']=='released' and j['owners'][0]['task_state']=='completed' for j in jobs)
 for j in jobs:
  assert (Path(j['log_dir'])/'stdout.log').read_text(encoding='utf8').strip().endswith('DONE '+j['request_id'])
  if j['actual_supervisor']['state']!='absent':
   assert j['id']=='id-35ccc7fe24c4d1c6' and j['actual_supervisor']==dict(state='unknown',error=5)
 rows=[];evidence={};ids=set();kernels=set()
 for run in routes:
  for group,count in [('main',33),('v5',20),('v6',20)]+([('early',15)] if run in routes[:2] else []):
   d=here/(run+'-'+group+'-1')
   j=read(d/'receipt.json')
   assert j['n']==20*count and j['manifest']==sha(here/'lock.json') and j['resource'] in complete
   ids.add(j['resource']);kernels.add(j['sha256']['kernel.py'])
   assert j['timeline']==read(alp/(run+'-ekf-1')/'receipt.json')['timeline_sha256']
   for n,h in j['sha256'].items():ck(d/n,h)
   frame=csv(d/'metrics.csv');assert frame.run.eq(run).all() and len(frame)==20*count and not frame.duplicated(['method','seed']).any()
   assert set(frame.seed)==set(range(10,30)) and set(frame.method)==set(j['checks']) and set(frame.groupby('method').size())=={20}
   assert np.isfinite(frame.select_dtypes('number')).all().all()
   frame['source']=group
   rows.append(frame)
   evidence[d.name]={k:j[k] for k in ['started','completed','elapsed_s','resource','cmd','timeline','checks','code','sha256']}
   evidence[d.name]['exit_code']=0
 assert ids==complete and len(kernels)==1 and len(complete)==26
 z=pd.concat(rows,ignore_index=True)
 assert z.groupby('run').n.nunique().eq(1).all()
 for name in fields:
  assert (z[name+'_hits']<=z.n).all() and (z[name+'_hits']>=0).all()
  diff(z[name+'_hits']*100/z.n,z[name+'_cov95_pct'])
 dup=z[z.duplicated(['run','method','seed'],keep=False)]
 assert set(dup.method)=={'C6_PRIMARY'} and (dup.groupby(['run','method','seed'])[seedcols+['yaw_hits','xy_hits','pose_hits']].nunique()==1).all().all()
 z=z.drop_duplicates(['run','method','seed']).copy()
 assert len(z)==(8*(33+19+19)+2*14)*20
 z.insert(0,'label',z.method.map(title))
 z=z[['run','method']+[f for f in z if f not in ('run','method')]]
 # Check three archived versions against one another where the extractor was shared.
 for m,n in [('v6_V5_ContTpl_MP','V6_ContTpl_MP'),('v5_V5_ContTpl_MP_selfcal','V6_ContTpl_MP'),('v6_V6_ContTpl_RXBackoff','V6_ContTpl_RXBackoff'),('k6_PRIMARY','C6_PRIMARY')]:
  cols=seedcols+['yaw_hits','x_hits','y_hits','xy_hits','pose_hits']
  vals=lambda key:z[z.method==key].sort_values(['run','seed'])[cols].to_numpy()
  diff(vals(m),vals(n),1e-8)
 return z,evidence
def rollup(z):
 by=[]
 for (r,m),g in z.groupby(['run','method'],sort=False):
  rec={k:g.iloc[0][k] for k in ['run','method','label','config','arm','kappa_s','kappa_r','stations','continuous_R','variance','baseline_check','source']}
  rec.update(n_seeds=len(g),n_times=int(g.n.iloc[0]),seed_times=int(g.n.sum()),head_rmse_med_deg=g.head_rmse_deg.median(),position_rmse_med_cm=g.xy_rmse_cm.median(),mean_yaw_halfwidth_deg=g.yaw_halfwidth_mean_deg.mean(),mean_ellipse_m2=g.xy_area_mean_m2.mean(),yaw_z_rms=np.sqrt(np.mean(g.yaw_z_rms**2)),yaw_exact975_pct=100*g.yaw_exact975_hits.sum()/g.n.sum())
  for n in fields:
   hits=int(g[n+'_hits'].sum());v0=g[n+'_cov95_pct']
   rec.update({n+'_hits':hits,n+'_pct':100*hits/g.n.sum(),n+'_median_seed_pct':v0.median(),n+'_min_seed_pct':v0.min(),n+'_max_seed_pct':v0.max()})
  by.append(rec)
 by=pd.DataFrame(by)
 out=[]
 for name,rr in [('R13',routes[:2]),('R30',routes[2:]),('All8',routes)]:
  for m,part in by[by.run.isin(rr)].groupby('method',sort=False):
   if not set(part.run)==set(rr):
    assert name=='All8' and len(part)==2 and part.source.eq('early').all()
    continue
   rec=dict(cohort=name,method=m,label=title(m),n_runs=len(rr),seed_times=part.seed_times.sum(),mean_yaw_halfwidth_deg=part.mean_yaw_halfwidth_deg.mean(),mean_xy_area_m2=part.mean_ellipse_m2.mean(),head_mean_of_run_medians_deg=part.head_rmse_med_deg.mean(),position_mean_of_run_medians_cm=part.position_rmse_med_cm.mean(),mean_yaw_exact975_pct=part.yaw_exact975_pct.mean())
   for n in fields:
    pct=part[n+'_pct'];hits=part[n+'_hits'].sum()
    rec.update({n+'_macro_pct':pct.mean(),n+'_gap_pp':pct.mean()-95,n+'_mean_abs_gap_pp':(pct-95).abs().mean(),n+'_pooled_pct':100*hits/rec['seed_times'],n+'_hits':hits,n+'_median_seed_macro_pct':part[n+'_median_seed_pct'].mean(),n+'_min_run_pct':pct.min(),n+'_max_run_pct':pct.max()})
   out.append(rec)
 return by,pd.DataFrame(out)
if __name__=='__main__':
 z,ev=validate()
 by,group=rollup(z)
 dest.mkdir(exist_ok=True)
 for name,frame in [('per_seed',z),('by_drive',by),('summary',group)]:
  frame.to_csv(dest/(name+'.csv'),index=False,encoding='utf-8-sig')
  assert len(csv(dest/(name+'.csv')))==len(frame)
 flat=[t for r in ev.values() for t in r['checks'].values()]
 lim={n:max([t['metric_max'] for t in flat if t['scope']==n and t['metric_max'] is not None],default=None) for n in set(t['scope'] for t in flat)}
 check=dict(finished=stamp(),contract=read(here/'lock.json'),code=sha(here/'aggregate.py'),n_jobs=len(ev),repeat_control='Same C6 PRIMARY on each run, counted once',n_unique_seed_results=len(z),n_method_runs=len(by),n_methods_all8=len(group[group.cohort=='All8']),actual_runs=Counter(t['scope'] for t in flat),max_metric_error=lim,max_abs_asymmetry=max(q['asym'] for q in flat),max_abs_NEES3_diff=max(q['NEES_abs_max'] for q in flat),verified=ev,results={n.name:sha(n) for n in dest.glob('*.csv')})
 check['process_management']={j['request_id']:{k:j[k] for k in ['state','exit_code','actual_supervisor','ref_count','actual_process','job','termination','stop_reason']} for j in read(here/'recheck.json')['processes']}
 save(dest/'checks.json',check)
 print({k:v for k,v in check.items() if k not in ['contract','verified','results']})

