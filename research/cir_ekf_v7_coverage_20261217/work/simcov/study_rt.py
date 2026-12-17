"""F6-RT-R13-C6-Coverage / controlled replay. Run from workspace. No training on driving truth."""
from pathlib import Path
import sys,os,json,hashlib,platform,time,datetime,subprocess
here=Path(__file__).resolve().parent
work=here.parent;pr=work/'coverage'
sys.path.insert(0,str(pr))
import coverage_run as c
import numpy as np,pandas as pd
v=c.v
art=Path(os.getenv('CIR_F6_ARTIFACTS', str(work.parent/'inputs')))
rt0=art/'F6_MEASTRAJ_RT_GITHUB_20261213'
rt=rt0/'data/F6_RF_PACKAGE_MEASTRAJ_20261212'
stat=art/'F6_RF_PACKAGE_20261210'
ss=stat/'CENTERLINE_STATION_SWEEP'
ref=work.parent/'outputs/CIR_coverage95'
dest=ref.parent/'SIM_coverage95'
H0=pr/'lock.json'
read=c.read
sha=c.sha
tag=here/'study.json'
D=['B','C2'];V=('full','LoS')
df=1950000.;T=1/(4*257*df);light=299792458.
arms=['Real_C6','Real_SG0','Real_C0','RT_as_is','RT_s_only','RT_Full_C0','RT_Full_C6','RT_LoS_C6','RT_SG0','Real_r_only','RT_r_only']
def write(file,d):
 file.write_text(json.dumps(d,indent=2,ensure_ascii=False,allow_nan=False,default=lambda x:x.item())+'\n',encoding='utf8')
def meta():
 return dict(started=c.stamp(),time=time.time(),argv=sys.argv,python=sys.version.split()[0],numpy=np.__version__,pandas=pd.__version__,scipy=c.scipy.__version__,code=sha(Path(__file__)),threads=os.environ['OPENBLAS_NUM_THREADS'],cpu=platform.processor())
def stop():
 if os.getenv('MANAGED_PROCESS_STOP_FILE') and Path(os.environ['MANAGED_PROCESS_STOP_FILE']).exists():sys.exit(130)
def contract():
 m=read(H0); ev=read(ref/'checks.json')
 def git(*x):return subprocess.check_output(['git','-C',str(c.repo),*x],text=True).strip()
 assert git('rev-parse','HEAD')==m['upstream'] and git('branch','--show-current')==m['branch'] and not git('status','--porcelain','--untracked-files=no')
 geo=read(rt/'SOURCE_MANIFESTS/POSE_MANIFEST.json')
 assert m['governance']==geo['governance_sha256']
 for n,h in m['governance'].items():c.ck(Path.home()/'.codex/research-governance'/n,h)
 for n,h in m['source_lock'].items():
  if 'v7/supplied7' in n or 'alpha7/' in n:c.ck(work.parent/n,h)
 c.ck(pr/'coverage_run.py',m['code'])
 c.ck(ref/'per_seed.csv',ev['results']['per_seed.csv'])
 files=[H0,pr/'coverage_run.py',ref/'checks.json',ref/'per_seed.csv',c.alp/'study.py',work/'v7/supplied7.py',rt/'MANIFEST.json',stat/'SHA256SUMS',c.stage/'eq5/eq5_code.zip',c.stage/'eq5/station_fits.csv',c.stage/'eq5/station_sweep_points.csv']
 files+=list((c.stage/'code').glob('*.py'))+[c.stage/'code/rs/common_rs.py',c.stage/'code/short_routes/route_start_times.csv']
 files+=list((c.stage/'work').glob('*.pkl'))
 pins=read(rt/'MANIFEST.json')['output_sha256']
 for n,h in pins.items():
  if 'H_' in n or n in ('frequencies_hz.npy','SOURCE_MANIFESTS/POSE_MANIFEST.json') or n.endswith('RF_MEASUREMENTS.csv'):
   c.ck(rt/n,h);files.append(rt/n)
 for row in (stat/'SHA256SUMS').read_text(encoding='utf-8-sig').splitlines():
  h,n=row.split(maxsplit=1)
  if n=='frequencies_hz.npy' or (n.startswith('CENTERLINE_STATION_SWEEP/') and n.split('/')[-1] in ['H_full.npy','H_LoS.npy','MATCHED_MEASURED_SIM_FEATURES.csv','POSES.csv']):
   c.ck(stat/n,h);files.append(stat/n)
 for r in D:
  files+=c.paths(r,7)
  for met in ['C6_PRIMARY','C0_PRIMARY','SG000','C6_H1']:
   k=r+('-early-1' if met=='C6_H1' else '-main-1')
   h=ev['verified'][k]['sha256'][met+'.npz'];f=pr/k/(met+'.npz')
   c.ck(f,h);files.append(f)
 f=np.load(rt/'frequencies_hz.npy')
 np.testing.assert_array_equal(f,np.load(stat/'frequencies_hz.npy'))
 assert len(f)==257 and np.all(np.diff(f)==df)
 g=rt0/'.remote-verification-sparse/.git'
 b=(g/'HEAD').read_text().strip().split()[1]
 out=meta();out.update({k:m[k] for k in ['repo','branch','governance','role','upstream','dirty']})
 out.update(question='F6-RT-R13-C6-Coverage',run=sys.argv[2],thread=os.environ['CODEX_THREAD_ID'],rt_branch=b,rt_commit=(g/b).read_text().strip(),methods=arms,routes=D,tests='Prior locked R13 B & C2 e, posterior P3, times, seed scores; RT sweep archived s to 1e-12, timestamps, pose, joins, finite windows, analytic hits, matched seed/timeline; no tuning.',
 contract='Same measured R2 motion, IMU, wheel, still flags, EKF code, M5, seeds 10..29, post-RF scoring all prior times including rejection, 1.96 and 2D 5.991, equal drives. C6 retains continuous R and numerical noise curves (PRIMARY k_s=7.309, k_r=6.98), Q, gates, leg-A mask. Real_SG0 is the archived matched SG replay. C0 uses 26 stations, stepped R, k_r=1. Main RT_Full_C6 uses archived F6 first path s and first leading tap time * c, M5 simulation sweep coefficients, elevation range bias fitted on those stationary RT taps. RT_as_is uses all measured PRIMARY calibration unchanged. RT_s_only uses measured range and simulated s with simulated M5. LoS uses RT Full tables, identical diagnostic with reflections off. RT_SG0 uses simultaneous noiseless analytical template instead of DW hardware, same v7 guide at zero slip and its own RT sweep M5, no bench correction. RT no injected noise. No HW equivalence or independent integrity claim.',
 hashes={str(f):sha(f) for f in sorted(set(files))})
 assert not tag.exists()
 write(tag,out);print('PIN',len(out['hashes']),out['rt_commit'],out['run'])
def check():
 m=read(tag)
 assert m['code']==sha(Path(__file__)) and m['thread']==os.environ['CODEX_THREAD_ID']
 for f,h in m['hashes'].items():c.ck(Path(f),h)
 return m
def pulse_sg(H,fp):
 # Sample the exact complex Hann pulse at the DW tap interval, relative to leading edge.
 z=np.arange(64)-16;freq=(np.arange(257)-128)*df;wn=np.hanning(257)
 kernel=np.exp(2j*np.pi*freq[:,None]*z[None,:]*v.TS_NS*1e-9)
 shifted=H*wn[None,None,:]*np.exp(2j*np.pi*freq[None,None,:]*fp[:,None,None]*T)
 seg=shifted@kernel
 wave=(wn*np.exp(-2j*np.pi*freq*2*v.TS_NS*1e-9))@kernel
 wave[(z< -4)|(z>=14)]=0;wave/=np.linalg.norm(wave[v.T3_SLICE])
 G=np.fft.fftshift(np.fft.fft(wave));idx=np.where(abs(G)>=.25*abs(G).max())[0]
 assert np.all(np.diff(idx)==1)
 L=len(idx)//3
 tpl=dict(L=64,pre=16,k_rel=idx-32,pb_idx=idx,h_idx=np.arange(len(idx)-L)[:,None]+np.arange(L+1)[None,:],tpl_bins=np.stack([wave,wave]),G_bins_pb=np.stack([G[idx],G[idx]]),rx_centers=np.array([0.,1.]))
 n=len(fp);valid=np.tile([True,True,False],(n,1));a=np.zeros((n,3,64),complex);a[:,:2]=seg
 flat=a.reshape(-1,64);pw=(abs(a[:,:,v.T3_SLICE])**2).sum(-1)
 v6,ec,t,pl,Y,g,diag=v.batched_mp_cfar_and_poles(flat,np.zeros(3*n),np.zeros(3*n),tpl,valid.ravel())
 np.testing.assert_allclose(v6,ec,equal_nan=True)
 sg,info=v.apply_strong_port_guided_los_transfer(ec.reshape(n,3),t.reshape(n,3),pl,Y,g,tpl,10*np.log10(np.maximum(pw,1e-26)),np.zeros(n),valid,np.zeros(n),0.)
 assert np.isfinite(sg[:,:2]).all() and np.all(sg[:,:2].sum(1)>0)
 return (sg[:,1]-sg[:,0])/sg[:,:2].sum(1),dict(mp=diag,guided=int(info['n_txns_guided']),num=n,bins=len(idx))
def extract(path,ids):
 res={};audit={}
 for ch in V:
  stop()
  h0=np.load(path/('H_'+ch+'.npy'),mmap_mode='r')
  assert h0.shape[1:]==(257,2,2)
  H=h0[ids,:,:,0].transpose(0,2,1);n=len(ids);assert np.isfinite(H).all()
  cir=np.fft.ifft(H*np.hanning(257),n=1028,axis=2)*1028
  m=abs(cir);strong=np.argmax(m.max(2),1);best=m[np.arange(n),strong,:]
  fp=np.argmax(best>=0.30*best.max(1,keepdims=True),1)
  power=m[np.arange(n),:,fp]**2
  assert np.all((fp>=1)&(fp<100)) and np.all(power.sum(1)>0)
  res['fp_'+ch]=fp;res['range_'+ch]=light*fp*T
  res['s_'+ch]=(power[:,1]-power[:,0])/power.sum(1)
  if ch=='full':
   res['s_sg'],audit=pulse_sg(H,fp)
 return pd.DataFrame(res),audit
def calibrate():
 m=check();out=here/'cal';out.mkdir()
 log=meta();f=c.csv(ss/'MATCHED_MEASURED_SIM_FEATURES.csv')
 pd.testing.assert_frame_equal(f,c.csv(c.stage/'eq5/station_sweep_points.csv'))
 poses=c.csv(ss/'POSES.csv');q=f.merge(poses,left_on=['station','rf_dir'],right_on=['attempt','rf_dir'],validate='one_to_one')
 assert len(q)==899 and q.station.nunique()==26 and np.array_equal(q.psi_deg,q.yaw_deg)
 x,det=extract(ss,q.pose_id.to_numpy(int));log['pulse']=det
 log['max_s_diff']=c.diff(x.s_full,q.s_sim,1e-12)
 t=pd.concat([q[['station','rf_dir','psi_deg','pose_id','dx_m','s_sim']],x],axis=1)
 t.to_csv(out/'sweep.csv',index=False)
 pf,eq,src=v.load_eq5_fitter(c.stage/'eq5/eq5_code.zip');assert src=='upstream_archive_exact'
 ftab=c.csv(c.stage/'eq5/station_fits.csv').query("source=='sim'").set_index('station')
 rows=[]
 for sta,g in t.groupby('station'):
  fit=ftab.loc[sta];assert len(g)==fit.n_points
  rec=dict(station=sta,r_med=g.range_full.median(),n=len(g))
  for col in ['full','sg']:
   val=g['s_'+col].to_numpy();psi=g.psi_deg.to_numpy()
   if col=='full':
    b,amp,deg=fit.eq5_s0,fit.eq5_eta,fit.eq5_psi0_deg
   else:
    _,ph=v.free_fit(np.radians(psi),val)
    y=pf(psi,val,np.degrees(ph));assert y.success
    b,amp,deg=eq(y.x);b,amp,deg=round(float(b),4),round(float(amp),4),round(float(deg),3)
   rec['e0_'+col]=b;rec['ea_'+col]=amp*np.cos(2*np.radians(deg));rec['eb_'+col]=amp*np.sin(2*np.radians(deg))
   rms=np.mean((val-b-amp*np.cos(2*np.deg2rad(psi-deg)))**2)**.5
   if col=='full':assert abs(rms-fit.eq5_rms)<.0003
   rec['rms_'+col]=rms
  rows.append(rec)
 pd.DataFrame(rows).to_csv(out/'tables.csv',index=False)
 log.update(finished=c.stamp(),table=sha(out/'tables.csv'),sweep=sha(out/'sweep.csv'),lock=sha(tag))
 write(out/'checked.json',log);print(log)

if __name__=='__main__':
 if sys.argv[1]=='init':contract()
 if sys.argv[1]=='cal':calibrate()

