import json,os,sys,time,hashlib,shutil,itertools,datetime
from pathlib import Path
import numpy as np,pandas as pd
import cir_purification_v5 as v
a=Path(__file__).resolve().parent
root=a.parent/'publish'/'research/cir_ekf_b_c2_20261215'
old=root/'outputs/ekf_v3_continuity_out'
j=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
m=j(a/'manifest.json')
excheck=j(a/'extract_check.json')
e=a/excheck['folder']
out=a/'combined'
out.mkdir(exist_ok=True)
n1='01_v5_bench_r5_ekf_report.json'; n2='02_v5_r5_station_summary.csv'
n3='03_v5_drive_residuals_S2.csv'; n4='04_v5_ekf_C6_summary.csv'; n5='05_v5_ekf_C6_per_seed.csv'
names=[n1,n2,n3,n4,n5]
base=j(e/n1)
finished=j(a/'finished.json')
byid={q['id']:q for q in finished['processes']}
receipts=[]
def verify(folder):
 rec=j(folder/'receipt.json')
 assert rec['run']==m['run'] and rec['script']==m['executed']==sha(Path(v.__file__)) and rec['input_manifest']==sha(a/'manifest.json')
 proc=byid[rec['resource']]
 assert proc['state']=='exited' and proc['exit_code']==0 and proc['ref_count']==0
 for k,h in rec['sha256'].items():assert sha(folder/k)==h,k
 receipts.append(rec)
verify(e)
regimes=['C6_matched','C7_fixed']
over={'parity':{},'C6_matched_M5':{},'C7_fixed_M5':{}}
rd=lambda f:pd.read_csv(f,float_precision='round_trip')
s2=[];sums=[];seeds=[];both=[]
for r in ['B','C2']:
 for basis in ['R2','box']:
  folder=a/(r+'_'+basis+'-1')
  verify(folder)
  assert receipts[-1]['extraction_checks']==sha(a/'extract_check.json')
  j1=j(folder/'overview.json')
  if basis=='R2':
   s2.append(rd(folder/n3));over['parity'][r]=j1['parity'][r]
  else:
   assert sha(folder/n3)==sha(a/(r+'_R2-1')/n3)
   assert j1['parity'][r]==over['parity'][r]
  for reg in regimes:
   name=reg+'_M5'
   over[name].setdefault(r,{})[basis]=j1[name][r][basis]
  sums.append(rd(folder/n4));seeds.append(rd(folder/n5));both.append(rd(folder/'seed_check_all_models.csv'))
s2,sums,seeds,both=[pd.concat(parts,ignore_index=True) for parts in (s2,sums,seeds,both)]
key=['run','basis','regime','model','method']
def check(data,cols,rows):
 assert len(data)==rows and not data.duplicated(cols).any(),(len(data),rows)
 assert not data.isna().any().any() and np.isfinite(data.select_dtypes('number')).all().all()
 assert set(data.method)==set(v.METHODS)
 print(rows,'passed')
check(s2,['run','grid','model','method','zone'],224)
check(sums,key+['segment'],168)
check(seeds,key+['seed'],1120)
check(both,key+['seed'],2240)
pd.testing.assert_frame_equal(seeds,both[both.model=='M5'].reset_index(drop=True),check_exact=True)
full=sums[sums.segment=='full'].set_index(key)
assert set(full.index)==set(itertools.product(['B','C2'],['R2','box'],regimes,v.MODELS,v.METHODS))
prev=pd.read_csv(old/'02_continuity_per_seed.csv')
oldsum=pd.read_csv(old/'01_continuity_ablation_summary.csv')
v4delta={};parmax=0.;aggerr=0.
for k,g in both.groupby(key):
 r,b,reg,mdl,me=k
 g=g.sort_values('seed')
 assert list(g.seed)==list(range(10,30))
 row=full.loc[k]
 q=g.head_rmse_deg
 actual=[q.median(),q.quantile(.75)-q.quantile(.25),q.max(),g.last60_rmse_deg.median(),(g.last60_rmse_deg>6).sum(),g.xy_rmse_cm.median(),g.xy_rmse_cm.max(),g.nees3.median()]
 ref=row[['head_rmse_med_deg','head_rmse_iqr_deg','head_rmse_max_deg','last60_rmse_med_deg','n_seeds_last60_gt6','xy_rmse_med_cm','xy_rmse_max_cm','nees3_med']].to_numpy(float)
 aggerr=max(aggerr,float(abs(ref-actual).max()))
 np.testing.assert_allclose(actual,ref,atol=1e-10,rtol=0)
 if me=='PRIMARY':
  other=both[(both.run==r)&(both.basis==b)&(both.regime=='C6_matched')&(both.model==mdl)&(both.method==me)].sort_values('seed')
  np.testing.assert_array_equal(g.select_dtypes('number').values,other.select_dtypes('number').values)
 if me in ('PRIMARY','V4_Deconv_MP_indep'):
  meth='PRIMARY' if me=='PRIMARY' else 'Deconv_MP_indep'
  z=prev[(prev.run==r)&(prev.basis==b)&(prev.config.str.startswith(reg[:2]))&(prev.model==mdl)&(prev.method==meth)].sort_values('seed')
  if len(z)==0:continue
  assert len(z)==20
  cols=['head_rmse_deg','xy_rmse_cm','nees3']
  err=abs(z[cols].values-g[cols].values).max(axis=0)
  if me=='PRIMARY':
   parmax=max(parmax,float(err.max()))
   np.testing.assert_allclose(z[cols].values,g[cols].values,atol=1e-8,rtol=0)
  else:v4delta['/'.join(k[:-1])]=err.tolist()
for (r,b,seg),df in sums.groupby(['run','basis','segment']):
 ref=oldsum[(oldsum.run==r)&(oldsum.basis==b)&(oldsum.segment==seg)]
 assert len(df)==28 and df.n_eval_txn.nunique()==1 and df.n_eval_txn.iloc[0]==ref.n_eval_txn.iloc[0]
 for _,row in df[df.method=='PRIMARY'].iterrows():
  row0=ref[(ref.method=='PRIMARY')&(ref.model==row.model)&(ref.config.str.startswith(row.regime[:2]))].iloc[0]
  for col in df.select_dtypes('number'):
   assert abs(row[col]-row0[col])<1e-8,(r,b,seg,col,row[col],row0[col])
for (r,grid,model,me),g in s2.groupby(['run','grid','model','method']):
 vals=g.set_index('zone')
 z=vals.loc[list(v.ZONES)]
 all0=vals.loc['all']
 assert z.n_txn.sum()==all0.n_txn==dict(B=2695,C2=1407)[r]
 np.testing.assert_allclose([np.average(z.rms**2,weights=z.n_txn),np.average(z.mean_res,weights=z.n_txn)],[all0.rms**2,all0.mean_res],rtol=0,atol=1e-12)
print('verified baseline, per-seed and residuals',parmax,aggerr)
s2.to_csv(out/n3,index=False)
sums.to_csv(out/n4,index=False)
seeds.to_csv(out/n5,index=False)
shutil.copyfile(e/n2,out/n2)
for name,df in [(n3,s2),(n4,sums),(n5,seeds)]:pd.testing.assert_frame_equal(rd(out/name),df,check_exact=True)
base['ekf_C6_overview']=over
base['extraction_elapsed_s']=base['total_elapsed_s']
base['total_elapsed_s']=round(max(rec['completed'] for rec in receipts)-min(rec['started'] for rec in receipts),2)
base['execution_checks']=dict(question=m['question'],role=m['role'],source_commit=m['source_commit'],branch=m['branch'],upstream=m['upstream'],governance=m['governance'],input_manifest_sha256=sha(a/'manifest.json'),attachment_sha256=m['attachment'],supplied_script_sha256=m['as_supplied'],executed_script_sha256=m['executed'],input_sha256=m['inputs'],runtime={k:m[k] for k in ('python','numpy','scipy','pandas')},changes=m['changes'],id=m['run'],results_02_05_sha256={n:sha(out/n) for n in names[1:]},preflight=j(a/'preflight.json'),drive=excheck['drive'],r5_vs_v4_max_abs=excheck['R5'],max_abs_primary_vs_previous_C6_C7_seeds=parmax,per_seed_summary_max_abs=aggerr,v4_reextracted_max_abs_by_seed_head_deg_xy_cm_nees=v4delta,rows={k:len(rd(out/k)) for k in names[1:]},exit_codes=[byid[z['resource']]['exit_code'] for z in receipts],started_utc=datetime.datetime.fromtimestamp(receipts[0]['started'],datetime.timezone.utc).isoformat(),finished_utc=datetime.datetime.fromtimestamp(max(z['completed'] for z in receipts),datetime.timezone.utc).isoformat())
base['interpretation']=[
'Offline replay of one partial recording per route, seeds 10 through 29 change initialization only. No independent post-selection test. No measured same-frame native LoS. No adoption.',
'All rows use the supplied mathematics. EKF H2 uses 22-station linear interpolation and continuous R. C6 uses method-specific Rss, C7 PRIMARY Rss. Both use fixed kappa_s 7.309 and range variance multiplier 6.98. The previously proposed range multiplier is held fixed, not re-estimated.',
'02 describes the free 2-psi fit, distinct from the Eq. 5 M5 coefficients. S2 uses all valid observations before EKF windowing. 04 includes M5 and M4. As supplied, 05 contains only full-window M5 per seed for both R2 and box. B box additionally has two lap summaries in 04.',
'Absorber checks reuse the template and self-cal training samples. Reflection is a separate descriptive check. The supplied scale_cir_to_reg is a per-dataset median. It cancels in single-method port ratios before rounding, but may affect the RX-dependent dBm hybrid. No claim of fully online normalization.',
'The V4 column is the reference extractor recomputed within v5. Its integer 3-tap scale differs from the previously aligned scale. R5 rounds dBm to four decimals, slightly changing the sweep. V4 drive observations exactly match the archive. Use the archived results for historical V4 claims.',
'Reported elapsed time spans extraction through the final parallel EKF job, including verification and handoff gaps. Checks cover observable metrics, not bitwise internal state parity.']
(out/n1).write_text(json.dumps(base,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf8')
assert j(out/n1)['methods']==list(v.METHODS)
dest=a.parents[1]/'outputs/cir_v5_out'
dest.mkdir(exist_ok=True)
for n in names:
 if (dest/n).exists():assert sha(dest/n)==sha(out/n)
 else:shutil.copyfile(out/n,dest/n)
 assert sha(dest/n)==sha(out/n)
(a/'validation.json').write_text(json.dumps(dict(sha256={n:sha(dest/n) for n in names},receipts=receipts,merge_sha256=sha(Path(__file__)),checks=sha(a/'check_extract.py')),indent=2))
print('verified delivery',[(k,(dest/k).stat().st_size) for k in names])

