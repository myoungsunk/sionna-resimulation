from replay import *
import stats,pandas as pd
from datetime import datetime
def loadj(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def csv(f):return pd.read_csv(f,encoding='utf-8-sig',float_precision='round_trip')
def finite(df):
 assert not df.isna().any().any() and np.isfinite(df.select_dtypes('number').values).all()
def aggregate():
 start=stamp()
 stats.test()
 job=read(cfg)
 for n,h in job['inputs'].items():ck(work.parent/n,h)
 ck(d/'replay.py',job['sha'])
 jobs=loadj(d/'terminal.json')['processes']
 assert len(jobs)==9
 for j in jobs:
  assert j['ref_count']==0 and j['job']['state']==j['actual_process']['state']==j['actual_supervisor']['state']=='absent'
  assert j['owners'][0]['task_state']=='completed' and j['owners'][0]['ownership']=='released'
  if j['request_id']=='B-diag-1':
   assert j['state']=='supervisor_lost' and 'empty containment verified' in j['detail']
  else:
   assert j['exit_code']==0 and j['state']=='exited'
   assert (Path(j['log_dir'])/'stdout.log').read_text(encoding='utf-8').strip().endswith("DONE "+j['request_id'])
 evidence=dict(question=job['question'],configuration=job,started=start,aggregate_cmd=sys.argv,aggregate_code=sha(Path(__file__)),stats_code=sha(d/'stats.py'),lock_hash=sha(cfg),observations={},managed_status={j['request_id']:[j['id'],j['state'],j['exit_code']] for j in jobs},prior_start='Default registry unavailable. First sandboxed supervisor ended before executing B; confirmed absent, used workspace registry and managed relaunch. All resources released and verified absent.',hashes={})
 curves=[];events=[];seeds=[];drives=[];innov=[]
 for r in routes:
  here=d/(r+'-diag-2');receipt=read(here/'receipt.json')
  assert receipt['route']==r and receipt['lock']==sha(cfg) and receipt['run']==job['run']
  assert any(j['request_id']==here.name and j['id']==receipt['resource'] for j in jobs)
  ck(here/'instrumented.py',receipt['kernel'])
  evidence['observations'][r]=receipt
  ts=[]
  for m in pairs:
   labels=dict(cohort='R13' if r in routes[:2] else 'R30',run=r,method=m)
   f=here/(m+'.npz')
   assert receipt['results'][m]['exact_t_error_P3']
   ck(f,receipt['results'][m]['hash'])
   with np.load(f,allow_pickle=False) as z:diag={k:z[k] for k in z.files}
   with np.load(old(r)/(m+'.npz'),allow_pickle=False) as z:t=z['t'];e=z['e'];P=z['P3']
   np.testing.assert_array_equal(t,diag['t'])
   for key in ('t','yaw_ref','s_index','r_index'):
    if ts:np.testing.assert_array_equal(diag[key],ts[0][key])
   ts.append(diag)
   dr,ss,cc,ee,ii=stats.analyze(t,e,P,diag,labels)
   drives.append(dr);curves+=cc;events+=ee;innov+=ii
   seeds.append(pd.DataFrame(ss).assign(**labels))
   print(r,m,len(t),round(dr['yaw_winkler_deg'],3),len(ee),flush=True)
 ds=pd.DataFrame(drives);ps=pd.concat(seeds,ignore_index=True);cl=pd.DataFrame(curves);ev=pd.DataFrame(events);iv=pd.DataFrame(innov)
 for df,n,keys in [(ds,16,[]),(ps,320,['seed']),(cl,672,['axis','nominal_pct']),(iv,320,['stream','lag']),(ev,len(ev),['seed','axis','first_index'])]:
  finite(df);assert len(df)==n and not df.duplicated(['run','method']+keys).any()
 assert set(ps.seed)==set(range(10,30)) and ds.n.sum()==33420
 compare=csv(od/'CIR_coverage95/per_seed.csv').query("method in ['SG000','C6_PRIMARY']")
 mm=ps.merge(compare,on=['run','method','seed'],suffixes=['','__prev'],validate='1:1')
 assert len(mm)==320
 diffs={}
 for k,oldkey in [('yaw_rmse_deg','head_rmse_deg'),('xy_rmse_cm','xy_rmse_cm__prev'),('pose_nees','nees3'),('xy_area95_m2','xy_area_mean_m2')]+[(k+'_cov95_pct',k+'_cov95_pct__prev') for k in ['x','y','yaw','xy','pose']]:
  diffs[k]=float((mm[k]-mm[oldkey]).abs().max());assert diffs[k]<1e-8,(k,diffs[k])
 for r in csv(od/'integrity_calibration.csv').itertuples():
  if r.method in ['Real_C6','Real_SG0']:
   m='C6_PRIMARY' if r.method=='Real_C6' else 'SG000'
   assert abs(ds.set_index(['run','method']).at[(r.run,m),'yaw_cal6_pp']-r.yaw_six_level_mean_abs_gap_pp)<1e-6
 evidence['comparison_max_abs']=diffs
 for key in ['yaw','lat','xy','pose']:
  me=ev[ev.axis==key].groupby(['run','method','seed']).span_s.max()
  df=ps.set_index(['run','method','seed'])
  np.testing.assert_allclose(me.reindex(df.index,fill_value=0),df[key+'_longest_s'])
 aa=ds.assign(cohort='All8')
 su=pd.concat([aa,ds]).groupby(['cohort','method'],sort=False).mean(numeric_only=True).reset_index()
 su['n_drives']=su.cohort.map({'All8':8,'R30':6,'R13':2})
 for col in ('n','seeds','seed_epochs','gap_count','r_updates','s_updates','duration_s'):
  su.drop(columns=col,inplace=True)
 for key in ['yaw','lat','long','xy','x','y','pose']:
  for stat in ['nees','cal6_pp','gap95_pp','cov95_pct']:
   assert su[key+'_'+stat].notna().all()
 main=su[su.cohort=='All8'].set_index('method')
 basecols=['yaw_rmse_deg','xy_rmse_cm','lat_rmse_cm','long_rmse_cm','yaw_p95_deg','yaw_p99_deg','yaw_max_deg','xy_p95_cm','xy_p99_cm','xy_max_cm','lat_p99_cm','lat_max_cm',
 'yaw_width95_deg','lat_width95_cm','xy_area95_m2','yaw_winkler_deg','lat_winkler_cm','long_winkler_cm','yaw_excess95_deg','lat_excess95_cm','xy_gaussian_nll','pose_gaussian_nll']
 basecols+=[k+'_'+s for k in ['yaw','xy','pose','lat','long','x','y'] for s in ['cov95_pct','gap95_pp','cal6_pp','nees','nees_abs_gap','longest_s','longest_worst_s','ratio95_max','ratio95_p99','episodes']]
 basecols+=[k+'_'+s for k in ['r','s'] for s in ['nis','nis_cov95_pct','nis_abs_gap','innovation_mean_std','rho1','abs_rho1','acf10_rms','reject_pct']]
 rr=[]
 for x in basecols:
  a,b=main.loc['C6_PRIMARY',x],main.loc['SG000',x]
  zz=ds.pivot(index='run',columns='method',values=x)
  change=zz.SG000-zz.C6_PRIMARY
  rr.append(dict(metric=x,C6_PRIMARY=a,SG000=b,delta=b-a,lower=int((change<0).sum()),equal=int((change==0).sum()),higher=int((change>0).sum())))
 comp=pd.DataFrame(rr)
 dest.mkdir(exist_ok=True)
 files={'by_drive':ds,'macro':su,'per_seed':ps,'calibration':cl,'acf':iv,'excursions':ev,'comparison':comp}
 for n,df in files.items():
  f=dest/(n+'.csv')
  finite(df);df.to_csv(f,encoding='utf-8-sig',index=False)
  evidence['hashes'][f.name]=sha(f)
 evidence.update(completed=stamp(),rows={k:len(df) for k,df in files.items()},samples_per_method=int(ds.seed_epochs.sum()/2))
 save(d/'evidence.json',evidence)
 print(evidence['rows'],diffs)
if __name__=='__main__':aggregate()
