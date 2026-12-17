from study_rt import *
from scipy.stats import norm
def collect():
 m=check();reg=read(here/'finish.json')
 assert reg['ok'] and len(reg['processes'])==2
 dest.mkdir(exist_ok=True)
 ev={};rows=[];frames=[];qrows=[];curve=[]
 ctl=c.csv(ref/'by_drive.csv')
 for r in D:
  out=here/(r+'-rt-1');j=read(out/'ok.json');ev[r]=j
  assert j['lock']==sha(tag) and j['runner']==sha(here/'replay.py') and j['run']==m['run']
  jobs=[t for t in reg['processes'] if t['id']==j['resource']];assert len(jobs)==1
  t=jobs[0];assert t['state']=='exited' and t['exit_code']==0 and t['ref_count']==0 and t['job']['state']==t['actual_process']['state']==t['actual_supervisor']['state']=='absent'
  for k,h in j['files'].items():c.ck(out/k,h)
  df=c.csv(out/'per_seed.csv')
  obs=c.csv(out/'observations.csv').query('eval==True')
  assert (df.run==r).all() and len(df)==220 and not df.duplicated(['method','seed']).any()
  assert np.isfinite(df.select_dtypes('number')).all().all() and set(j['checks'])==set(df.method)==set(arms)
  assert j['out_of_range']==0 and j['sim']['mp']['n_ok']==2*j['n'] and j['sim']['guided']==j['n']
  frames.append(df)
  for k in arms:
   chk=j['checks'][k]
   g=df[df.method==k].sort_values('seed')
   assert list(g.seed)==list(range(10,30))
   f=np.load(out/(k+'.npz'),allow_pickle=False)
   e=f['e'];P=f['P3'];ts=f['t'];h=np.rad2deg(e[:,:,2]);sd=np.rad2deg(np.sqrt(P[:,:,2,2]));z=h/sd
   assert e.shape==(j['n_eval'],20,3) and np.isfinite(P).all() and np.isfinite(e).all()
   c.diff(ts,obs.t_mono_s,1e-9)
   x,y,_=e.transpose(2,0,1);a,b,d=P[:,:,0,0],P[:,:,0,1],P[:,:,1,1]
   hits=(h*h<=(1.96**2)*sd*sd);ell=((d*x*x-2*b*x*y+a*y*y)<=-2*np.log(.05)*(a*d-b*b))
   np.testing.assert_array_equal(hits.sum(0),g.yaw_hits)
   np.testing.assert_array_equal(ell.sum(0),g.xy_hits)
   for nm,sc in [('head_rmse_deg',np.sqrt((h*h).mean(0))),('xy_rmse_cm',100*np.sqrt((x*x+y*y).mean(0))),('yaw_halfwidth_mean_deg',np.mean(sd*1.96,axis=0))]:c.diff(sc,g[nm],1e-10)
   if chk['ref']:
    assert all(chk[x]==0 for x in ['scores_max','error_max','cov_max'])
    refrow=ctl[(ctl.run==r)&(ctl.method==chk['ref'])].iloc[0]
    assert refrow.yaw_hits==hits.sum() and refrow.xy_hits==ell.sum()
   rec=dict(run=r,method=k,n=len(ts),nseeds=20,n_total=hits.size,yaw_hits=int(hits.sum()),yaw_pct=100*hits.mean(),xy_hits=int(ell.sum()),xy_pct=100*ell.mean(),pose_pct=g.pose_cov95_pct.mean(),yaw_half_deg=1.96*sd.mean(),rmse_deg=g.head_rmse_deg.median(),rmse_cm=g.xy_rmse_cm.median(),nees3_median=g.nees3.median(),z_rms=np.sqrt(np.mean(z*z)),yaw_low_seed_pct=g.yaw_cov95_pct.min(),yaw_high_seed_pct=g.yaw_cov95_pct.max(),xy_area_m2=g.xy_area_mean_m2.mean(),yaw_signed_deg=h.mean(),yaw_z95=np.quantile(abs(z),.95))
   rows.append(rec)
   for i in range(4):
    sel=((ts-ts[0])/(ts[-1]-ts[0])*4).astype(int).clip(max=3)==i
    qrows.append(dict(run=r,method=k,quarter=i+1,t0=ts[sel][0]-ts[0],t1=ts[sel][-1]-ts[0],n=int(sel.sum()),yaw_pct=100*hits[sel].mean(),xy_pct=100*ell[sel].mean(),mean_yaw_error_deg=h[sel].mean(),yaw_half_deg=1.96*sd[sel].mean(),yaw_rmse_deg=np.median(np.mean(h[sel]**2,axis=0)**.5)))
   for prc in [50,68.27,80,90,95,99]:
    z0=1.96 if prc==95 else norm.ppf(.5+prc*.005)
    curve.append(dict(run=r,method=k,nominal_pct=prc,zcrit=z0,empirical_pct=100*(abs(z)<=z0).mean()))
 by=pd.DataFrame(rows);z=pd.concat(frames,ignore_index=True)
 cols=['yaw_pct','xy_pct','pose_pct','yaw_half_deg','rmse_deg','rmse_cm','nees3_median','xy_area_m2']
 summ=by.groupby('method',sort=False)[cols].mean().reset_index()
 for col in ['yaw_hits','xy_hits','n_total']:summ[col]=by.groupby('method',sort=False)[col].sum().values
 summ['pooled_yaw_pct']=100*summ.yaw_hits/summ.n_total
 summ['avg_yaw_abs_gap_pp']=by.yaw_pct.sub(95).abs().groupby(by.method,sort=False).mean().values
 assert len(summ)==11 and summ.n_total.eq(73820).all()
 data={'by_drive':by,'summary':summ,'per_seed':z,'by_quarter':pd.DataFrame(qrows),'calibration':pd.DataFrame(curve)}
 for k,f in data.items():
  assert np.isfinite(f.select_dtypes('number')).all().all()
  f.to_csv(dest/(k+'.csv'),index=False,encoding='utf-8-sig')
  pd.testing.assert_frame_equal(c.csv(dest/(k+'.csv')),f.reset_index(drop=True))
 print(summ[['method','yaw_pct','xy_pct','pose_pct','yaw_half_deg','rmse_deg','rmse_cm','pooled_yaw_pct']].round(4).to_string(index=False))
 print(data['by_quarter'].query("run=='B' and method in ['RT_Full_C6','Real_SG0','RT_SG0','Real_C6']").pivot(index='method',columns='quarter',values=['yaw_pct','mean_yaw_error_deg','yaw_half_deg']).round(2).to_string())
 log=meta();log.update(aggregate=sha(Path(__file__)),contract=m,calibration=read(here/'cal/checked.json'),drives=ev,manager=[{k:x[k] for k in ['id','state','exit_code','job','actual_process','actual_supervisor','ref_count']} for x in reg['processes']],crosscheck="Analytical yaw and xy hit counts, reference trace e/P3/t, RMSEs per seed, trial and sample completeness, no nonfinite reported metrics. Clock correlation unused and undefined: RT slip is identically zero.",hashes={k+'.csv':sha(dest/(k+'.csv')) for k in data},completed=c.stamp())
 write(dest/'checks.json',log)
if __name__=='__main__':collect()
