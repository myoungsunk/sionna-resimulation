"""Local geometry using a frozen relative path, sensitivity to constant gyro/range bias.
No absolute prior. Shape is taken from the reference for offline design diagnostics.
"""
from shared import *
from scipy.spatial.distance import cdist
from scipy.linalg import solve_triangular
from scipy.special import ndtr
def whitening(t,r,pos,F):
 if not len(t):return np.empty((0,0))
 du=cdist(pos[:,:2],pos[:,:2]);dp=np.abs(deg(wrap(pos[:,2,None]-pos[:,2])))
 rk=np.abs(np.subtract.outer(np.arange(len(t)),np.arange(len(t))))
 R=F['w']*np.exp(-du/F['Lx']-dp/F['Lpsi']-rk/F['tau'])
 np.fill_diagonal(R,1.)
 return np.linalg.cholesky(R)*np.sqrt(r[:,None])
def white(L,z):
 if not len(L):return z
 return solve_triangular(L,z,lower=True,check_finite=False)
def info(A):
 # Parameters: common rotation, translation x and y, gyro bias (rad/s), range bias (m)
 # scale gyro column to represent a 0.03 deg/s perturbation, other scales below
 W=A*np.array([rad(3),.1,.1,rad(.03),.1])
 s=np.linalg.svd(W,compute_uv=False)
 rank=lambda f:int((s>(s[0]*f if len(s) else 0)).sum())
 b=A[:,0];D=W[:,1:]
 r=b-D@np.linalg.lstsq(D,b,rcond=1e-10)[0]
 return rank(1e-6),rank(1e-4),rank(1e-8),b@b,r@r
def run(n):
 U,X,T,ids,t,k,u,v,p=splitlog(n)
 origin=U[0,0];end=U[-1,0]; q=np.where(np.isfinite(X[:,2])&(X[:,0]<=end))[0]
 tr=X[q,0];ur,vr,pr=ref(T,tr)
 a,b,ps=ref(T,U[:,0]);dt=np.diff(U[:,0])
 psi=np.r_[0,np.cumsum(.5*(U[:-1,2]+U[1:,2])*dt)]
 ym=np.r_[0,.5*(psi[1:]+psi[:-1])]
 ox=np.cumsum(U[:,1]*np.cos(ym));oy=np.cumsum(U[:,1]*np.sin(ym))
 def od(t):return np.stack([np.interp(t,U[:,0],v) for v in (ox,oy,psi)],axis=1)
 os,orr=od(t),od(tr)
 # Drift sensitivity: dR(-b_g * elapsed) dp / db_g = (dy, -dx) * elapsed.
 # Integrate on the reference polyline, then map to the two observation clocks.
 tt=T[:,0]; Tm=(tt[1:]+tt[:-1])*.5-origin
 ax=np.r_[0,np.cumsum(Tm*np.diff(T[:,2]))]
 ay=np.r_[0,-np.cumsum(Tm*np.diff(T[:,1]))]
 def db(ttt,t0,x,y):
  return (np.interp(ttt,tt,ax)-np.interp(t0,tt,ax)-(t0-origin)*(y-np.interp(t0,tt,T[:,2])+AY),
   np.interp(ttt,tt,ay)-np.interp(t0,tt,ay)+(t0-origin)*(x-np.interp(t0,tt,T[:,1])+AX))
 sr=var(ur,vr,'r');ss=var(u,v)
 L2=ur**2+vr**2+H**2;rf=1/np.sqrt(L2)+2*c.C22['b1']*H**2/L2**2
 den={};checks=[];response={};deltas={};err={};full=[];wins=[];scores=[];lags=[]
 for m in ['C','D','E']:
  s,hu,hp=model(u,p,m);g=hp-v*hu;response[m]=g,hu,hp
  err[m]=X[ids,1]-s
  h=1e-6
  f=lambda d:model(u*np.cos(d)-v*np.sin(d),p+d,m)[0]
  diff=(f(h)-f(-h))/(2*h)
  valid=np.min(abs(u[:,None]-KNOT),axis=1)>1e-5
  dif=abs(diff-g)[valid];assert dif.max()<1e-6
  errpi=abs(model(u,p+np.pi,m)[0]-s).max();assert errpi<1e-12
  checks.append([n,m,len(t),valid.sum(),dif.max(),errpi,np.max(abs(f(np.pi)-s)),np.sqrt(np.mean(hp**2)),np.sqrt(np.mean((v*hu)**2)),np.sqrt(np.mean(g**2))])
  ds=np.array([f(rad(sgn*angle))-s for angle in [3,5,10,20,180] for sgn in [-1,1]]).T
  deltas[m]=ds
  assert np.max(np.abs(g-(hp+hu*(-v))))<1e-12
  for lag in [1,2,5,10,20,50,100]:
   e=err[m]
   pp=c.FS['w']*np.exp(-np.hypot(*(os[lag:,:2]-os[:-lag,:2]).T)/c.FS['Lx']-abs(deg(wrap(os[lag:,2]-os[:-lag,2])))/c.FS['Lpsi']-lag/c.FS['tau'])
   lags.append([n,m,lag,np.median(t[lag:]-t[:-lag]),np.corrcoef(e[lag:],e[:-lag])[0,1],pp.mean()])
 for sec in [0,5,10,30,60]:
  for j,ix in ([(0,slice(None))] if sec==0 else blocks(t,origin,end,sec)):
   t0=origin+j*sec
   ir=slice(*np.searchsorted(tr,[t0,t0+sec])) if sec else slice(None)
   xr,yr=ur[ir],vr[ir];xs,ys=u[ix],v[ix]
   dx,dy=db(t[ix],t0,xs,ys); ex,ey=db(tr[ir],t0,xr,yr)
   r0=rf[ir]
   A=np.stack([np.zeros_like(xr),r0*xr,r0*yr,r0*(xr*ex+yr*ey),np.ones_like(xr)],1)
   if sec:
    LS=whitening(t[ix],ss[ix],os[ix],c.FS); LR=whitening(tr[ir],sr[ir],orr[ir],c.FR)
    WA=white(LR,A)
   else:WA=A/np.sqrt(sr[ir,None])
   R=info(WA)
   rec=lambda m,ar,iid,fix:[n,sec,j,m,len(t[ix]),len(xr),*ar,iid,fix]
   if not sec:full.append(rec('B',R,0,0))
   else:wins.append(rec('B',R,0,0))
   for m in ['C','D','E']:
    g,hx,hp=[x[ix] for x in response[m]]
    S=np.stack([g,hx,np.zeros_like(g),hx*dx-hp*(t[ix]-t0),np.zeros_like(g)],axis=1)
    iid=(g*g/ss[ix]).sum()
    if not sec:
     full.append(rec(m,info(np.vstack([WA,S/np.sqrt(ss[ix,None])])),iid,iid/c.SW_S))
     continue
    ws=white(LS,S)
    ans=info(np.vstack([WA,ws]))
    wins.append(rec(m,ans,iid,iid/c.SW_S))
    if m=='E':
     speed=np.sum(abs(U[(U[:,0]>=t0)&(U[:,0]<t0+sec),1]))/sec
     z=(U[:,0]>=t0)&(U[:,0]<t0+sec)
     motion.append([n,sec,j,deg(np.mean(abs(U[z,2]))),speed,np.mean(np.abs(hp)),np.mean(np.abs(ys*hx)),np.sqrt(np.mean(err[m][ix]**2)),np.mean(err[m][ix]),np.mean(ss[ix]),np.mean(np.abs(u[ix])>2)])
    if sec in [5,10,30,60]:
     V=deltas[m][ix];z0=err[m][ix];Vo=white(LS,V);zo=white(LS,z0)
     for tag,wd,we in [('equal',V,z0),('corr',Vo,zo)]:
      norm=(wd*wd).sum(0);margin=norm-2*we@wd
      good=(margin>1e-9)+.5*(abs(margin)<=1e-9)
      for l,dd in enumerate([3,5,10,20,180]):
       qx=slice(2*l,2*l+2)
       scores.append([n,sec,j,m,dd,tag,good[qx].mean(),ndtr(.5*np.sqrt(norm[qx])).mean() if tag=='corr' else np.nan,margin[qx].mean(),norm[qx].mean()])
 print(n,'geometry verified',flush=True)
 rr=[checks,full,wins,lags,scores,motion.copy()];motion.clear()
 return rr
motion=[]
if __name__=='__main__':
 y=parallel(run)
 cols='drive seconds block model ns nr rank6 rank4 rank8 Jrot Jeff Jiid Jkappa'
 for i,(f,c0) in enumerate([('s1_check','drive model n tested max_abs_deriv_err fixed_pi_max joint_pi_max hp_rms vhx_rms g_rms'),('s1_full',cols),('s3_windows',cols),('s5_lags','drive model lag elapsed_s observed modeled'),('s4_joint','drive seconds block model deg weight hit gaussian_p margin distance2'),('s5_motion','drive seconds block omega_deg speed_mps abs_hp abs_vhu rms_resid bias V far_fraction')]):
  df=pd.DataFrame([r for a in y for r in a[i]],columns=c0.split())
  write(df,f)
  if i==1:print(df.groupby('model').rank6.value_counts())
  if i==2:print(df.groupby(['seconds','model'])[['rank6','Jrot','Jeff','Jiid','Jkappa']].median().round(2))
