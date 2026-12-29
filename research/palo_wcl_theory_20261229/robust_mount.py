"""Secondary mounting sensitivity: the measured sequence residual is not invariant to an angular change.
Use matched pairs of positive/negative correlated Gaussian perturbations for every phase, with no trajectory residuals added."""
from shared import *
from geometry import whitening
import inspect
def trial(n):
 U,X,T,ids,t,k,u,v,p=splitlog(n)
 L=len(t)
 # continuous drive covariance, using same calibrated separable law and odometry. No boundary resets.
 yaw=np.r_[0,np.cumsum(np.diff(U[:,0])*.5*(U[1:,2]+U[:-1,2]))]
 pm=np.r_[0,.5*(yaw[:-1]+yaw[1:])]
 od=np.stack([np.interp(t,U[:,0],q) for q in (np.cumsum(U[:,1]*np.cos(pm)),np.cumsum(U[:,1]*np.sin(pm)),yaw)],1)
 rng=np.random.default_rng(708+n_order.index(n))
 # O(N^2) factorization of exponential surrogate for simulation by a compact random Fourier basis.
 # Laplace kernel in the plane: isotropic Cauchy spectrum. Use angle as a chord on unit circle.
 # For small angular differences chord/radians = 1+O(angle^2).
 N=768
 def cauchy():return rng.normal(size=(2,N))/np.maximum(1e-9,np.abs(rng.normal(size=(1,N))))
 phase=od[:,:2]@cauchy()/c.FS['Lx']+np.column_stack([np.cos(od[:,2]),np.sin(od[:,2])])@cauchy()/rad(c.FS['Lpsi'])
 phase+=rng.uniform(-np.pi,np.pi,size=N)
 f=np.cos(phase)
 f/=np.linalg.norm(f,axis=1,keepdims=True)
 def gen():
  w=c.FS['w']
  return (np.sqrt(w)*f@rng.normal(size=(N,3))+np.sqrt(1-w)*rng.normal(size=(L,3)))*np.sqrt(var(u,v))[:,None]
 z=gen();z=np.hstack([z,-z]);sz=z.shape[1]
 a=inspect.getsource(sc.kernel)
 def edit(s):
  old='            if np.isfinite(z1):'
  assert s.count(old)==1
  return s.replace(old,old+'\n                z1=synthetic[xi]')
 code=a.replace('s = p.read_text();','s = edit(p.read_text());').replace("{'__name__': 'kern1s'}","{'__name__':'kern1s','synthetic':synthetic}")
 synthetic=np.full((len(X),sz*len(SEEDS)),np.nan)
 ctx={**vars(sc),'synthetic':synthetic,'edit':edit}
 exec(compile(code,'synthetic','exec'),ctx)
 fn=ctx['kernel']()
 rows=[]
 for angle in (0.,22.5,45.,67.5,90.,112.5,135.,157.5):
  s=model(u,p,d=angle)[0][:,None]+z
  synthetic[ids,:]=np.repeat(s.clip(-1,1),len(SEEDS),axis=1)
  opt=conf('E');opt['c']['prof']=np.vstack([rotate(a,angle) for a in np.split(opt['c']['prof'],2)])
  o=fn(U,X,T,[opt for _ in range(sz)])
  q,num=sc.grid_score(U,T,o['hist'],U[0,0],U[-1,0])
  for a in range(sz):
   rows.append([n,angle,a,np.mean(abs(s[:,a])>1),np.median(q['head'][a]),np.median(q['xy'][a])])
 print(n,'simulated',flush=True)
 return rows
n_order=c.O
if __name__=='__main__':
 x=pd.DataFrame([r for a in parallel(trial) for r in a],columns='drive mount_deg draw clipped head_deg xy_cm'.split())
 write(x,'s7_synth')
 print(x.groupby(['drive','mount_deg']).mean(numeric_only=True).groupby('mount_deg').mean())
