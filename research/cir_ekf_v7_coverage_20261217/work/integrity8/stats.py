"""Posterior diagnostics. Samples are time x seed, not independent trials."""
from pathlib import Path
import numpy as np
from scipy.stats import norm,chi2
levels=np.array([50.,68.27,80.,90.,95.,99.])
def crit(df):
 if df==1:
  z=norm.ppf(.5+levels/200);z[4]=1.96
  return z*z
 return chi2.ppf(levels/100,df)
def episodes(t,out,limit=None):
 # continuous observed runs, unilateral singletons have zero elapsed span
 if limit is None:limit=1.5*np.median(np.diff(t))
 js,ii=np.nonzero(out.T)
 if not len(ii):return np.zeros((0,3),dtype=int)
 cut=(np.diff(ii)!=1)|(np.diff(js)!=0)|(np.diff(t[ii])>limit)
 start=np.r_[True,cut];stop=np.r_[cut,True]
 return np.column_stack((js[start],ii[start],ii[stop]))
def winkler(ab,w):return 2*w+40*np.maximum(ab-w,0.)
def test():
 np.testing.assert_array_equal(episodes(np.array([0.,.3,.6,.9,1.5,1.8,2.1]),np.array([[1,1,0,1,1,1,1],[0,0,1,0,0,0,1]]).T),[[0,0,1],[0,3,3],[0,4,6],[1,2,2],[1,6,6]])
 assert len(episodes(np.arange(4),np.zeros((4,3),bool)))==0
 np.testing.assert_allclose(winkler(np.array([1,2,3]),np.array([2,2,2])),[4,4,44])
 np.testing.assert_allclose(crit(2),-2*np.log1p(-levels/100))
 np.testing.assert_allclose([crit(1)[4],crit(2)[4],crit(3)[4]],[3.8416,5.99146455,7.81472790])
 u=np.array([0,np.pi/2])
 e=np.array([[[1,2,0]],[[1,2,0]]],float)
 P=np.broadcast_to(np.diag([4,1,1]),(2,1,3,3))
 np.testing.assert_allclose(project(e,P,u,True)[0].ravel(),[2,-1])
 np.testing.assert_allclose(project(e,P,u,True)[1].ravel(),[1,2])
 a=np.arange(40.).reshape(20,2)
 np.testing.assert_allclose(acf_valid(np.arange(20),a,1),1.)
def project(e,P,yaw,lat):
 u=np.stack([np.cos(yaw),np.sin(yaw)],-1)
 if lat:u=np.stack([-u[:,1],u[:,0]],-1)
 return np.einsum('ti,tsi->ts',u,e[:,:,:2]),np.sqrt(np.einsum('ti,tsij,tj->ts',u,P[:,:,:2,:2],u))
def acf_valid(t,z,k):
 gaps=np.r_[0,np.cumsum(np.diff(t)>1.5*np.median(np.diff(t)))]
 good=gaps[k:]==gaps[:-k]
 a=z[k:][good];b=z[:-k][good]
 assert len(a)>3
 a=a-a.mean(0);b=b-b.mean(0)
 return np.sum(a*b,0)/np.sqrt(np.sum(a*a,0)*np.sum(b*b,0))
def analyze(t,e,P,diag,labels):
 shape=e.shape[:2];K=shape[1]
 assert K==20 and shape[0]==len(t) and np.all(np.diff(t)>0)
 assert np.isfinite(e).all() and np.isfinite(P).all()
 sdict={'seed':np.arange(10,10+K)}
 dr=dict(labels,n=len(t),seeds=K,seed_epochs=e.shape[0]*K,duration_s=t[-1]-t[0],gap_count=np.sum(np.diff(t)>np.median(np.diff(t))*1.5))
 cal=[];events=[];innov=[]
 sig=np.sqrt(np.diagonal(P,axis1=-2,axis2=-1))
 L=np.linalg.cholesky(P);a=np.linalg.solve(L,e[...,None])[...,0]
 q=np.cumsum(a*a,-1)
 yaw=diag['yaw_ref']
 raw={}
 for i,(k,unit,sc) in enumerate([('x','cm',100.),('y','cm',100.),('yaw','deg',180/np.pi)]):
  raw[k]=(e[:,:,i]*sc,sig[:,:,i]*sc,unit)
 for k,lat in [('lat',True),('long',False)]:
  v,ss=project(e,P,yaw,lat)
  raw[k]=(v*100,ss*100,'cm')
 np.testing.assert_allclose(raw['lat'][0]**2+raw['long'][0]**2,np.sum(e[:,:,:2]**2,axis=2)*1e4,rtol=1e-11,atol=1e-10)
 stats={k:(1,(v/s)**2) for k,(v,s,unit) in raw.items()}
 stats.update(xy=(2,q[:,:,1]),pose=(3,q[:,:,2]))
 for k,(df,v) in stats.items():
  def both(name,X,fun=np.mean):
   sdict[k+'_'+name]=fun(X,axis=0)
   dr[k+'_'+name]=fun(X)
  def seed_med(name,X):
   sdict[k+'_'+name]=X
   dr[k+'_'+name]=np.median(X)
  cutoff=crit(df)
  gaps=[]
  for p,b in zip(levels,cutoff):
   cov=(v<=b).mean()*100
   cal.append(dict(labels,axis=k,df=df,nominal_pct=p,actual_pct=cov,gap_pp=cov-p,abs_gap_pp=abs(cov-p),n=v.size,hits=int((v<=b).sum())))
   gaps.append(abs(cov-p))
  dr[k+'_cal6_pp']=np.mean(gaps)
  dr[k+'_maxgap6_pp']=max(gaps)
  both('nees',v)
  dr[k+'_nees_seed_median']=np.median(v.mean(0))
  dr[k+'_nees_abs_gap']=abs(dr[k+'_nees']-df)
  dr[k+'_nees_var']=v.var()
  dr[k+'_nees_p95']=np.percentile(v,95)
  both('cov95_pct',100.*(v<=cutoff[4]))
  dr[k+'_gap95_pp']=gaps[4]
  dr[k+'_cov95_worst_seed_pct']=sdict[k+'_cov95_pct'].min()
  both('outside95_n',v>cutoff[4],np.sum)
  rr=np.sqrt(v/cutoff[4])
  dr[k+'_ratio95_p99']=np.percentile(rr,99)
  both('ratio95_max',rr,np.max)
  if df==1:
   data,sd,unit=raw[k];w=1.96*sd
   both('width95_'+unit,2*w)
   both('bias_'+unit,data)
   both('z_mean',data/sd)
   dr[k+'_z_rms']=np.sqrt(v.mean())
   both('winkler_'+unit,winkler(abs(data),w))
   both('max_excess95_'+unit,np.maximum(abs(data)-w,0.),np.max)
   both('excess95_'+unit,np.maximum(abs(data)-w,0.))
   mag=np.abs(data)
  else:
   if k=='xy':
    both('area95_m2',np.pi*cutoff[4]*L[:,:,0,0]*L[:,:,1,1])
    mag=np.linalg.norm(e[:,:,:2],axis=-1)*100;unit='cm'
   else:
    both('volume95_m2_rad',4*np.pi/3*cutoff[4]**1.5*L[:,:,0,0]*L[:,:,1,1]*L[:,:,2,2])
   both('gaussian_nll',.5*(v+df*np.log(2*np.pi)+2*np.log(np.diagonal(L,axis1=2,axis2=3)[:,:,:df]).sum(2)))
  if k!='pose':
   seed_med('rmse_'+unit,np.sqrt(np.mean(mag**2,axis=0)))
   for p in (95,99):
    both('p%d_'%p+unit,mag,lambda x,axis=None:np.percentile(x,p,axis=axis))
   both('max_'+unit,mag,np.max)
  groups=episodes(t,v>cutoff[4])
  jj,ia,ib=groups.T
  spans=t[ib]-t[ia];lens=ib-ia+1
  longest=np.zeros(K);np.maximum.at(longest,jj,spans)
  nmax=np.zeros(K,int);np.maximum.at(nmax,jj,lens)
  seed_med('longest_s',longest)
  seed_med('longest_samples',nmax)
  seed_med('span_total_s',np.bincount(jj,weights=spans,minlength=K))
  seed_med('episodes',np.bincount(jj,minlength=K))
  dr[k+'_longest_worst_s']=longest.max()
  dr[k+'_episode_single_pct']=np.mean(lens==1)*100 if len(lens) else 0.
  assert lens.sum()==(v>cutoff[4]).sum()
  if k in ('yaw','xy','pose','lat'):
   gap_limit=1.5*np.median(np.diff(t))
   for j,i1,i2 in groups:
    events.append(dict(labels,axis=k,seed=10+j,first_index=i1,last_index=i2,start_s=t[i1]-t[0],end_s=t[i2]-t[0],span_s=t[i2]-t[i1],samples=i2-i1+1,max_ratio95=rr[i1:i2+1,j].max(),edge_or_gap=int(i1==0 or i2==len(t)-1 or t[i1]-t[i1-1]>gap_limit or t[i2+1]-t[i2]>gap_limit)))
 for stream in ('r','s'):
  k=stream
  tt=diag[k+'_t'];nu=diag[k+'_nu'];z=nu/np.sqrt(diag[k+'_S']);v=diag[k+'_nis']
  assert np.isfinite(z).all()
  dr[k+'_updates']=len(tt);dr[k+'_median_dt']=np.median(np.diff(tt))
  both('nis',v)
  dr[k+'_nis_abs_gap']=abs(v.mean()-1.)
  dr[k+'_nis_var']=v.var()
  both('nis_max',v,np.max)
  both('nis_p95',v,lambda x,axis=None:np.percentile(x,95,axis=axis))
  both('nis_cov95_pct',100.*(v<=chi2.ppf(.95,1)))
  both('reject_count',~diag[k+'_ok'],np.sum)
  both('reject_pct',100.*(~diag[k+'_ok']))
  both('innovation_mean',nu)
  both('innovation_mean_std',z)
  both('R_mean',diag[k+'_R'])
  both('S_mean',diag[k+'_S'])
  lags=[]
  for lag in range(1,11):
   rho=acf_valid(tt,z,lag);lags.append(rho)
   innov.append(dict(labels,stream=k,lag=lag,median_interval_s=np.median(np.diff(tt)),rho_mean=rho.mean(),rho_abs_mean=abs(rho).mean(),rho_min=rho.min(),rho_max=rho.max()))
  for suffix,vals in [('rho1',lags[0]),('abs_rho1',abs(lags[0])),('acf10_rms',np.sqrt(np.mean(np.array(lags)**2,axis=0)))]:
   sdict[k+'_'+suffix]=vals;dr[k+'_'+suffix]=np.mean(vals)
 return dr,sdict,cal,events,innov
if __name__=='__main__':test()
