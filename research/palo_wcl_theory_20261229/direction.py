"""Sensitivity check using linear interpolation of the unwrapped response direction with exactly constant amplitude."""
from shared import *
import inspect
def strict(a,k):
 mu=a.mean(axis=1)
 phase=np.unwrap(np.arctan2(a[2],a[1]))
 assert np.max(abs(np.diff(phase)))<np.pi
 return mu[0],np.hypot(*mu[1:]),phase,np.diff(phase)/np.diff(k)
def run(n):
 U,X,T,ids,t,k,u,v,p=splitlog(n)
 c0,amp,phase,der=strict(profile(),KNOT)
 def set_angle(i,w):
  th=phase[i]*(1-w)+phase[i+1]*w
  cos,sin=np.cos(th)*amp,np.sin(th)*amp
  return np.stack([np.full_like(th,c0),cos,sin]),np.stack([np.zeros_like(th),-sin*der[i],cos*der[i]])
 def h(x):return c0+amp*np.cos(2*p-np.interp(x,KNOT,phase))
 i=np.clip(np.searchsorted(KNOT,u,side='right')-1,0,len(KNOT)-2)
 V,G=set_angle(i,np.clip((u-KNOT[i])/np.diff(KNOT)[i],0,1))
 np.testing.assert_allclose(np.hypot(*V[1:]),amp,atol=1e-12,rtol=0)
 np.testing.assert_allclose(V[0]+V[1]*np.cos(2*p)+V[2]*np.sin(2*p),h(u),rtol=0,atol=1e-12)
 sel=(u>KNOT.min())&(u<KNOT.max())&(np.min(abs(u[:,None]-KNOT),axis=1)>1e-5)
 num=(h(u+1.e-6)-h(u-1.e-6))/2.e-6
 np.testing.assert_allclose(num[sel],(G[1]*np.cos(2*p)+G[2]*np.sin(2*p))[sel],rtol=0,atol=1e-7)
 def edit(s):
  find='; v = q[:3]'
  assert s.count(find)==1
  return s.replace(find,'; v,g = set_angle(i,w)')
 code=inspect.getsource(sc.kernel).replace("s = p.read_text();","s = edit(p.read_text());").replace("{'__name__': 'kern1s'}","{'__name__':'kern1s','set_angle':set_angle}")
 ctx={**vars(sc),'edit':edit,'set_angle':set_angle}
 exec(compile(code,'fixed_amplitude','exec'),ctx)
 o=ctx['kernel']()(U,X,T,[conf('E')])
 q,num=sc.grid_score(U,T,o['hist'],U[0,0],U[-1,0])
 rmse=np.sqrt(np.mean((h(u)-X[ids,1])**2))
 return [[n,k,rmse,q['head'][0,j],q['xy'][0,j]] for j,k in enumerate(SEEDS)]
if __name__=='__main__':
 r=pd.DataFrame([u for w in parallel(run) for u in w],columns='drive seed rf_rmse head_deg xy_cm'.split())
 write(r,'s6_direction')
 t=r.groupby('drive').median()
 print(t,t.mean())
 base=pd.read_csv(tab/'s6_continuous.csv').query("arm=='D'").set_index('drive')
 print('Improved',sum(t.head_deg<base.heading_deg))
