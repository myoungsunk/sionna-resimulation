import os
import sys; from load import *
import pickle
from scipy.spatial import cKDTree
MAPD=ROOT+'/maps/REFERENCE_MAP_STATIC_20261203'
REAR0,LAT0=2.0476936631970295,0.00571432716697462
M=np.load(MAPD+'/reference_map_points.npz')['xy_m']
# drop sparse clutter: keep points with >=6 neighbours within 5 cm
T0=cKDTree(M); cnt=np.array([len(v) for v in T0.query_ball_point(M,0.05)]); M=M[cnt>=6]
T=cKDTree(M)
LIN=0.35
nbl=T.query_ball_point(M,0.25); Nrm=np.zeros_like(M); lin=np.ones(len(M))
for i in range(len(M)):
    if len(nbl[i])<5: continue
    P=M[nbl[i]]-M[nbl[i]].mean(0); w,v=np.linalg.eigh(P.T@P); Nrm[i]=v[:,0]; lin[i]=w[0]/(w[1]+1e-12)
def body_pts(amin,ainc,r,rmax=10.0):
    th=amin+ainc*np.arange(len(r)); ok=np.isfinite(r)&(r>0.15)&(r<rmax)
    return np.c_[LASER_X+r[ok]*np.cos(th[ok]), r[ok]*np.sin(th[ok])]
def residuals(pose,B,gate=0.05):
    c,s=np.cos(pose[2]),np.sin(pose[2]); W=B@np.array([[c,s],[-s,c]])+pose[:2]
    d,j=T.query(W); n=Nrm[j]; e=np.einsum('ij,ij->i',W-M[j],n); ok=(d<gate)&(lin[j]<LIN)
    return e,ok,W,n
def icp(pose,B,iters=12):
    pose=np.array(pose,float)
    for it in range(iters):
        gate=0.15 if it<3 else 0.05
        e,ok,W,n=residuals(pose,B,gate)
        if ok.sum()<30: return pose,None,0
        e,W,n=e[ok],W[ok],n[ok]
        wgt=1/(1+(e/0.01)**2)
        d=W-pose[:2]; J=np.c_[n, n[:,0]*(-d[:,1])+n[:,1]*d[:,0]]
        H=(J*wgt[:,None]).T@J; g=(J*wgt[:,None]).T@e
        dp=-np.linalg.solve(H+1e-9*np.eye(3),g); pose+=dp
        if np.abs(dp[:2]).max()<1e-4 and abs(dp[2])<1e-5: break
    e,ok,W,n=residuals(pose,B,0.05)
    return pose,H,ok.sum()
def run(run_):
    S=pickle.load(open(os.path.join(os.environ.get('WORK','.'),f'scans_{run_}.pkl'),'rb')); w=wmm(run_)
    O=rfodom(run_).drop_duplicates('t').sort_values('t')
    L=lidar(run_); L=L[L.ok].sort_values('t')
    rows=[]; prev=None; prev_od=None
    for (st,amin,ainc,r) in S:
        t=(st-w)*1e-9
        if t<O.t.iloc[0] or t>O.t.iloc[-1]: continue
        od=np.array([np.interp(t,O.t,O.rx),np.interp(t,O.t,O.ry),np.interp(t,O.t,np.unwrap(O.ryaw))])
        B=body_pts(amin,ainc,r)
        if prev is None:
            k=np.argmin(np.abs(L.t.values-t)); seed=np.array([L.fx.values[k]+REAR0,L.fy.values[k]+LAT0,L.fyaw.values[k]])
        else:
            dd=od-prev_od; c,s=np.cos(prev_od[2]),np.sin(prev_od[2]); db=np.array([c*dd[0]+s*dd[1],-s*dd[0]+c*dd[1]])
            c,s=np.cos(prev[2]),np.sin(prev[2]); seed=prev+np.array([c*db[0]-s*db[1],s*db[0]+c*db[1],dd[2]])
        pose,H,n=icp(seed,B)
        if H is None: rows.append(dict(t=t,mx=np.nan,my=np.nan,myaw=np.nan,n=0)); prev=seed; prev_od=od; continue
        e,ok,_,_=residuals(pose,B,0.05)
        rows.append(dict(t=t,mx=pose[0]-REAR0,my=pose[1]-LAT0,myaw=pose[2],n=n,Hxx=H[0,0],Hyy=H[1,1],rms=np.sqrt(np.mean(e[ok]**2)),inl=ok.mean()))
        prev=pose; prev_od=od
    D=pd.DataFrame(rows); D.to_pickle(os.path.join(os.environ.get('WORK','.'),f'mapicp_{run_}.pkl')); return D
if __name__=='__main__':
    for r in sys.argv[1:]:
        D=run(r); print(r,len(D),D.n.describe().round(1).to_dict())
