"""95% empirical posterior coverage on the archived R2 trajectory replays."""
from pathlib import Path
import sys,os,shutil,tempfile,inspect
here=Path(__file__).resolve().parent
alp=here.parent/'alpha7'
sys.path.insert(0,str(alp))
from study import *
import replay6
from scipy.stats import chi2,norm
od=w.parent/'outputs'; dest=od/'CIR_coverage95'
files={'alpha':od/'CIR_v7_alpha/EKF_per_seed.csv','polar':od/'c6_polarization_b_c2_20261215/per_seed.csv','cont':next((od/'ekf_v3_continuity_out').glob('01*.csv')),'c0':next((od/'cir_v6_out').glob('01*.json')),'v5':next((od/'cir_v5_out').glob('05*.csv')),'v5r':next((od/'r30_blind_v5_out').glob('04*.csv')),'v6':next((od/'cir_v6_out').glob('05*.csv')),'k5':next((od/'CIR_v5_kappa').glob('02*.csv')),'k30':od/'R30_kappa_s/04_C6_per_seed.csv','v4seed':next((od/'ekf_v3_continuity_out').glob('02*.csv')),'recal':w/'ekf_refs/ekf_recal_summary.csv'}
recal=repo/'research/awpl_rxlevel_recal_mw_20261213/out'
R5=alp/'R5-1'
cfg=[(26,False,1.),(22,False,1.),(26,True,1.),(22,True,1.),(26,False,6.98),(22,False,6.98),(22,True,6.98)]
crit=[1.96,float(chi2.ppf(.95,2)),float(chi2.ppf(.95,3))]
seedcols=['head_rmse_deg','xy_rmse_cm','nees3','last60_rmse_deg']
def paths(r,ver):
 if ver==7:return [R5/'models.csv',R5/'zones.csv',alp/(r+'-1')/f'rf_txn_{r}_v7.csv']
 if ver==6:base=prev/'cal-2';obs=prev/(r+'-ex-1')/f'rf_txn_{r}_v6.csv'
 if ver==5:base=v5/'extract-1' if r in routes[:2] else old/'frozen';obs=replay6.oldtx(r)
 if ver==4:base=od/'cir_v4_B';obs=(base if r=='B' else w/'v4/ekf_input')/f'rf_txn_{r}_v4.csv'
 return [base/('station_model_v%d.csv'%ver),base/('zone_table_v%d.csv'%ver),obs]
def init():
 m=read(alp/'contract.json')
 def git(*args):return subprocess.check_output(['git','-C',str(repo),*args],text=True).strip()
 assert git('rev-parse','HEAD')==m['upstream'] and git('branch','--show-current')==m['branch'] and not git('status','--porcelain','--untracked-files=no')
 for n,h in m['governance'].items():ck(Path.home()/'.codex/research-governance'/n,h)
 ck(alp/'study.py',m['study']);ck(a/'replay_lock.json',m['prereq'])
 for n,h in read(a/'manifest.json')['code'].items():ck(a/n,h)
 ck(prev/'replay6.py',read(a/'replay_lock.json')['adapt'])
 ck(v5/'manifest.json',m['prior_stage']);ck(old/'lock.json',m['prior_lock']);ck(old/'mapping.json',lock['mapping'])
 for n,h in read(v5/'manifest.json')['inputs'].items():
  if n.startswith('stage/'):ck(root/n,h)
 for n,h in lock['inputs'].items():
  if n.startswith('r30/'):ck(raw/n[4:],h)
 earlier=read(od/'CIR_v7_alpha/verification.json')
 ck(files['alpha'],earlier['files']['EKF_per_seed.csv'])
 for ff in [R5]+[alp/(r+'-1') for r in routes]:
  ck(ff/'receipt.json',earlier['evidence'][ff.name]);verify(ff)
 inputs=set(files.values())|{alp/'contract.json',old/'lock.json',a/'supplied7.py',prev/'replay6.py',v5/'manifest.json',w/'cont/ekf_v3_model_continuity_test.py'}
 for r in routes:
  for ver in ([4,5,6,7] if r in routes[:2] else [5,6,7]):inputs.update(paths(r,ver))
  if r in routes[:2]:inputs.add(recal/f'rf_txn_{r}_recal.csv')
  else:ck(old/(nick[r]+'_map.csv'),lock['runs'][r]['ref_sha256'])
 meta={k:m[k] for k in ('repo','branch','governance','r30_raw_commit','cir_commit','upstream','dirty','role')}
 meta.update(question='CIR-R2-M5-95-coverage',run=sys.argv[2],thread=os.environ['CODEX_THREAD_ID'],started=stamp(),versions=[sys.version,np.__version__,pd.__version__,scipy.__version__],code=sha(Path(__file__)),source_lock={str(f.relative_to(w.parent)):sha(f) for f in sorted(inputs)},routes=routes,configs=cfg,cutoffs=crit,contract='Fixed archived R2/M5 data, seeds 10..29, v7 build_cont_ekf. After the original measurement loop at every evaluated transaction, preserve e and the posterior 3x3 state block for x y yaw. |wrapped yaw error|/sqrt(P_psi)<=1.96, analogous x/y; correlated xy (2 dof), joint pose (3 dof). Use same evaluation instants as prior RMSE, including absent s or rejected updates. Main estimate is frame hit fraction pooled over 20 equal-length seeds per drive, then arithmetic mean of drives. Also seed medians and sample-pooled metrics. Keep sharpness and exact counts. Controls: original RMSE and NEES per seed for repeated methods (1e-8), previous rounded controls as available. Structural C0..C6 are factorial arms, not dated releases. No retuning, holdout or safety claim. Prior R30 reference limits apply. H0/H1 and historical CURRENT separated when available.')
 assert not (here/'lock.json').exists()
 save(here/'lock.json',meta);print('LOCK',len(inputs),crit)
def make_kernel(rs,out):
 src=rs.src
 oldline='out.append(dict(t=tt,ex=e[:,0],ey=e[:,1],eh=e[:,2],nees=nees,rb=St[:,4].copy()))'
 assert src.count(oldline)==1
 src=src.replace(oldline,oldline.replace('dict(t=','dict(cov3=P[:,:3,:3].copy(),t='))
 # No edits to the state, Jacobians, noise lookup, gating or sampling loop.
 src=src.replace('    per=pd.DataFrame(dict(seed=SEEDS,','    capture(out)\n    per=pd.DataFrame(dict(seed=SEEDS,')
 assert src.count('capture(out)')==1
 class Proxy:pass
 proxy=Proxy();proxy.src=src;proxy.run_ekf5f=rs.run_ekf5f
 builder=inspect.getsource(v.build_cont_ekf).replace('    exec(compile(src_mod,','    emit(src_mod)\n    exec(compile(src_mod,')
 def emit(s):
  assert s.count('_rrr_eval(St[:,0])')==1
  (out/'kernel.py').write_bytes(s.encode())
 ns=dict(vars(v),emit=emit);exec(builder,ns)
 kernel=ns['build_cont_ekf'](proxy)
 rec={}
 def capture(out):
  rec['P']=np.array([i['cov3'] for i in out]);rec['e']=np.stack([[i[name] for i in out] for name in ['ex','ey','eh']],axis=-1)
 kernel.__globals__['capture']=capture
 return kernel,rec
def metrics(e,P,tt,h,xy,ne):
 assert P.shape==(*e.shape,3) and h.shape==e.shape[:2] and np.isfinite(e).all() and np.isfinite(P).all()
 assert abs(e[:,:,2]).max()<=np.pi+1e-12 and len(tt)==len(h) and (np.diff(tt)>0).all()
 diff(np.rad2deg(e[:,:,2]),h);diff(np.linalg.norm(e[:,:,:2],axis=-1),xy)
 asym=float(abs(P-P.swapaxes(-1,-2)).max());assert asym<1e-10
 L=np.linalg.cholesky(P);y=np.linalg.solve(L,e[...,None])[...,0]
 q=np.cumsum(y**2,axis=-1)
 np.testing.assert_allclose(q[:,:,2],ne,rtol=1e-8,atol=1e-9)
 sig=np.sqrt(np.diagonal(P,axis1=-2,axis2=-1));assert np.all(sig>0)
 z=e/sig
 met=pd.DataFrame({'seed':np.arange(10,30),'n':len(tt),'head_rmse_deg':np.sqrt(np.mean(h*h,axis=0)),'xy_rmse_cm':100*np.sqrt(np.mean(xy*xy,axis=0)),'nees3':ne.mean(axis=0),'last60_rmse_deg':np.sqrt(np.mean(h[tt>tt[-1]-60]**2,axis=0)),'yaw_halfwidth_mean_deg':np.rad2deg(sig[:,:,2]).mean(0)*1.96,'yaw_absz_p95':np.percentile(abs(z[:,:,2]),95,axis=0),'yaw_z_rms':np.sqrt(np.mean(z[:,:,2]**2,axis=0)),'yaw_z_mean':z[:,:,2].mean(0),'xy_area_mean_m2':(np.pi*crit[1]*L[:,:,0,0]*L[:,:,1,1]).mean(0)})
 for i,n in enumerate(['x','y','yaw','xy','pose']):
  hits=(abs(z[:,:,i])<=1.96) if i<3 else (q[:,:,i-2]<=crit[i-2])
  met[n+'_hits']=hits.sum(axis=0)
  met[n+'_cov95_pct']=100*hits.mean(axis=0)
 np.testing.assert_array_equal(met.yaw_hits,(abs(h)<=1.96*np.rad2deg(sig[:,:,2])).sum(0))
 met['yaw_exact975_hits']=(abs(z[:,:,2])<=norm.ppf(.975)).sum(axis=0)
 return met,asym,float(abs(q[:,:,2]-ne).max())
def preflight():
 sig=np.array([2.,1.,np.deg2rad(3.)]);P=np.diag(sig**2);P[0,1]=P[1,0]=1
 P=np.broadcast_to(P,(3,20,3,3))
 e=np.zeros((3,20,3));e[:,:,2]=np.deg2rad(np.array([0,5.87,5.89]))[:,None]
 e[1,:,:2]=[4,2];e[2,:,:2]=[4,-2]
 xy=np.linalg.norm(e[:,:,:2],axis=-1)
 ne=(e[:,:,2]/sig[2])**2+np.array([0,16/3,16])[:,None]
 z,_,_=metrics(e,P,np.arange(3),np.rad2deg(e[:,:,2]),xy,ne)
 assert z.yaw_hits.eq(2).all() and z.xy_hits.eq(2).all() and z.pose_hits.eq(1).all()
def setup(r,out):
 temp=out/'tmp';temp.mkdir()
 for f in (stage/'work').glob('*.pkl'):shutil.copyfile(f,temp/f.name)
 (temp/'out').mkdir()
 os.environ.update(BC2_ROOT=str(stage/'inputs'),BC2_WORK=str(temp),WORK=str(temp),SR_ROOT=str(stage/'short_inputs'),SR_WORK=str(temp),EQ5_DATA=str(stage/'eq5'))
 os.environ.pop('TRUTH_DELTA',None)
 sys.path[:0]=[str(stage/'code'),str(stage/'code/rs')]
 import common_rs as rs
 from ekf_v2 import GATE,SEEDS
 assert GATE==10.83 and list(SEEDS)==list(range(10,30))
 replay6.adapt(rs,r);rs.use_run(nick[r])
 u,tr,b=rs.load_run(nick[r])
 t0=float(dict(rs.bases(nick[r],b,tr))['R2']);t1=min(float(b.t.max()),float(tr.t.max()))
 return rs,u,tr,b,t0,t1
def table(r,ver,rs,b):
 mod,z,obs=paths(r,ver)
 read_tab=pd.read_csv if ver==4 else csv
 st=read_tab(mod).set_index(['calibration','station'])
 zone=read_tab(z).query("model=='M5'").set_index(['calibration','zone']).sort_index()
 tx=pd.read_csv(obs);tx=tx[tx.ok.eq(True)].copy()
 mm=list(st.index.get_level_values(0).unique())
 mat=tx[['s_'+m for m in mm]].to_numpy(float)
 replay6.check_timeline(r,U,truth,b,mat,tx)
 data={}
 for i,m in enumerate(mm):
  s=rs.ST.copy(deep=True)
  s[v.COEFFICIENTS]=st.loc[m].loc[s.station,v.COEFFICIENTS].to_numpy(float)
  zz=zone.loc[m].loc[list(v.ZONES)]
  rss=zz.loso_s_rms.to_numpy(float)**2+zz.sigma_p.to_numpy(float)**2
  data[m]=(s,rss,mat[:,i],float(zz.kappa_s_sweep.iloc[0]))
 return data
def launch(r,group,tag):
 global U,truth
 m=read(here/'lock.json')
 assert m['run']==os.environ['MANAGED_PROCESS_RUN_ID'] and m['thread']==os.environ['MANAGED_PROCESS_THREAD_ID'] and r in routes
 ck(Path(__file__),m['code'])
 preflight()
 out=here/tag;out.mkdir()
 log=dict(resource=os.environ['MANAGED_PROCESS_ID'],run=m['run'],route=r,group=group,started=stamp(),time=time.time(),manifest=sha(here/'lock.json'),cmd=sys.argv,threads=1,code=m['code'],checks={})
 save(out/'receipt.json',log)
 rs,U,truth,b,t0,t1=setup(r,out)
 kernel,rec=make_kernel(rs,out)
 base=table(r,7,rs,b)
 pri=base['PRIMARY'];first=[];allrows=[]
 def ref(n,**cols):
  tab=csv(files[n]);sel=(tab.run==r)&(tab.basis=='R2')
  if 'model' in tab:sel&=tab.model=='M5'
  for col,val in cols.items():sel&=tab[col]==val
  return tab[sel]
 def trial(label,pol,refrows=None,*,config=6,arm='H2',rss0=None,kap=7.309,scope='per_seed',policy='matched'):
  stopcheck()
  s,rss,obs,_=pol;n,cont,kr=cfg[config]
  mat=v.merge_26_to_22_stations(s) if n==22 else s
  if rss0 is not None:rss=rss0
  per,_,_,(tt,h,xy,ne)=kernel(U=U,X=b.assign(s=obs),Tr=truth,model=rs.Model4(mat,'M5','elev'),arm=arm,t0=t0,t1=t1,rss=rss,rrr=kr*rs.RR['elev'],dyf=v.DYF,variant='A',kappa_s=kap,zupt=True,s_far_off=False,cont_r=cont)
  assert list(per.seed)==list(range(10,30))
  if not first:
   first.append(tt.copy());log['timeline']=hashlib.sha256(tt.tobytes()).hexdigest()
   assert log['timeline']==read(alp/(r+'-ekf-1')/'receipt.json')['timeline_sha256']
  else:np.testing.assert_array_equal(tt,first[0])
  stats,asym,er=metrics(rec['e'],rec['P'],tt,h,xy,ne)
  diff(stats.head_rmse_deg,per.head_rmse);diff(stats.xy_rmse_cm,per.xy_rmse*100)
  cmp=None
  if scope=='per_seed':
   assert len(refrows)==20 and set(refrows.seed)==set(range(10,30)),(label,len(refrows))
   cmp=diff(stats[seedcols].values,refrows.sort_values('seed')[seedcols].values,1e-8)
  elif scope=='summary':
   assert len(refrows)==1
   cmp=diff(stats[seedcols].median().values,refrows[['head_rmse_med_deg','xy_rmse_med_cm','nees3_med','last60_rmse_med_deg']].iloc[0].to_numpy(float),1e-8)
  elif scope=='recal':
   assert len(refrows)==1
   cmp=diff(stats[seedcols].median().values,refrows[seedcols].iloc[0].to_numpy(float),1e-8)
  elif scope=='rounded':
   vals=stats[seedcols[:3]].median().to_numpy()
   assert all(round(z,d)==ex for z,d,ex in zip(vals,[4,2,2],refrows,strict=True)),(r,vals,refrows)
   cmp=float(max(abs(vals-refrows)))
  else:assert scope=='new'
  log['checks'][label]=dict(scope=scope,metric_max=cmp,asym=asym,NEES_abs_max=er)
  np.savez(out/(label+'.npz'),t=tt,e=rec['e'],P3=rec['P'])
  stats=stats.assign(run=r,method=label,config='C'+str(config),arm=arm,kappa_s=kap,kappa_r=kr,stations=n,continuous_R=cont,variance=policy,baseline_check=scope)
  allrows.append(stats)
  print(r,label,len(tt),round(stats.yaw_cov95_pct.mean(),3),round(stats.xy_cov95_pct.mean(),3),cmp,flush=True)
 # Reproduce the unmodified experiment's primary control before any comparison.
 trial('C6_PRIMARY',pri,ref('alpha',method='PRIMARY',regime='C6_matched'))
 if group=='main':
  for i in range(6):
   if r in routes[:2]:
    prevtab=ref('cont',method='PRIMARY',arm='H2',segment='full')
    trial('C%d_PRIMARY'%i,pri,prevtab[prevtab.config.str.startswith('C%d_'%i)],config=i,scope='summary')
   elif i==0:
    rep=read(files['c0'])
    def find(node):
     if isinstance(node,dict):
      if 'c0_controls' in node:return node['c0_controls']
      for val in node.values():
       s=find(val)
       if s is not None:return s
    vals=find(rep)[r]
    trial('C0_PRIMARY',pri,[vals['C0_PRIMARY_head_med_deg'],vals['C0_PRIMARY_xy_med_cm'],vals['C0_PRIMARY_nees3']],config=0,scope='rounded')
   else:trial('C%d_PRIMARY'%i,pri,config=i,scope='new')
  for met in methods[1:]:
   trial(met,base[met],ref('alpha',method=met,regime='C6_matched'))
  for met in methods[1:]:
   trial(met+'_fixed',base[met],ref('alpha',method=met,regime='C7_fixed'),rss0=pri[1],policy='fixed')
 elif group=='early':
  assert r in routes[:2]
  tx=pd.read_csv(recal/f'rf_txn_{r}_recal.csv');tx=tx[tx.ok.eq(True)];np.testing.assert_array_equal(tx.txn,b.txn)
  cur=(rs.ST.copy(deep=True),rs.ZS['M5'],tx.s_CURRENT.to_numpy(float),None)
  trial('C0_CURRENT',cur,ref('recal',arm='H2',calibration='CURRENT',segment='full'),config=0,scope='recal')
  for arm in ['H0','H1','H2']:
   trial('C6_CURRENT' if arm=='H2' else 'C6_'+arm,cur,ref('polar',arm=arm,calibration='CURRENT'),arm=arm)
  v4=table(r,4,rs,b)
  for mm in list(v4)[1:]:
   for i in [0,6]:
    tab=ref('v4seed',method=mm,arm='H2')
    trial('C%d_v4_'%i+mm,v4[mm],tab[tab.config.str.startswith('C%d_'%i)],config=i)
 else:
  assert group in ('v5','v6')
  ver=int(group[-1]);data=table(r,ver,rs,b)
  refn='v5r' if ver==5 and r in mapping else group
  for mm in data:
   if mm!='PRIMARY':
    for reg in ['C6_matched','C7_fixed']:
     trial(group+'_'+mm+('_fixed' if reg=='C7_fixed' else ''),data[mm],ref(refn,method=mm,regime=reg),rss0=data['PRIMARY'][1] if reg=='C7_fixed' else None,policy='fixed' if reg=='C7_fixed' else 'matched')
   if ver==5:
    kref=ref('k30',method=mm,arm='C6_R5') if r in mapping else ref('k5',method=mm)
    trial('k5_'+mm,data[mm],kref,kap=data[mm][3],policy='R5_kappa')
   else:
    ratio=7.309*(data[mm][3]/data['PRIMARY'][3])
    trial('k6_'+mm,data[mm],ref('v6',method=mm,regime='C6_kratio'),kap=ratio,policy='ratio_kappa')
 df=pd.concat(allrows,ignore_index=True)
 assert len(df)==20*len(log['checks']) and not df.duplicated(['method','seed']).any()
 df.to_csv(out/'metrics.csv',index=False)
 log.update(n=len(df),start_time=t0,end_time=t1)
 end(out,log)
if __name__=='__main__':
 if sys.argv[1]=='init':preflight();init()
 else:launch(*sys.argv[1:])

