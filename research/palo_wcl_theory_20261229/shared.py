from pathlib import Path
import sys,os
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here/'replay'))
from run_ae import conf,check_input,c,sc,kernj,KNOT,SEEDS,np,pd,root,GATE
from kern import AX,AY,VK,wrap
from calib import H
from concurrent.futures import ProcessPoolExecutor
from scipy.stats import spearmanr
tab=here/'tables'
rad=np.deg2rad
deg=np.rad2deg
def splitlog(drive):
 U,X,T=check_input(drive)
 ids=np.where((X[:,0]<=U[-1,0])&np.isfinite(X[:,1]))[0]
 t=X[ids,0];k=np.searchsorted(U[:,0],t).clip(1,len(U)-1)
 assert (t>=T[0,0]).all() and (t<=T[-1,0]).all()
 u,v,p=ref(T,t)
 return U,X,T,ids,t,k,u,v,p
def ref(T,t):
 return (np.interp(t,T[:,0],T[:,1])-AX,np.interp(t,T[:,0],T[:,2])-AY,np.interp(t,T[:,0],T[:,3]))
def rotate(q,d):
 a,b=q[1].copy(),q[2].copy();x=rad(2*d)
 return np.stack([q[0],a*np.cos(x)+b*np.sin(x),b*np.cos(x)-a*np.sin(x)])
def profile(m='E',d=0):
 return rotate(conf(m)['c']['prof'][:3],d)
def model(x,psi,m='E',d=0):
 A=profile(m,d)
 ix=np.clip(np.searchsorted(KNOT,x,'right')-1,0,len(KNOT)-2)
 f=(np.clip(x,KNOT[0],KNOT[-1])-KNOT[ix])/(KNOT[ix+1]-KNOT[ix])
 a,b,r=A[:,ix]*(1-f)+A[:,ix+1]*f
 i,j,k=(np.diff(A,axis=1)/np.diff(KNOT))[:,ix]
 cp,sp=np.cos(2*psi),np.sin(2*psi)
 return a+b*cp+r*sp,(i+j*cp+k*sp)*((x>KNOT[0])&(x<KNOT[-1])),2*(r*cp-b*sp)
def var(u,v,kind='s'):
 return np.interp(np.hypot(u,v),VK,c.C22['v'+kind])
def rho(x,y):
 return float(spearmanr(x,y).statistic) if np.ptp(x)>0 and np.ptp(y)>0 else np.nan
def route(x):
 return {'B':'Loop','c2orig':'Zigzag'}.get(x,x)
def parallel(f):
 with ProcessPoolExecutor(max_workers=int(os.environ.get('PALO_WORKERS','4'))) as w:return list(w.map(f,c.O))
def write(df,name):
 df.to_csv(tab/(name+'.csv'),index=False,float_format='%.12g')
def blocks(t,start,end,sec):
 for j in range(int((end-start)//sec)):
  left=start+j*sec
  a,b=np.searchsorted(t,[left,left+sec])
  if b>a:yield j,slice(a,b)
