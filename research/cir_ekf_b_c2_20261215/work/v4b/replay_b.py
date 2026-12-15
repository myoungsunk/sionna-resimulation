"""B adaptation. Use the frozen v4 extraction/runner code, B-specific route start, chain controls and matching ablations."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys,json,os,hashlib,datetime
import pandas as pd,numpy as np
v=Path(__file__).resolve().parent;w=v.parent;out=v/'run';base=w/'v4'
sys.path[:0]=[str(w),str(base)]
from make_sim import dump,utc,sha,stop
J=lambda p:json.loads(p.read_bytes())
j=J(v/'manifest.json');assert j['extraction_status']=='PASS'
stage=Path(j['stage']);basis=sys.argv[1];assert basis in ['R2','box']
sub=v/basis;sub.mkdir(exist_ok=True)
for name in ['rf_txn_B_v4.csv','station_model_v4.csv','zone_table_v4.csv']:
 assert sha(out/name)==j['checksums'][name]
assert sha(base/'cir_v4_run_ekf_c2.py')==j['checksums']['cir_v4_run_ekf_c2.py']
import cir_v4_run_ekf_c2 as r
r.RUN='B';r.BOX_OFFSET_C2=49.8
rec=dict(run='B',basis=basis,scope='same pre-existing v4 runner functions, R13 B start offsets. H0/H1 checked across all methods. No retuning.',time=utc(),code=sha(Path(__file__)),argv=sys.argv,resource=os.environ.get('MANAGED_PROCESS_ID'),managed_run=os.environ.get('MANAGED_PROCESS_RUN_ID'),threads=os.environ.get('OPENBLAS_NUM_THREADS'))
dump(sub/'receipt.json',rec)
assert rec['managed_run']==j['run'] and rec['threads']=='1'
with TemporaryDirectory(prefix='stage_B_',dir=sub) as tmp:
 rs=r.init_baseline_c2(stage,Path(tmp));policies,zone_df=r.load_v4_policies(out,rs)
 u,truth,x,obs=r.load_c2_v4_input(out,stage,rs)
 assert len(x)==2700 and obs.shape==(2700,6) and np.isfinite(obs).sum()==2695*6
 orig=pd.read_csv(v/'rf_txn_B_recal.csv').query("ok==True")
 np.testing.assert_array_equal(orig.s_PRIMARY.to_numpy(),obs[:,0])
 np.testing.assert_array_equal(orig.loc[orig.s_common_valid,'s_CURRENT'],x.s.to_numpy()[np.isfinite(obs[:,0])])
 traced=r.filter_with_trace(rs);meta=rs.STARTS.loc['B']
 _,lo,hi=next(z for z in r.c2_bases(rs,x,truth) if z[0]==basis)
 cut=float(meta.p01_mono)+544.2
 expected=pd.read_csv(w/'ekf_refs/ekf_recal_summary.csv').query("run=='B' and calibration=='PRIMARY' and basis==@basis and segment=='full'").set_index(['model','arm'])
 assert len(expected)==8
 np.testing.assert_allclose([lo,hi],[expected.iloc[0].t0_mono,expected.iloc[0].filter_end_mono],rtol=0,atol=1e-9)
 if basis=='R2':
  res=r.compute_drive_residuals(rs,truth,x,obs,policies)
  old=pd.read_csv(w/'ekf_refs/drive_residuals_recal.csv').query("run=='B' and calibration=='PRIMARY'").set_index(['model','zone']).sort_index()
  cols=['n_txn','n_pairs','rms','lag1_corr','kappa_s_diagnostic']
  np.testing.assert_allclose(res.query("method=='PRIMARY'").set_index(['model','zone']).sort_index()[cols],old[cols],atol=1e-10,rtol=0)
  res.to_csv(sub/'04_b_v4_drive_residuals.csv',index=False)
 print('PASS baseline signals and window',basis,lo,hi,flush=True)
 control={};summaries=[];seedrows=[];laps=[];maxdiff={};checks=0
 for col,m in enumerate(r.METHODS):
  data=x.assign(s=obs[:,col])
  for model in r.MODELS:
   geom,rss_own,kappa=policies[m,model];rss_ref=policies['PRIMARY',model][1]
   tasks=[('baseline','H0'),('baseline','H1')]+[(g,arm) for g in r.VARIANCE_REGIMES for arm in ('H2','H2s')]
   for reg,arm in tasks:
    stop()
    rss=rss_ref if reg=='fixed_rss' else rss_own
    kap=kappa if reg=='matched_rss_kappa' else r.KAPPA_S
    per,_,_,tr=traced(U=u,X=data,Tr=truth,model=geom,arm=arm,t0=lo,t1=hi,rss=rss,rrr=rs.RR['elev'],dyf=r.DYF,variant='A',kappa_s=kap,zupt=True,s_far_off=False)
    if not all(np.isfinite(val).all() for val in tr):raise ValueError('nonfinite trace')
    if arm in ['H0','H1']:
     if arm not in control:control[arm]=tr
     else:
      for s,t in zip(tr,control[arm],strict=True):np.testing.assert_array_equal(s,t)
      checks+=1
     if m!='PRIMARY':continue
    seedrow,summ=r.extract_seed_and_summary(meta,basis,lo,hi,arm,model,m,reg,kap,rss,truth,x.t,tr,per)
    if m=='PRIMARY' and reg in ['matched_rss','baseline']:
     ref=expected.loc[(model,arm)]
     for k,h in [('head_rmse_med_deg','head_rmse_deg'),('xy_rmse_med_cm','xy_rmse_cm'),('head_p95_med_deg','head_p95_deg'),('last60_rmse_med_deg','last60_rmse_deg'),('nees3_med','nees3'),('n_eval_txn','n_eval_txn'),('mirror_seeds','mirror_seeds')]:
      err=abs(float(summ[k])-float(ref[h]));maxdiff[k]=max(err,maxdiff.get(k,0.))
      assert err<1e-8,(basis,model,arm,k,err)
    seedrows.extend(seedrow);summaries.append(summ)
    if arm=='H2' and model=='M5' and reg=='matched_rss':
     tt,h,xy,nees=tr[:4]
     if m=='PRIMARY':
      times=tt.copy()
      np.testing.assert_array_equal(times,x.t[(x.t>=lo)&(x.t<=hi)].to_numpy()[:len(times)])
     else:np.testing.assert_array_equal(times,tt)
     np.savez_compressed(sub/(m+'_trace.npz'),time_s=tt,head_deg=h,horizontal_m=xy,nees=nees,seed=per.seed.values)
     if basis=='box':
      for leg,mask in [('lap1',tt<cut),('lap2_partial',tt>=cut)]:
       hh=np.sqrt(np.mean(h[mask]**2,axis=0));xx=100*np.sqrt(np.mean(xy[mask]**2,axis=0))
       laps.append(dict(run='B',basis=basis,method=m,segment=leg,arm=arm,model=model,variance_regime=reg,n_eval_txn=int(mask.sum()),head_rmse_med_deg=float(np.median(hh)),xy_rmse_med_cm=float(np.median(xx)),head_rmse_max_deg=float(hh.max()),peak_abs_heading_deg=float(abs(h[mask]).max())))
  print(utc(),basis,m,'complete',flush=True)
 assert checks==22 and len(summaries)==76 and len(seedrows)==1520
 pd.DataFrame(seedrows).to_csv(sub/'seeds.csv',index=False)
 pd.DataFrame(summaries).to_csv(sub/'summary.csv',index=False)
 if basis=='box':pd.DataFrame(laps).to_csv(sub/'laps.csv',index=False)
 rec.update(status='PASS',control_comparisons=checks,primary_errors=maxdiff,interval_s=[lo,hi],lap_boundary_s=cut,end=utc())
 dump(sub/'receipt.json',rec)
 print('PASS',basis,checks, maxdiff,flush=True)

