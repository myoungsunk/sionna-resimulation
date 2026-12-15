import numpy as np,pandas as pd,hashlib,json,sys,datetime
from pathlib import Path
v=Path('work/v4');a=v/'ekf_input';d=Path('outputs/cir_v4_out')
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
man=read(v/'manifest.json')
rec={'question':'CIR-v4-C2-transfer','task':'post hoc descriptive checks of fixed v4 outputs. No replay or new treatment. Truth-indexed diagnostics do not measure filter innovations.','role':'IMPLEMENTER','time':datetime.datetime.now().astimezone().isoformat(),'command':'python -X utf8 work/v4/why.py','code':sha(Path(__file__)),'source':man['question'],'upstream':man['upstream'],'input_lineage':man['input_lineage'],'governance':man['governance'],'runtime':[sys.version,np.__version__,pd.__version__]}
for n,h in man['governance'].items():assert sha(Path.home()/'.codex/research-governance'/n)==h
hashes={d/k:h for k,h in read(v/'checked_results.json')['sha256'].items()}
hashes.update({v/k:h for k,h in read(v/'extraction_checked.json')['output_sha256'].items() if k.startswith('ekf_input')})
hashes[Path('work/gemini_full/C2.npz')]=man['checksums']['C2.npz']
hashes[Path('work/diag/geometry.json')]=man['checksums']['diag/geometry.json']
for p,h in hashes.items():assert sha(p)==h
rec['hashes']={str(p):h for p,h in hashes.items()}
(v/'why_check.json').write_text(json.dumps(rec,indent=2))
dev=pd.read_csv(a/'rf_txn_C2_v4.csv').query('s_common_valid==True')
st=pd.read_csv(a/'station_model_v4.csv')
zs=pd.read_csv(a/'zone_table_v4.csv').query("model=='M5'").set_index(['calibration','zone']).sort_index()
ds=pd.read_csv(d/'04_c2_v4_drive_residuals.csv').query("model=='M5'").set_index(['method','zone']).sort_index()
ekf=pd.read_csv(d/'02_c2_ekf_v4_per_seed.csv').query("basis=='R2' and model=='M5' and arm=='H2'")
arch=pd.read_csv('outputs/CIR_v4_interface/archive/ekf_recal_summary.csv').query("basis=='R2' and arm=='H2' and model=='M5' and run=='C2' and calibration=='PRIMARY'").iloc[0]
with np.load('work/gemini_full/C2.npz') as q:
 npz=pd.DataFrame({k:q[k] for k in ['txn','begin_us','x_map_m','yaw_deg','t_begin_mono_ns']})
dev=dev.merge(npz,on=['txn','begin_us'],validate='1:1')
assert len(dev)==1407
cm=read(Path('work/diag/geometry.json'))['corridor_model']['C2_pose_manifest']
dx=dev.x_map_m.to_numpy()-cm['coordinate_translation_m'][0]-(cm['analysis_anchor_xy_m'][0]-2.0476936631970295)
np.testing.assert_array_equal(dev.t_begin_mono_ns_y,dev.t_begin_mono_ns_x)
psi=np.deg2rad(dev.yaw_deg.to_numpy());t=dev.t_begin_mono_ns_x.values*1e-9
assert np.all(np.diff(t)>0) and np.all(np.isfinite(psi+dx))
r2=(t>=arch.eval_start_mono)&(t<=arch.eval_end_mono);last=r2&(t>t[r2].max()-60.)
print('R2,last',r2.sum(),last.sum(),t[r2].min(),t[r2].max(),arch.eval_end_mono)
assert r2.sum()==1375 and last.sum()==194
grp={'near':abs(dx)<.8,'mid':(abs(dx)>=.8)&(abs(dx)<2),'far':abs(dx)>=2,'all':np.ones_like(dx,bool)}
rms=lambda x:float(np.sqrt(np.mean(x**2)))
rows=[];obs=[];out=[];m0='PRIMARY'
for m in [m0,'Deconv_MP_indep','Deconv_MP_cons','Hybrid_RX_3tap_MP','Hybrid_Zone_Geom_MP','CIR_3tap']:
 f=st.loc[st.calibration==m].sort_values('dx')
 assert len(f)==26 and np.all(np.diff(f.dx)>0)
 c0,ac,bc=[np.interp(dx,f.dx,f[k]) for k in ['e0','ea','eb']]
 s=dev['s_'+m].to_numpy()
 pred=c0+ac*np.cos(2*psi)+bc*np.sin(2*psi)
 e=s-pred
 h=-2*ac*np.sin(2*psi)+2*bc*np.cos(2*psi)
 if m==m0:high=np.abs(h)>=np.median(np.abs(h[r2]))
 for z,g in grp.items():
  assert g.sum()==ds.at[(m,z),'n_txn']
  if z!='all':
   rows.append([m,z,100*(zs.at[(m,z),'loso_s_rms']/zs.at[(m0,z),'loso_s_rms']-1),100*(ds.at[(m,z),'rms']/ds.at[(m0,z),'rms']-1),100*(zs.at[(m,z),'R_ss']/zs.at[(m0,z),'R_ss']-1)])
  obs.append([m,z,int(g.sum()),rms(e[g])-ds.at[(m,z),'rms'],rms(e[g]),np.mean(e[g]),rms(h[g]),rms(e[g])/rms(h[g]),rms(s[g])])
 for z,g in [('R2',r2),('high',high&r2),('low',~high&r2),('last60',last),('early',r2&~last)]:
  obs.append([m,z,int(g.sum()),0.,rms(e[g]),np.mean(e[g]),rms(h[g]),rms(e[g])/rms(h[g]),rms(s[g])])
 for reg in ['matched_rss','fixed_rss']:
  def sel(n):
   c=ekf[(ekf.method==n)&(ekf.variance_regime==reg)].sort_values('seed')
   assert list(c.seed)==list(range(10,30))
   return c.set_index('seed')
  q=sel(m);p=sel(m0)
  def before(q):return ((q.head_rmse_deg**2*r2.sum()-q.last60_rmse_deg**2*last.sum())/(r2.sum()-last.sum()))**.5
  out.append([m,reg,q.head_rmse_deg.median(),q.xy_rmse_cm.median(),before(q).median(),q.last60_rmse_deg.median(),(q.head_rmse_deg<p.head_rmse_deg).sum(),(q.xy_rmse_cm<p.xy_rmse_cm).sum(),(before(q)<before(p)).sum(),(q.last60_rmse_deg<p.last60_rmse_deg).sum(),(q.head_rmse_deg-p.head_rmse_deg).median()])
selm=['PRIMARY','Deconv_MP_indep','Hybrid_RX_3tap_MP']
for name,df in [('zones',pd.DataFrame(rows,columns='method zone loso_pct residual_pct Rss_pct'.split())),('offline',pd.DataFrame(obs,columns='method zone count diff_err rms bias slope ratio s_rms'.split())),('time',pd.DataFrame(out,columns='method reg head xy early60excluded last60 hwin xywin earlywin latewin pairedmedian_deg'.split()))]:
 df.to_csv(v/('why_'+name+'.csv'),index=False)
 if name=='offline':rec['abs_max_S2_diff']=df.diff_err.abs().max()
 print(df[df.method.isin(selm)].round(6).to_string(index=False))
assert rec['abs_max_S2_diff']<1e-12
rec['status']='verified as descriptive analysis only'
rec['last60_count']=int(last.sum())
rec['r2_count']=int(r2.sum())
(v/'why_check.json').write_text(json.dumps(rec,indent=2))

