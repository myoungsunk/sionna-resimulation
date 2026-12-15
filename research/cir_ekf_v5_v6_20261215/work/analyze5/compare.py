from pathlib import Path
import hashlib,json,datetime,sys,subprocess
import pandas as pd
import numpy as np
a=Path(__file__).resolve().parent;work=a.parent;proj=work.parent
v=work/'v5'; raw=proj/'outputs/cir_v5_out'
out=proj/'outputs/CIR_v5_analysis';out.mkdir(exist_ok=True)
ext=v/'extract-1'
j=lambda f:json.loads(f.read_bytes())
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
def csv(p):return pd.read_csv(p,float_precision='round_trip')
def chk(root,ref):
 for k,h in ref.items():assert sha(root/k)==h,k
hbase=j(v/'validation.json')['sha256'];hext=j(v/'extract_check.json')['sha256']
chk(raw,hbase);chk(ext,hext)
p=lambda n: next(raw.glob(f'{n:02d}*'))
base=j(p(1));source=j(v/'manifest.json')
assert source['executed']==sha(v/'cir_purification_v5.py')
assert source['source_commit']==subprocess.check_output(['git','-C',str(work/'publish'),'rev-parse','HEAD'],text=True).strip()
policy={n:sha(Path.home()/'.codex/research-governance'/n) for n in ['COMMON_CONTRACT.md','ROLE_IMPLEMENTER.md','ROLE_AUDITOR.md']}
assert policy['COMMON_CONTRACT.md']==source['governance']['COMMON_CONTRACT.md']
meta=dict(question='V5-DESCRIPTIVE-R5-C6-BC2',parent=source['question'],role='IMPLEMENTER (secondary analysis) then AUDITOR self-check; no new replay',policy=policy,repo=source['repo'],branch=source['branch'],input_commit=source['source_commit'],local_v5=source['executed'],parent_run=source['run'],hashes=hbase,extra=hext,analysis=sha(Path(__file__)),utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),version=[sys.version,pd.__version__,np.__version__],scope='Existing R13 logs. Station leave-one-out residuals, paired median RMSE ratios and paired seed wins. Post hoc, no inference on independent drives, no adoption or LoS truth.')
methods=base['methods'];M=methods
assert len(M)==7 and M[0]=='PRIMARY'
short=['PRIMARY','V4 MP','ContTpl','ResMP 0.8 P','ResMP 0.8 S','ResMP 1.2 S','Hybrid']
names=dict(zip(M,short))
fit,s2,ek,seeds=[csv(p(i)) for i in range(2,6)]
pose=csv(ext/'station_sweep_points_v5.csv').query('eligible_recal==True').copy()
models=csv(ext/'station_model_v5.csv');zone=csv(ext/'zone_table_v5.csv')
assert len(pose)==895 and pose.station.nunique()==26 and pose.pose_row.is_unique
assert pose.n_transactions_common.sum()==26090
assert len(models)==182 and not models.duplicated(['calibration','station']).any()
zones=['near','mid','far']
by=['run','basis','regime','model','method']
for d,cols,n in [(fit,['method','station'],182),(s2,['run','grid','model','method','zone'],224),(ek,by+['segment'],168),(seeds,by+['seed'],1120)]:
 assert len(d)==n and not d.duplicated(cols).any() and set(d.method)==set(M)
 assert np.isfinite(d.select_dtypes('number')).all().all()
def save(d,n):
 d.to_csv(out/n,index=False,encoding='utf-8-sig',float_format='%.12g')
 assert len(csv(out/n))==len(d)
def gains(d,keys,metrics):
 ref=d.query('method=="PRIMARY"').set_index(keys)
 d=d.copy()
 for k in metrics:
  d['base_'+k]=ref[k].reindex(d.set_index(keys).index).values
  d['gain_pct_'+k]=100*(1-d[k]/d['base_'+k])
 assert np.isfinite(d.select_dtypes('number')).all().all()
 return d
def rms(x):return np.sqrt(np.mean(x*x))
by_st=[];by_r5=[];maxerr=0
for mod,cols in [('M5',['e0','ea','eb']),('M4',['c0','a','b'])]:
 for meth in M:
  st=models[models.calibration==meth].sort_values('dx')
  e=[];z=[]
  for r in st.itertuples():
   df=pose[pose.station==r.station]
   alt=st[st.station!=r.station]
   theta=np.radians(2*df.psi_deg.to_numpy())
   x=df.dx_m.to_numpy()
   c,u,b=[np.interp(x,alt.dx,alt[n]) for n in cols]
   err=df['s_'+meth].values-(c+u*np.cos(theta)+b*np.sin(theta))
   zi=zones[int(np.searchsorted([.8,2.],abs(r.dx),side='right'))]
   by_st.append(dict(model=mod,method=meth,station=r.station,dx_m=r.dx,zone=zi,n_pose=len(err),loso_rms=rms(err),bias=err.mean()))
   e.extend(err);z.extend([zi]*len(err))
  rr=zone[(zone.calibration==meth)&(zone.model==mod)].set_index('zone')
  assert len(rr)==3
  err=np.array(e)
  assert len(err)==895 and np.isfinite(err).all()
  rec=dict(method=meth,model=mod,all_rms=rms(err),sigma_p=rr.sigma_p.iloc[0],lag1_loso=rr.c1_lag1_loso.iloc[0])
  for zn in zones:
   el=err[np.array(z)==zn]
   assert len(el)==rr.at[zn,'n_poses']
   rec[zn]=rms(el)
   maxerr=max(maxerr,abs(rms(el)-rr.at[zn,'loso_s_rms']))
  assert abs(rec['all_rms']**2-np.average(rr.loso_s_rms**2,weights=rr.n_poses))<1e-12
  by_r5.append(rec)
assert maxerr<1e-11,maxerr
station=gains(pd.DataFrame(by_st),['model','station'],['loso_rms'])
r5=gains(pd.DataFrame(by_r5),['model'],['all_rms','sigma_p']+zones)
r5['wins_26']=[int(((station.method==r.method)&(station.model==r.model)&(station.gain_pct_loso_rms>0)).sum()) for r in r5.itertuples()]
for k in ['eta','rms_2psi','h4','h6']:r5['median_'+k]=r5.method.map(fit.groupby('method')[k].median())
save(station,'r5_stations.csv');save(r5,'r5_summary.csv')
meta['max_loso_abs_diff']=float(maxerr)
print(r5.query('model=="M5"')[['method','near','mid','far','all_rms','gain_pct_near','gain_pct_mid','gain_pct_far','gain_pct_all_rms','wins_26','gain_pct_sigma_p']].round(5).to_string(index=False))
print('M4',r5.query('model=="M4"').gain_pct_all_rms.round(2).tolist())

target=['head_rmse_deg','xy_rmse_cm','last60_rmse_deg','nees3']
pair=seeds.copy()
for k in target:
 key=by[:-1]+['seed']
 assert set(pair.seed)==set(range(10,30))
 ref=pair[pair.method==M[0]].set_index(key)
 pair['primary_'+k]=ref[k].reindex(pair.set_index(key).index).values
 pair['drop_'+k]=pair['primary_'+k]-pair[k]
assert pair.notna().all().all()
save(pair,'paired_seeds.csv')
metrics=['head_rmse_med_deg','xy_rmse_med_cm','last60_rmse_med_deg','nees3_med','head_rmse_max_deg','xy_rmse_max_cm','head_max_abs_med_deg']
ek=gains(ek,by[:-1]+['segment'],metrics)
rows=[];maxerr=0
for keys,g in pair.groupby(by,sort=False):
 assert set(g.seed)==set(range(10,30)) and len(g)==20
 ref=ek[ek.segment=='full'].set_index(by).loc[keys]
 rec=dict(zip(by,keys))
 for n,k in zip(metrics[:4],target):
  maxerr=max(maxerr,abs(g[k].median()-ref[n]))
  rec['wins_'+k]=int((g['drop_'+k]>0).sum())
  rec['paired_drop_median_'+k]=g['drop_'+k].median()
  rec['paired_drop_q25_'+k]=g['drop_'+k].quantile(.25)
  rec['paired_drop_q75_'+k]=g['drop_'+k].quantile(.75)
 rec['wins_both']=int(((g.drop_head_rmse_deg>0)&(g.drop_xy_rmse_cm>0)).sum())
 assert (g.last60_rmse_deg>6).sum()==ref.n_seeds_last60_gt6
 rows.append(rec)
assert maxerr<1e-10
meta['max_seed_median_abs_diff']=float(maxerr)
e=ek.merge(pd.DataFrame(rows).assign(segment='full'),on=by+['segment'],how='left',validate='one_to_one')
for k in e.columns:
 if k.startswith('wins_'):e[k]=e[k].astype('Int64')
s2=gains(s2,['run','model','grid','zone'],['rms'])
save(e,'ekf_summary.csv');save(s2,'drive_s2.csv')
for k in ['head_rmse_med_deg','xy_rmse_med_cm']:
 base=e.query('method=="PRIMARY"').pivot(index=['run','model','basis','segment'],columns='regime',values=k)
 assert base.iloc[:,0].equals(base.iloc[:,1])
for r in ['B','C2']:
 q=e.query('model=="M5" and basis=="R2" and regime=="C6_matched" and run==@r')
 print(r,q[['method']+metrics[:4]+['gain_pct_'+k for k in metrics[:3]]+['wins_both','n_seeds_last60_gt6']].round(4).to_string(index=False))
print('S2',s2.query('grid=="st22" and model=="M5" and zone=="all"')[['run','method','gain_pct_rms']].round(3).to_string(index=False))
print('check',meta['max_loso_abs_diff'],maxerr)
meta['output_sha']={p.name:sha(p) for p in out.glob('*.csv')};meta['checks']='ACCEPT for observed summaries; restricted to existing recordings. No independent audit.'
(a/'record.json').write_text(json.dumps(meta,indent=2))


