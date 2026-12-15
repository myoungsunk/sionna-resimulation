from pathlib import Path
import os,sys,hashlib,json,tempfile
import numpy as np,pandas as pd
import cir_purification_v5 as v
a=Path(__file__).resolve().parent
w=a.parent
root=w/'publish'/'research/cir_ekf_b_c2_20261215'
sys.path.insert(0,str(w/'cont'))
import ekf_v3_model_continuity_test as c
stage=root/'stage'; diag=root/'work/diag'
orig=root/'outputs/ekf_v3_continuity_out'
prev=pd.read_csv(orig/'02_continuity_per_seed.csv')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
j=json.loads((a/'manifest.json').read_bytes())
assert sha(Path(v.__file__))==j['executed']
x=v.load_pair(root/'work/gemini_full/absorber_03.npz')
d=v.align_diag_by_frame_id(x,v.load_diag("absorber_03",len(x["frame_id"]),[diag]))
tpl=v.build_continuous_absorber_templates(x,d)
assert np.all(np.diff(tpl['rx_centers'])>0) and np.all(np.diff(tpl['pb_idx'])==1)
r=tpl['rx_centers']
g=v.interp_continuous_G_pb(r,tpl)
np.testing.assert_allclose(g,tpl['G_bins_pb'],atol=1e-12,rtol=0)
l=v.interp_continuous_G_pb(r-1e-7,tpl);h=v.interp_continuous_G_pb(r+1e-7,tpl)
assert abs(h-l).max()<1e-5
print('template',r,tpl['pb_idx'])
test=np.zeros((4,64),complex)
test[:,v.PRE_TAP+1]=1
tg=dict(tpl,tpl_bins=test,G_bins_pb=np.fft.fftshift(np.fft.fft(test,axis=1),axes=1)[:,tpl['pb_idx']])
e,info=v.batched_los_bounded_residual_mp(2j*test,r,tg,np.ones(4,bool))
for tm in (0.8,1.2):np.testing.assert_allclose(e[tm],4,atol=1e-11,rtol=0)
assert np.allclose(info['tau1_p10_50_90'],0)
res={'template_step_max_abs':float(abs(h-l).max()),'single_tap_power_error_max':float(max(abs(y-4).max() for y in e.values())),'ekf':{}}
with tempfile.TemporaryDirectory(dir=a) as tmp:
 rs=c.init_baseline(stage,Path(tmp))
 f=v.build_cont_ekf(rs)
 pol,_=c.load_all_policies(root/'work/v4/ekf_input',rs)
 for run in ['B','C2']:
  u,truth,x,obs=c.load_run_v4_input(run,root/('work/v4b/run' if run=='B' else 'work/v4/ekf_input'),stage,rs)
  for ca in ['C0','C6']:
   p=pol["PRIMARY","M5","st26" if ca=='C0' else "st22_lin"]
   kw=dict(U=u,X=x.assign(s=obs[:,0]),Tr=truth,model=p['geom'],arm='H2',t0=dict(rs.bases(run,x,truth))["R2"],t1=min(x.t.max(),truth.t.max()),rss=p['rss'],rrr=rs.RR["elev"]*(1 if ca=='C0' else 6.98),dyf=v.DYF,variant='A',kappa_s=v.KAPPA_S_BASE,zupt=True,s_far_off=False)
   per,_,_,(tt,hh,xy,ne)=f(**kw,cont_r=ca=='C6')
   p0=prev.query('run==@run and model=="M5" and basis=="R2" and method=="PRIMARY"')
   p0=p0[p0.config.str.startswith(ca)].sort_values('seed')
   np.testing.assert_array_equal(per.seed,p0.seed)
   vals=np.c_[np.sqrt(np.mean(hh**2,axis=0)),100*np.sqrt(np.mean(xy**2,axis=0)),np.mean(ne,axis=0)]
   ref=p0[['head_rmse_deg','xy_rmse_cm','nees3']].to_numpy()
   print(run,ca,len(tt),np.median(vals,axis=0),abs(vals-ref).max(axis=0))
   np.testing.assert_allclose(vals,ref,atol=1e-9,rtol=0)
   res['ekf'][run+'_'+ca]=dict(n=len(tt),max_abs_vs_previous_per_seed=abs(vals-ref).max(axis=0).tolist())
(a/'preflight.json').write_text(json.dumps(res,indent=2))

