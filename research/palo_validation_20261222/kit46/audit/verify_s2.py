"""Independent PALO Stage 2 checks. Usage: python verify_s2.py ROOT MEAS_EPOCH_CSV_GZ [ROT_TAR] [LOOP_TAR]
ROOT is the path to the repository's research/palo_validation_20261222.
MEAS_EPOCH_CSV_GZ is awpl_rotation_info_20261221/results/meas_drive_epochs.csv.gz.
Reads the published arrays without the analysis scripts. Does not synthesize RF fields or re-run RT.
Requirements: numpy, pandas. Do not use python -O (assertions must be on)."""
import sys, hashlib, tarfile, json, io
from pathlib import Path
import numpy as np, pandas as pd
if not __debug__:raise RuntimeError("Assertions required")
s2=Path(sys.argv[1])/'stage2'; L=s2/'loop_rt'; O=s2/'post'/'out'
h=lambda raw:hashlib.sha256(raw).hexdigest()
sha=lambda p: {s.split()[1].strip('*').split('/')[-1]:s.split()[0] for s in p.read_text().splitlines() if s.strip()}
E=pd.read_csv(sys.argv[2]); a=pd.read_csv(L/'trace'/'LOOP_POSES.csv'); b=pd.read_csv(L/'trace_rot'/'ROT_POSES.csv')
assert len(a)==4724 and a.trace_file.nunique()==4723 and len(b)==946
assert np.array_equal(b.source_pose_idx,np.repeat(np.arange(0,4724,10),2)) and np.allclose(b.delta_deg,np.tile([.5,-.5],473))
z=lambda df: (df.x_map_m.values-5.3586)+1j*(df.y_map_m.values-.0156)
ang=np.radians(b.delta_deg.values)
assert abs(z(a)[b.source_pose_idx]*np.exp(1j*ang)-z(b)).max()<1e-12
assert abs(a.yaw_rad.values[b.source_pose_idx]+ang-b.yaw_rad.values).max()<1e-12
print('Pose and paired rotation check:',len(a),len(b))
for d,pose,n in [('trace_rot',b,946),('trace',a,4723)]:
 folder=L/d; HS=sha(folder/'SERVER_SHA256SUMS'); assert len(HS)==n and set(HS)==set(pose.trace_file)
 if (folder/'LOCAL_SHA256SUMS').exists(): assert sha(folder/'LOCAL_SHA256SUMS')==HS
 fn=next((Path(f) for f in sys.argv[3:] if Path(f).name=='loop_'+d+'.tar'),None)
 if fn is None:print('Tar contents not checked:',d);continue
 assert h(fn.read_bytes())==sha(L/'TAR_SHA256SUMS')[fn.name]
 lim=[]; ndup=[]; wdup=[]
 with tarfile.open(fn) as t:
  names=[i.name for i in t.getmembers() if i.isfile() and i.name.endswith('.npz')]
  assert len(names)==n and set(names)=={d+'/'+f for f in HS}
  for p in pose.drop_duplicates('trace_file').itertuples():
   k=d+'/'+p.trace_file; data=t.extractfile(k).read()
   assert h(data)==HS[p.trace_file] and h(data)==json.load(t.extractfile(k[:-4]+'.json'))['sha256']
   with np.load(io.BytesIO(data),allow_pickle=False) as Z:
    ev,ob,tau,pr,J=[Z[j] for j in ('interactions','objects','tau','present','jones')]
    los=(ev==0).all(1);assert los.sum()==1 and pr[:,los].all() and np.isfinite(J).all() and str(Z['status']).lower()=='ok'
    lim.append(abs(299792458*tau[los][0]-np.linalg.norm([p.x_map_m-5.3586,p.y_map_m-.0156,p.z_m-1.8])))
    pairs=np.argwhere(np.tril(np.abs(np.subtract.outer(tau,tau))<1e-12,-1))
    dup={i for i,j in pairs if (pr[:,i]&pr[:,j]).any() and np.array_equal(ev[i],ev[j]) and np.array_equal(ob[i][ev[i]!=0],ob[j][ev[j]!=0])}
    ndup.append(len(dup));wdup.append(sum(np.count_nonzero(ev[k])==1 for k in dup))
 assert max(lim)<1e-6
 print(d, 'verified tar and inner SHA:',len(lim),'max LoS distance error (m)',max(lim),'positions with duplicates',sum(bool(x) for x in ndup),'single-bounce',sum(bool(x) for x in wdup))
 if d=='trace_rot':
  with np.load(O/'rot'/'obs.npz') as ar: assert np.array_equal(ar['n_dup'],ndup) and np.array_equal(ar['n_dup1'],wdup)

def read_obs(n):
 f=O/n/'obs.npz'
 assert h(f.read_bytes()) == next(line.split()[0] for line in (O/'sha256_outputs.txt').read_text().splitlines() if line.endswith(f'out/{n}/obs.npz'))
 z=dict(np.load(f,allow_pickle=False))
 assert np.array_equal(z['tags'],[0,17.5,20,22.5,25,27.5,45,-17.5,-20,-22.5,-25,-27.5,-45])
 for k in ('PA','PB','s','s_p','s_m','s_mod','h_mod','q_mod'):assert np.isfinite(z[k]).all(),k
 assert (z['PA']>0).all() and (z['PB']>0).all() and not np.count_nonzero(z['fail'])
 np.testing.assert_allclose(z['s'],(z['PB']-z['PA'])/(z['PB']+z['PA']),atol=1e-12)
 assert (z['tap']>0).all() and (z['tap']<1028).all()
 print('Observed array',n,z['s'].shape,'SHA256 + power identity OK')
 return z
zz={n:read_obs(n) for n in ('bz','loop','rot')}
assert np.array_equal(zz['loop']['trace_file'],a.trace_file)
rms=lambda u:np.sqrt(np.mean(np.square(u),axis=0))
comp=lambda x,y:np.testing.assert_allclose(x,y,rtol=6e-6,atol=2e-7)
for src in ('rt1','meastraj'):
 P=pd.read_csv(O/('p0_'+src+'.csv.gz'))
 print('P0',src,'relative H max',P[['relH_full','relH_LoS']].max().max())
 for name,g in P.groupby('run'):
  print('P0',name,'s RMS',rms((g.s_full-g.s_full_saved).dropna().values))
  if src=='rt1':
   comp(zz['bz']['s'][g.index,0,1],g.s_full)
   comp(zz['bz']['s'][g.index,0,0],g.s_LoS)
   P0=P.copy()

var=[('direct','na')]+[(p,d) for p in ('first','total') for d in ('dup_kept','dup1_removed','dup_removed')]
m=pd.read_csv(O/'all'/'metrics.csv')
assert len(m)==273 and not m.duplicated(['route','tag_deg','proc','dup']).any()
vals=[]
for nm,rt,pk,st in [('B','B','bz',23847.392755777),('Zigzag','C2','bz',26003.986794037002),('Loop',None,'loop',0)]:
 z=zz[pk]; tags=z['tags']; e=E[E.route.eq(nm)]
 if pk=='bz':
  f=P0[P0.run==rt];ind=f.index
  diff=np.abs(e.t.values[:,None]-(f.t_mono_s.values-st)[None,:])
  ok=diff.min(1)<.006;assert (~ok).sum()==int(rt=='B')
  e=e.iloc[ok]; rows=ind[diff.argmin(1)[ok]]
 else: rows=ind=np.arange(len(e))
 assert len(np.unique(rows))==len(rows)
 R=e.R.values[:,None];q=z['q_mod'][rows];s=z['s'];sm=z['s_mod']
 pull=lambda v:np.rad2deg(np.sum(q*v/R,axis=0)/np.sum(q*q/R,axis=0))
 t=pd.read_csv(O/pk/'p1b.csv').query('route==@nm').set_index('tag_deg').loc[tags]
 r=rms(s[ind,:,0]-sm[ind]);u=rms(s[rows,:,0]-sm[rows])
 comp(t.rms_all,r);comp(t.rms_analysis,u)
 passed=(r<=1.5*r[0])&(u<=1.5*u[0]);assert np.array_equal(t.PASS,passed)
 print(nm,'included',len(rows),'P1b fail',tags[~passed],'max ratios (full, analysis)',(r/r[0]).max(),(u/u[0]).max())
 tab=pd.read_csv(O/pk/'diag_decomposition.csv').query('route==@nm').set_index('tag_deg').loc[tags]
 d=z['Pdir_tot'][ind]
 wide=(d[:,:,1]-d[:,:,0])/d.sum(-1)
 comp(tab.rms_direct_total_vs_model,rms(wide-sm[ind]))
 proc_pull=pull(s[rows,:,0]-sm[rows]);mp_pull=pull(s[rows,:,3]-s[rows,:,0])
 comp(tab.pull_processing,proc_pull);comp(tab.pull_multipath_dup_removed,mp_pull)
 for v,(p,d) in enumerate(var):
  t=m.query('route==@nm and proc==@p and dup==@d').set_index('tag_deg').loc[tags]
  assert (t.n==len(rows)).all() and (t.n_fail==0).all()
  err=s[rows,:,v]-sm[rows];yy=pull(err)
  comp(t.rms_e,rms(err));comp(t.pull_deg,yy);comp(t.Jdir_mean,(q*q/R).mean(0))
  A,B=[z[k][rows,:,v] for k in ('PA','PB')]
  dropped=100*((A<.1*A[:,[0]])|(B<.1*B[:,[0]])).mean(0)
  comp(t.drop10_either_pct,dropped)
  if v==3:
   for i,tag in enumerate(tags):
    vals.append(dict(route=nm,tag_deg=tag,pass_p1b=passed[i],n=len(rows),pull_deg=yy[i],processing_deg=proc_pull[i],multipath_deg=mp_pull[i],port_drop_10dB_either_pct=dropped[i]))
   print(nm,'FP -22.5 / +22.5 / +45°',np.round(np.stack([yy,proc_pull,mp_pull,dropped])[:,[9,3,6]],4))
print('All 273 processed rows checked incl. residual RMS, projected pull, direct J mean and either-port drop')
pd.DataFrame(vals).to_csv('s2_checked.csv',index=False)
X=zz['loop']; Z=zz['rot']
src=b.source_pose_idx.values[::2]
qr=(Z['s'][::2]-Z['s'][1::2])/np.deg2rad(1)
qa=(X['s_p'][src]-X['s_m'][src])/np.deg2rad(1)+(X['q_mod'][src]-X['h_mod'][src])[:,:,None]
tab=pd.read_csv(O/'rot'/'metric4.csv').fillna({'dup':'na'})
assert len(tab)==91
for v,(p,d) in enumerate(var):
 t=tab.query('proc==@p and dup==@d').set_index('tag_deg').loc[Z['tags']]
 ratio=100*rms(qr[:,:,v]-qa[:,:,v])/rms(qr[:,:,v])
 comp(t.rel_rms_pct,ratio); assert np.array_equal(t.insufficient,ratio>20)
 print('metric4',p,d,'min/max %',round(ratio.min(),4),round(ratio.max(),4),'insufficient',sum(ratio>20))
print('Checks complete. No raw scene tracing, packet detection, or FFD synthesis was run.')
