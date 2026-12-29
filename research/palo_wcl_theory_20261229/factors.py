"""Factorial response diagnostic at the 22 knots. Between knots we interpolate a and b as in the original filter."""
from shared import *
import itertools
from geometry import whitening,white
def knots(c0,amp,angle,A):
 q=A.mean(1,keepdims=True)
 s=A if amp else q; d=A if angle else q
 norm=np.hypot(d[1],d[2]);assert np.min(norm)>.0001
 z=np.hypot(s[1],s[2])/norm
 return np.stack(np.broadcast_arrays(A[0] if c0 else q[0],z*d[1],z*d[2],A[0])[:3])
def interp(a,k,x,p):
 b,e,f=[np.interp(x,k,v) for v in a]
 return b+e*np.cos(2*p)+f*np.sin(2*p)
keys=[''.join(map(str,k)) for k in itertools.product([0,1],repeat=3)]
matches={'000':'D','100':'Dplus','011':'EglobalOffset','111':'E'}
def run(n):
 U,X,T,ids,t,k,u,v,p=splitlog(n)
 a=profile();vals=[];means=[];mar=[]
 ref=pd.read_csv(root/'results/all_seeds.csv')
 for code in keys:
  w=knots(*map(int,code),a)
  opt=conf('E');opt['c']['prof']=np.vstack([w,np.gradient(w,KNOT,axis=1)])
  pred=interp(w,KNOT,u,p)
  rmse=np.mean((X[ids,1]-pred)**2)**.5
  o=sc.RUN(U,X,T,[opt])
  q,num=sc.grid_score(U,T,o['hist'],U[0,0],U[-1,0])
  if code in matches:
   m=matches[code]
   np.testing.assert_allclose(w,profile(m),atol=1e-10)
   r=ref[(ref.drive==n)&(ref.arm==m)].sort_values('seed')
   np.testing.assert_allclose(q['head'][0],r.heading_deg,rtol=0,atol=1e-8)
  for j,seed in enumerate(SEEDS):
   vals.append([n,'m'+code,seed,rmse,q['head'][0,j],q['xy'][0,j]])
 # Along the known reference path, local scalar WLS displacement caused by the observed residual.
 # This diagnostic conditions on ALL other parameters, not a profiled EFIM estimator.
 psi=np.r_[0,np.cumsum(.5*(U[:-1,2]+U[1:,2])*np.diff(U[:,0]))]
 ym=np.r_[0,.5*(psi[1:]+psi[:-1])]
 od=np.stack([np.interp(t,U[:,0],b) for b in (np.cumsum(U[:,1]*np.cos(ym)),np.cumsum(U[:,1]*np.sin(ym)),psi)],1)
 for j,ix in blocks(t,U[0,0],U[-1,0],30):
  L=whitening(t[ix],var(u[ix],v[ix]),od[ix],c.FS)
  for m in ['C','D','E']:
   h,hu,hp=model(u[ix],p[ix],m)
   y=white(L,np.stack([hp-v[ix]*hu,X[ids[ix],1]-h],1))
   g,e=y.T;J=g@g
   proj=(g@e)/J if J>1e-12 else np.nan
   mar.append([n,j,m,J,deg(proj),abs(deg(proj)),np.mean(e**2)**.5])
 print(n,'factors verified',flush=True)
 return vals,mar
if __name__=='__main__':
 a=parallel(run)
 d=pd.DataFrame([row for s in a for row in s[0]],columns='drive model seed rf_rmse head_deg xy_cm'.split())
 write(d,'s6_factors')
 e=pd.DataFrame([row for s in a for row in s[1]],columns='drive block model Jrot shift_deg abs_deg rms_white'.split())
 check=e.merge(pd.read_csv(tab/'s3_windows.csv').query('seconds==30'),on=['drive','block','model'])
 np.testing.assert_allclose(check.Jrot_x,check.Jrot_y,rtol=1e-8)
 write(e,'s6_projection')
 print(e.groupby('model').median(numeric_only=True))
 sta=pd.read_csv(tab/'s2_heldout.csv').query('1<=id<=20')
 orig=pd.read_csv(root/'c6/inputs/poses.csv').set_index('pose_row')
 summary=[]
 for code in keys:
  v=[]
  for j,t in sta.groupby('id'):
   a=np.delete(profile(),j,axis=1)
   b=knots(*map(int,code),a)
   v.extend(interp(b,np.delete(KNOT,j),t.u_m,rad(t.heading_deg.to_numpy()))-orig.loc[t.pose_row,'s_PRIMARY'].to_numpy())
  q=d[d.model=='m'+code].groupby('drive')[['rf_rmse','head_deg','xy_cm']].median()
  summary.append(['m'+code,np.mean(np.array(v)**2)**.5,*q.mean().to_numpy()])
 z=pd.DataFrame(summary,columns='model heldout_rmse rf_rmse head_deg xy_cm'.split())
 print(z)
 write(z,'s6_factor_summary')
