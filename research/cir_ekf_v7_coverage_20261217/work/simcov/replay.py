from study_rt import *
def go(r,folder):
 m=check();assert m['run']==os.environ['MANAGED_PROCESS_RUN_ID']
 assert r in D and os.environ['OPENBLAS_NUM_THREADS']=='1'
 assert sha(Path(__file__))==sys.argv[3]
 out=here/folder;out.mkdir()
 log=meta();log.update(run=m['run'],resource=os.environ['MANAGED_PROCESS_ID'],route=r,checks={},runner=sha(Path(__file__)),lock=sha(tag))
 write(out/'started.json',log)
 cal=here/'cal';a=read(cal/'checked.json');c.ck(tag,a['lock']);c.ck(cal/'tables.csv',a['table'])
 c.preflight()
 rs,u,tr,b,t0,t1=c.setup(r,out);c.U=u;c.truth=tr
 tab=c.table(r,7,rs,b)
 model0,rss,s0,_=tab['PRIMARY'];modelsg,rsg,sg,_=tab['SG000']
 kernel,rec=c.make_kernel(rs,out)
 c.ck(out/'kernel.py',read(ref/'checks.json')['verified'][r+'-main-1']['sha256']['kernel.py'])
 q=c.csv(rt/r/'RF_MEASUREMENTS.csv');n=len(q);assert n==len(b)=={'B':2700,'C2':1407}[r]
 assert not q.txn.duplicated().any() and np.array_equal(q.pose_id,np.arange(n))
 for k in ['txn','pair_leg']:np.testing.assert_array_equal(q[k],b[k])
 log['t_max_s']=c.diff(q.t_mono_s,b.t,1e-9)
 log['x_max_m']=c.diff(q.x_map_m,np.interp(b.t,tr.t,tr.x)+2.0477,1e-8)
 log['y_max_m']=c.diff(q.y_map_m,np.interp(b.t,tr.t,tr.y)+.0057,1e-8)
 log['yaw_max_rad']=c.diff(np.angle(np.exp(1j*(np.interp(b.t,tr.t,tr.yaw)-np.deg2rad(q.yaw_deg)))),0,1e-8)
 log.update(start=t0,end=t1,n=n,rrr=rs.RR['elev'].tolist(),rss=rss.tolist(),dyf=v.DYF.tolist())
 ptab=c.csv(cal/'tables.csv').set_index('station').loc[model0.station]
 r0=b.range_direct_m.to_numpy();assert not np.isfinite(r0[b.pair_leg!='A']).any()
 masks=np.isfinite(s0);maskr=np.isfinite(r0)
 np.testing.assert_array_equal(masks,np.isfinite(sg))
 df=c.csv(ref/'per_seed.csv')
 def model(col,rt_range):
  s=model0.copy(deep=True)
  for k in ['e0','ea','eb']:s[k]=ptab[k+'_'+col].to_numpy()
  if rt_range:s['r_med']=ptab.r_med.to_numpy()
  return s
 R=[]
 def trial(name,tbl,pol,rng,reference=None,Q=rss,c0=False,H='H2'):
  stop()
  assert np.array_equal(np.isfinite(rng),maskr) and np.array_equal(np.isfinite(pol),masks) and np.nanmax(abs(pol))<=1
  if not c0:tbl=v.merge_26_to_22_stations(tbl)
  assert len(tbl)==(26 if c0 else 22)
  model4=rs.Model4(tbl,'M5','elev')
  per,ex,_,(tt,h,xy,ne)=kernel(U=u,X=b.assign(s=pol,range_direct_m=rng),Tr=tr,model=model4,arm=H,t0=t0,t1=t1,rss=Q,rrr=(1. if c0 else 6.98)*rs.RR['elev'],dyf=v.DYF,variant='A',kappa_s=7.309,zupt=True,s_far_off=False,cont_r=not c0)
  assert list(per.seed)==list(range(10,30))
  stats,asym,err=c.metrics(rec['e'],rec['P'],tt,h,xy,ne)
  assert np.isfinite(stats.to_numpy()).all()
  if not R:
   log['timeline']=hashlib.sha256(tt.tobytes()).hexdigest()
   assert log['timeline']==read(pr/(r+'-main-1')/'receipt.json')['timeline']
   take=np.searchsorted(b.t.values,tt)
   np.testing.assert_array_equal(tt,b.t.values[take])
   assert (q.icp_pose_status.iloc[take]=='INTERPOLATED').all()
   assert len(tt)=={'B':2316,'C2':1375}[r]
   log.update(n_eval=len(tt),n_range=int(maskr[take].sum()),n_pol=int(masks[take].sum()))
  assert hashlib.sha256(tt.tobytes()).hexdigest()==log['timeline']
  check=dict(asym=asym,NEES_check=err,range_elev_coeff=model4.c.tolist(),ref=reference,rss=Q.tolist(),nis_r=ex['nis_r'],nis_s=ex['nis_s'] if H=='H2' else None,reject_s=ex['rej_s'] if H=='H2' else None)
  if reference:
   prev=pr/(r+('-early-1' if reference=='C6_H1' else '-main-1'))/(reference+'.npz')
   with np.load(prev,allow_pickle=False) as z:
    np.testing.assert_array_equal(z['t'],tt)
    check.update(error_max=c.diff(rec['e'],z['e'],1e-10),cov_max=c.diff(rec['P'],z['P3'],1e-10))
   f=df[df.run.eq(r)&df.method.eq(reference)].sort_values('seed')
   cols=c.seedcols+['yaw_hits','xy_hits','pose_hits']
   check['scores_max']=c.diff(stats[cols].values,f[cols].values,1e-8)
  np.savez(out/(name+'.npz'),t=tt,e=rec['e'],P3=rec['P'])
  log['checks'][name]=check
  R.append(stats.assign(run=r,method=name))
  print(r,name,len(tt),round(stats.yaw_cov95_pct.mean(),3),round(stats.xy_cov95_pct.mean(),3),round(stats.head_rmse_deg.median(),3),round(stats.xy_rmse_cm.median(),3),flush=True)
 trial('Real_C6',model0,s0,r0,'C6_PRIMARY')
 trial('Real_SG0',modelsg,sg,r0,'SG000',rsg)
 trial('Real_C0',model0,s0,r0,'C0_PRIMARY',c0=True)
 trial('Real_r_only',model0,s0,r0,'C6_H1',H='H1')
 z,diag=extract(rt/r,q.pose_id.to_numpy(int));log['sim']=diag
 assert np.isfinite(z.to_numpy()).all()
 af=maskr & ((z.range_full.to_numpy()<=.5)|(z.range_full.to_numpy()>=15.))
 log['out_of_range']=int(af.sum())
 w=pd.concat([q[['txn','t_mono_s','pair_leg','pose_id','icp_pose_status']],z],axis=1)
 w['s_meas']=s0;w['s_meas_sg']=sg;w['r_meas_m']=r0;w['mask_s']=masks;w['mask_r']=maskr
 w['eval']=np.isin(b.t.values,np.load(out/'Real_C6.npz')['t'])
 w.to_csv(out/'observations.csv',index=False)
 raw=np.where(masks,z.s_full,np.nan);rg=np.where(maskr,z.range_full,np.nan)
 trial('RT_as_is',model0,raw,rg)
 trial('RT_s_only',model('full',False),raw,r0)
 trial('RT_Full_C0',model('full',True),raw,rg,c0=True)
 trial('RT_Full_C6',model('full',True),raw,rg)
 trial('RT_LoS_C6',model('full',True),np.where(masks,z.s_LoS,np.nan),np.where(maskr,z.range_LoS,np.nan))
 trial('RT_SG0',model('sg',True),np.where(masks,z.s_sg,np.nan),rg)
 trial('RT_r_only',model('full',True),raw,rg,H='H1')
 f=pd.concat(R,ignore_index=True)
 assert set(f.method)==set(arms) and len(f)==20*len(arms)
 f.to_csv(out/'per_seed.csv',index=False)
 log.update(completed=c.stamp(),elapsed=time.time()-log['time'],files={p.name:sha(p) for p in out.iterdir() if p.is_file()})
 write(out/'ok.json',log);print('DONE',folder,flush=True)
if __name__=='__main__':go(sys.argv[1],sys.argv[2])

