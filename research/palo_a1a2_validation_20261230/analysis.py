"""Frozen R5 station table. A1 and A2 are external spatial test points in the same corridor."""
import pandas as pd,numpy as np
from pathlib import Path
def save(t,n):
 t.to_csv(n+'.csv',index=False,float_format='%.10g',encoding='utf-8-sig')
def wrap(x):return (x+90.)%180.-90.
def rms(x):return np.sqrt(np.mean(np.square(x)))
def axes(a,b):return .5*np.rad2deg(np.arctan2(b,a))
def design(p):
 q=np.deg2rad(np.asarray(p)*2)
 return np.column_stack((np.ones(len(q)),np.cos(q),np.sin(q)))
def out(y,c):return (design(y)*c).sum(axis=1)
r5=pd.read_csv('input/stations_22.csv')
x=r5.dx.values;cf=r5[['c0','a','b']].values
mu=cf.mean(axis=0)
chi0=axes(*mu[1:])
eta0=np.linalg.norm(mu[1:])
theta=np.unwrap(np.arctan2(cf[:,2],cf[:,1]))
def interp(u):
 return np.column_stack([np.interp(u,x,v) for v in cf.T])
def dprime(u):
 t=np.interp(u,x,theta);return np.column_stack([np.full_like(t,mu[0]),eta0*np.cos(t),eta0*np.sin(t)])
def rotation(k,phi):
 a,b=k[:,1],k[:,2];t=np.deg2rad(2*phi)
 return np.column_stack([k[:,0],a*np.cos(t)-b*np.sin(t),a*np.sin(t)+b*np.cos(t)])
def models(u,v):
 r=np.hypot(u,v);ft=np.rad2deg(np.arctan2(v,u))
 w=.5*(interp(r)+interp(-r))
 return dict(D=np.broadcast_to(mu,(len(r),3)),Dprime=dprime(u),E=interp(u),W=w,R=rotation(w,ft),signed_r=interp(np.sign(u)*r))
def fit(d,val='s',heading='psi'):
 y=d[val].to_numpy()
 B=design(d[heading])
 c,a,b=np.linalg.lstsq(B,y,rcond=None)[0]
 err=y-B@np.array([c,a,b])
 return dict(offset=c,amp=np.hypot(a,b),chi=axes(a,b),fit_rmse=rms(err),fit_r2=1-np.sum(err**2)/np.sum((y-y.mean())**2),cond=np.linalg.cond(B))
def stats(y,pred,group):
 e=y-pred;v=(e**2).groupby(group).mean()
 return dict(n=len(y),stations=len(v),rmse=rms(e),station_rmse=np.sqrt(v.mean()),mae=abs(e).mean(),r2=1-(e**2).sum()/((y-y.mean())**2).sum(),P95=abs(e).quantile(.95))
def prep():
 a=pd.read_csv('attempts.csv');s=a[a.route_ok==1].copy().sort_values(['lane','no'])
 assert len(s)==35 and s.station.is_unique and s.flat_y.notna().all()
 s['x_used']=np.where(abs(s.back-s.front)>.10,np.where(s.n_back>s.n_front,s.back,s.front),s.x)
 s['u']=s.x_used-5.3586;s['v']=s.flat_y-.0156;s['r']=np.hypot(s.u,s.v)
 s['phi']=np.rad2deg(np.arctan2(s.v,s.u))
 p=pd.read_csv('headings.csv').merge(s[['run','station','lane','no','u','v','r','phi','h','slope_deg','raw_y','x','flat_y']])
 rr=pd.read_csv('transactions.csv.gz').merge(p[['run','slot','final_request','station','lane','angle','rf_status']])
 assert (rr.request==rr.final_request).all()
 assert not rr.duplicated(['run','slot','session','txn']).any()
 z=rr[rr.valid==1].copy()
 q=z.groupby(['run','slot']).agg(n=('s','size'),seqs=('seq','nunique'),s=('s','mean'),sd=('s','std'),s_mw=('s_mw','mean'),n_aba=('seq',lambda a:(a=='ABA').sum())).reset_index()
 p=p.merge(q,how='left');p.n=p.n.fillna(0).astype(int)
 p['primary']=(p.n>=10)&(p.seqs==2)&p.rf_status.isin(['COMPLETE','PARTIAL'])&p.heading_src.isin(['ANCHOR','LIDAR'])
 p['complete_only']=p.primary&(p.rf_status=='COMPLETE')
 p['usable']=(p.n>0)&np.isfinite(p.psi)
 for col in ['usable','primary','complete_only']:s[col]=s.run.map(p.groupby('run')[col].sum())
 s['n_txn']=s.run.map(p[p.primary].groupby('run').n.sum())
 s['missing_deg']=s.run.map(p[~p.usable].groupby('run').angle.agg(lambda q:' '.join(map(str,sorted(q%360)))))
 s['excluded_deg']=s.run.map(p[~p.primary].groupby('run').angle.agg(lambda q:' '.join(map(str,sorted(q%360)))))
 assert len(p)==1260 and p.groupby('station').angle.nunique().min()==36
 p['psi_refit']=p.psi-p.slope_deg
 return p,s,rr
def assess(p,s,mode,mask,val='s',heading='psi',geo='base'):
 f=p[mask].copy();u=f.u.values;v=f.v.values
 if geo=='raw':u=f.x.values-5.3586;v=f.raw_y.values-.0156
 if geo=='nominal':v=np.where(f.lane=='A1',.3,-.3)-.0156
 if geo=='orig_x':u=f.x.values-5.3586
 md=models(u,v)
 for name,k in md.items():f[name]=out(f[heading],k)
 rec=[]
 for subset,sel in [('all',np.ones(len(f),bool)),('A1',f.lane=='A1'),('A2',f.lane=='A2'),('pair11',f.no<=11),('r_ge_05',f.r>=.5),('r_ge_1',f.r>=1),('inside_u',(f.u>=x.min())&(f.u<=x.max())),('r_in_both',(f.r>=.5)&(f.r<=x.max())),('near',f.r<.8),('mid',(f.r>=.8)&(f.r<2)),('far',f.r>=2)]:
  g=f[sel]
  for name in md:rec.append(dict(mode=mode,subset=subset,model=name,**stats(g[val],g[name],g.station)))
 ss=[]
 for station,d in f.groupby('station'):
  q=dict(station=station,n=len(d),**fit(d,val,heading))
  for name in md:q['rmse_'+name]=rms(d[val]-d[name])
  q['chi_u']=axes(*interp([d.u.iloc[0]])[0,1:])
  q['chi_Dprime']=axes(*dprime([d.u.iloc[0]])[0,1:])
  q['phase_err']=wrap(q['chi']-q['chi_Dprime'])
  q['phase_err_D']=wrap(q['chi']-chi0)
  ss.append(q)
 st=s.merge(pd.DataFrame(ss))
 pairs=[]
 for n,g in st[st.no<=11].groupby('no'):
  l=g[g.lane=='A1'].iloc[0];r=g[g.lane=='A2'].iloc[0]
  da=(l.phi-r.phi+180)%360-180; dc=wrap(l.chi-r.chi)
  dr=l.r-r.r
  pairs.append(dict(mode=mode,no=n,dr=dr,du=l.u-r.u,r_avg=(l.r+r.r)/2,d_phi=da,chi1=l.chi,chi2=r.chi,d_chi=dc,axis_ratio=dc/da,err_W=dc,err_R=wrap(dc-da),fit1=l.fit_r2,fit2=r.fit_r2,amp1=l.amp,amp2=r.amp))
 return pd.DataFrame(rec),st,pd.DataFrame(pairs),f
def main():
 p,s,rr=prep()
 rec=[];pairs=[]
 for mode,mask,y,h,geo in [('main',p.primary,'s','psi','base'),('all_valid',p.usable,'s','psi','base'),('complete',p.complete_only,'s','psi','base'),('refit_yaw',p.primary,'s','psi_refit','base'),('nominal_y',p.primary,'s','psi','nominal'),('raw_walls',p.primary,'s','psi','raw'),('original_x',p.primary,'s','psi','orig_x'),('mw_repeat',p.primary,'s_mw','psi','base')]:
  t,st,pr,f=assess(p,s,mode,mask,y,h,geo)
  if mode=='main':
   save(st,'stations');save(p,'all_headings');save(f,'frozen_predictions')
   print(st.groupby('lane').agg(y_median=('flat_y','median'),y_min=('flat_y','min'),y_max=('flat_y','max'),N=('primary','sum'),any_RF=('usable','sum'),n_txn=('n_txn','sum')))
   print(st[['station','primary','usable','chi','amp','fit_r2','chi_Dprime','phase_err','rmse_D','rmse_Dprime','rmse_E']].round(3).to_string(index=False))
   print(pr[['no','dr','d_phi','chi1','chi2','d_chi','axis_ratio','err_R']].round(3).to_string(index=False))
  rec.append(t)
  if geo=='base':pairs.append(pr)
 df=pd.concat(rec,ignore_index=True);save(df,'metrics');save(pd.concat(pairs,ignore_index=True),'pairs')
 print(df[df['mode']=='main'].pivot(index='subset',columns='model',values='rmse').round(4))
if __name__=='__main__':main()
