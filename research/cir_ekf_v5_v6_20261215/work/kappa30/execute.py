"""Fixed R30 v5 replay. Only kappa_s changes between arms, using R5 table."""
from pathlib import Path
import sys,os,json,hashlib,time,datetime,subprocess,shutil,tempfile
import numpy as np,pandas as pd,scipy
here=Path(__file__).resolve().parent
old=here.parent/'r30'
ws=here.parents[1]
base=ws/'outputs/r30_blind_v5_out'
dest=ws/'outputs/R30_kappa_s'
sys.path.insert(0,str(old))
import ekf as prior
from ekf import e,lock,root,raw,extraction,ref,adapt,verify,names
stage=root/'stage'
primary=e.METHODS[0];ct=e.METHODS[2]
routes=e.DEFAULT_R30_RUNS
jobs=[r+'__'+b for r in routes for b in (['R2_M5','R2_M4','P01_M5','P01_M4'] if r==routes[0] else ['R2','P01'])]
oldarm='C6_7.309';newarm='C6_R5'
keys=['run','basis','model','method']
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,d):p.write_text(json.dumps(d,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf8')
def csv(p):return pd.read_csv(p,float_precision='round_trip')
def stamp():return datetime.datetime.now().astimezone().isoformat()
def ktable():
 z=csv(old/'frozen/zone_table_v5.csv').set_index(['model','calibration','zone']).sort_index()
 assert len(z)==42 and z.index.is_unique
 rows=[]
 for model in e.MODELS:
  for method in e.METHODS:
   w=z.loc[(model,method)].loc[list(e.ZONES)]
   rho=w.c1_lag1_loso.iloc[0]; ks=w.kappa_s_sweep.iloc[0]
   assert abs(rho)<1 and w.c1_lag1_loso.eq(rho).all() and w.kappa_s_sweep.eq(ks).all() and abs(ks-(1+rho)/(1-rho))<1e-12
   assert list(w.n_poses)==[215,288,392]
   np.testing.assert_allclose(w.loso_s_rms**2+w.sigma_p**2,w.R_ss,atol=1e-14,rtol=0)
   row=dict(model=model,method=method,c1_lag1_loso=rho,kappa_s_r5=ks,kappa_s_fixed=7.309,variance_ratio=ks/7.309)
   for zone,v in zip(e.ZONES,w.R_ss):
    row.update({'R_ss_'+zone:v,'old_scaled_'+zone:v*7.309,'new_scaled_'+zone:v*ks})
   rows.append(row)
 return pd.DataFrame(rows)
def prepare():
 gov=Path.home()/".codex/research-governance"
 m=read(old/'manifest.json')
 assert e.KAPPA_S_BASE==7.309 and e.KAPPA_R_SWEEP==6.98
 assert subprocess.check_output(['git','-C',str(here.parent/'publish'),'rev-parse','HEAD'],text=True).strip()==m['source_commit']
 assert not subprocess.check_output(['git','-C',str(here.parent/'publish'),'status','--porcelain','-uno'],text=True).strip()
 for n,h in m['governance'].items():assert sha(gov/n)==h
 valid=read(old/'validation.json')
 assert sha(base/names[0])==valid['report_hash']
 for n,x in valid['csv_files'].items():assert sha(base/n)==x['sha256']
 report=read(base/names[0])
 for n,h in report['provenance']['code_sha256'].items():assert sha(old/n)==h
 assert sha(old/'as_supplied.py')==m['supplied_sha256'] and sha(old/'mapping.json')==lock['mapping']
 assert prior.build()==(old/'ekf_driver.py').read_text(encoding='utf8')
 for k,h in lock['inputs'].items():
  if k.startswith('r30/'):p=raw/k[4:]
  elif k.startswith('stage/'):p=root/k
  elif k.startswith('frozen/'):p=old/k
  else:continue
  assert sha(p)==h,p
 kk=ktable()
 reference=ws/'outputs/CIR_v5_kappa/03_R5_kappa_s.csv'
 pd.testing.assert_frame_equal(kk,csv(reference),check_exact=False,rtol=1e-13,atol=1e-14)
 kk.to_csv(here/'kappa.csv',index=False)
 traces={}
 for r in routes:
  d=extraction(r);fr=d/f'rf_txn_{r}_v5.csv'
  cfg=lock['runs'][r];ref(cfg['stage_run'])
  traces[r]=dict(txn_sha256=sha(fr),reference_sha256=cfg['ref_sha256'],r2_mono=cfg['r2_mono'],p01_mono=cfg['p01_mono'],s_rows=report['drives'][r]['extraction']['common_valid_rows'])
 for j in jobs:
  p=old/(j+'-1');rc=read(p/'receipt.json')
  assert rc['lock']==sha(old/'lock.json') and rc['ekf_driver']==sha(old/'ekf_driver.py')
  assert sha(p/'receipt.json')==report['provenance']['receipt_evidence'][p.name]['receipt_sha256']
  for f in names[2:]:assert sha(p/f)==rc['sha256'][f]
 evidence=dict(question='R30-C6-KS-R5-V5',role='IMPLEMENTER / self-check after earlier review',run=sys.argv[1],thread=os.environ['CODEX_THREAD_ID'],governance=m['governance'],repo=m['repo'],branch=m['branch'],upstream=m['source_commit'],r30_raw_commit=m['r30_data'],cir_commit=m['cir_data'],prior_run=m['run'],prior_report_sha256=valid['report_hash'],prior_lock_sha256=sha(old/'lock.json'),original_driver_sha256=sha(old/'ekf_driver.py'),prior_fixed_sha256=valid['csv_files'],frozen_ks_source=lock['inputs']['frozen/zone_table_v5.csv'],r13_ks_sha256=sha(reference),frozen_station_source=lock['inputs']['frozen/station_model_v5.csv'],inputs=traces,code={n:sha(here/n) for n in ['execute.py','launch.py','kappa.csv']},time=stamp(),versions=dict(python=sys.version,numpy=np.__version__,pandas=pd.__version__,scipy=scipy.__version__),jobs=jobs,
 contract='R2 M5 main; P01 and M4 sensitivity on same drives. Compare frozen matched C6 with fixed kappa_s=7.309 and method/model R5 kappa_s=(1+c1)/(1-c1) pooled over sweep poses, constant across zones. Frozen H2 A ZUPT 22st continuous R, kappa_r=6.98, gate=10.83, eval clocks unchanged. Rv=kappa_s*rs(x,y) at s update after optional range update on each seed, measured s and Jacobian unchanged. Compare drive-wise 20-seed medians vs original PRIMARY, original same method, and updated PRIMARY. Recovery vs old PRIMARY = new median <= old PRIMARY separately for each metric, not statistical equivalence. No fitting on R30. Post hoc, descriptive. Same data as prior evaluation.')
 save(here/'manifest.json',evidence)
 print(kk[['model','method','kappa_s_r5']].to_string(index=False))
def replay(part,out,rec,flush):
 run,cond=part.split('__')
 basis=cond.split('_')[0]
 models=[cond.split('_')[1]] if '_' in cond else list(e.MODELS)
 assert part in jobs
 conf=read(here/'manifest.json')
 ext=extraction(run)
 assert sha(ext/f'rf_txn_{run}_v5.csv')==conf['inputs'][run]['txn_sha256']
 assert sha(old/'lock.json')==conf['prior_lock_sha256']
 assert sha(old/'frozen/zone_table_v5.csv')==conf['frozen_ks_source'] and sha(old/'frozen/station_model_v5.csv')==conf['frozen_station_source']
 ks=csv(here/'kappa.csv').set_index(['model','method'])
 prev=old/(part+'-1')
 oldseed=csv(prev/names[3]).query("regime=='C6_matched'").set_index(['model','method','seed']).sort_index()
 oldsummary=csv(prev/names[2]).query("regime=='C6_matched'").set_index(['model','method'])
 stats=[];seeds=[];clock=None;errors=[];signals={}
 with tempfile.TemporaryDirectory(dir=out) as td:
  wk=Path(td)
  for f in ['sweep_txn.pkl','mapicp_B.pkl','mapicp_C2.pkl']:
   src=stage/'work'/f
   assert sha(src)==lock['inputs']['stage/work/'+f]
   shutil.copyfile(src,wk/f)
  (wk/'out').mkdir()
  os.environ.update(BC2_ROOT=str(stage/'inputs'),BC2_WORK=td,WORK=td,SR_ROOT=str(stage/'short_inputs'),SR_WORK=td,EQ5_DATA=str(stage/'eq5'))
  os.environ.pop('TRUTH_DELTA',None)
  sys.path[:0]=[str(stage/'code'),str(stage/'code/rs')]
  import common_rs as rs
  from ekf_v2 import SEEDS,GATE
  assert GATE==10.83 and list(SEEDS)==list(range(10,30))
  adapt(rs)
  assert 'else: Rv=kappa_s*rs(St[:,0],St[:,1])' in rs.src
  ff=e.build_cont_ekf(rs)
  assert '_rrr_eval' in ff.__code__.co_consts.__repr__()
  k=lock['runs'][run]['stage_run']
  rs.use_run(k);u,tr,x=rs.load_run(k)
  obs=pd.read_csv(ext/f'rf_txn_{run}_v5.csv')
  obs=obs.loc[obs.ok.eq(True)].copy()
  values=obs[['s_'+m for m in e.METHODS]].to_numpy(float)
  verify(run,u,tr,x,values,obs)
  assert np.isfinite(values[:,0]).sum()==conf['inputs'][run]['s_rows']
  t0=dict(rs.bases(k,x,tr))[basis];t1=min(float(x.t.max()),float(tr.t.max()))
  assert t0==conf['inputs'][run][basis.lower()+'_mono']
  rec.update(start_mono=t0,end_mono=t1,basis=basis,models=models,control=sha(prev/names[3]));flush()
  coeff=pd.read_csv(old/'frozen/station_model_v5.csv').set_index(['calibration','station'])
  zone=pd.read_csv(old/'frozen/zone_table_v5.csv').set_index(['calibration','model','zone']).sort_index()
  rrr=6.98*rs.RR['elev']
  for model in models:
   for mi,method in enumerate(e.METHODS):
    tab=zone.loc[(method,model)].loc[list(e.ZONES)]
    rss=tab.loso_s_rms.to_numpy(float)**2+tab.sigma_p.to_numpy(float)**2
    kp=ks.loc[model,method]
    np.testing.assert_allclose(kp[['R_ss_'+z for z in e.ZONES]],rss,atol=1e-14,rtol=0)
    st=rs.ST.copy(deep=True)
    st[e.COEFFICIENTS]=coeff.loc[method].loc[st.station,e.COEFFICIENTS].to_numpy(float)
    geom=rs.Model4(e.merge_26_to_22_stations(st),model,'elev')
    xx=x.assign(s=values[:,mi])
    saved=oldsummary.loc[model,method]
    for arm,factor in [(oldarm,7.309),(newarm,float(kp.kappa_s_r5))]:
     if os.environ.get('MANAGED_PROCESS_STOP_FILE') and Path(os.environ['MANAGED_PROCESS_STOP_FILE']).exists():raise SystemExit(2)
     per,extra,_,(tt,h,xy,ne)=ff(U=u,X=xx,Tr=tr,model=geom,arm='H2',t0=t0,t1=t1,rss=rss,rrr=rrr,dyf=e.DYF,variant='A',kappa_s=factor,zupt=True,s_far_off=False,cont_r=True)
     assert per.seed.tolist()==list(range(10,30))
     if clock is None:clock=tt.copy()
     assert np.array_equal(clock,tt) and len(tt)==saved.n_eval_txn and (np.diff(tt)>0).all()
     assert tt[0]>=t0 and tt[-1]<=t1 and t1-t0==saved.duration_s
     assert (h.shape==xy.shape==ne.shape==(len(tt),20)) and all(np.isfinite(v).all() for v in (h,xy,ne))
     valid=np.isfinite(xx.s.to_numpy()[np.searchsorted(xx.t.to_numpy(),tt)])
     assert np.array_equal(xx.t.to_numpy()[np.searchsorted(xx.t.to_numpy(),tt)],tt)
     last=(tt-tt[0])>(tt[-1]-tt[0]-60.)
     head=np.sqrt((h**2).mean(0));pos=100*np.sqrt((xy**2).mean(0));nm=ne.mean(0);end=np.sqrt((h[last]**2).mean(0));peak=np.abs(h).max(0)
     np.testing.assert_array_equal(head,per.head_rmse);np.testing.assert_array_equal(pos,100*per.xy_rmse)
     if arm==oldarm:
      org=oldseed.loc[model,method][['head_rmse_deg','xy_rmse_cm','nees3','last60_rmse_deg']].to_numpy(float)
      errors.append(float(np.max(np.abs(org-np.column_stack([head,pos,nm,end])))))
      assert errors[-1]<1e-10,errors[-1]
     kw=dict(run=run,basis=basis,model=model,method=method,arm=arm,kappa_s=factor)
     stats.append(dict(**kw,n_eval_txn=len(tt),n_valid_s=int(valid.sum()),duration_s=t1-t0,head_rmse_med_deg=np.median(head),xy_rmse_med_cm=np.median(pos),nees3_med=np.median(nm),head_rmse_max_deg=head.max(),xy_rmse_max_cm=pos.max(),head_rmse_iqr_deg=np.ptp(np.percentile(head,[25,75])),xy_rmse_iqr_cm=np.ptp(np.percentile(pos,[25,75])),head_max_abs_med_deg=np.median(peak),last60_rmse_med_deg=np.median(end),n_seeds_last60_gt6=int(sum(end>6)),s_reject_pct=100*extra['rej_s'],mean_nis_s=extra['nis_s'],mean_nis_r=extra['nis_r']))
     for si,seed in enumerate(per.seed):
      seeds.append(dict(**kw,seed=seed,head_rmse_deg=head[si],xy_rmse_cm=pos[si],nees3=nm[si],last60_rmse_deg=end[si],max_abs_head_deg=peak[si]))
     if run==routes[0] and basis=='R2' and model=='M5' and method in (primary,ct):
      prefix=('PRIMARY' if method==primary else 'ContTpl')+('_fixed' if arm==oldarm else '_R5')
      signals[prefix+'_heading']=h;signals[prefix+'_xy_cm']=100*xy
     print(part,model,method,arm,len(tt),flush=True)
 rec.update(eval_t_sha256=hashlib.sha256(clock.tobytes()).hexdigest(),max_control_abs=max(errors),control_rows=20*len(errors));flush()
 assert len(stats)==14*len(models) and len(seeds)==20*len(stats)
 pd.DataFrame(stats).to_csv(out/'summary.csv',index=False)
 pd.DataFrame(seeds).to_csv(out/'seeds.csv',index=False)
 if signals:np.savez_compressed(out/'times.npz',t=clock-clock[0],**signals)
if __name__=='__main__':prepare()
