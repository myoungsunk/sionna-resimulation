"""Attribute heading error: replace measured s with synthetic s at truth poses, permute residuals, correct gyro scale."""
import os,sys; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ekf_meas import *
zs,zr,_=loso('M5'); RSS=zs**2+SIG_SP**2; RRR=zr**2
M=Model(ST,'M5'); rows=[]
def gyro_scale(U,Tr):
    # fit truth yaw change over 2 s windows = k * integrated gyro + c*dt
    t=np.arange(Tr.t.min()+1,Tr.t.max()-1,2.0); yt=np.interp(t,Tr.t,Tr.yaw)
    ig=np.concatenate([[0],np.cumsum(0.5*(U.wz.values[1:]+U.wz.values[:-1])*np.diff(U.t.values))]); yg=np.interp(t,U.t,ig)
    dy,dg=np.diff(yt),np.diff(yg); m=np.abs(dg)>np.deg2rad(5)
    k,c=np.linalg.lstsq(np.c_[dg[m],np.full(m.sum(),2.0)],dy[m],rcond=None)[0]
    return k, np.rad2deg(c)
for run in ['B','C2']:
    U=inputs(run); Tr,delta=truth(run); X=txn(run); X=X[X.ok==True].copy()
    t0=max(X.t.min(),Tr.t.min())-0.5; t1=min(X.t.max(),Tr.t.max())
    k,c=gyro_scale(U,Tr); print(run,'gyro scale %.4f, bias %.4f deg/s'%(k,c),flush=True)
    xt,yt,pt=(np.interp(X.t,Tr.t,v) for v in (Tr.x,Tr.y,Tr.yaw)); h=M.hs(xt,pt)[0]
    res=X.s.values-h; fin=np.isfinite(res); rng=np.random.default_rng(0)
    Xs=X.copy(); Xs['s']=h+rng.normal(0,SIG_SP,len(h))                      # ideal model, white packet noise
    Xp=X.copy(); rp=res.copy(); rp[fin]=rng.permutation(res[fin]); Xp['s']=h+rp  # real residual size, no time correlation
    Uk=U.copy(); Uk['wz']=U.wz*k                                            # gyro scale corrected
    segs=[('full',t0,t1)]
    if run=='B':
        L=lidar(run); L=L[L.ok]; W=L.groupby('win').t.agg(['min','max']); segs.append(('lap1',W.loc['L006','min'],W.loc['T019','max']))
    for seg,a,b in segs:
        for name,UU,XX,arm in [('H0 gyro raw',U,X,'H0'),('H0 gyro scale-corrected',Uk,X,'H0'),
                               ('H2s measured s',U,X,'H2s'),('H2s s=h(truth)+packet noise',U,Xs,'H2s'),
                               ('H2s s=h(truth)+permuted residual',U,Xp,'H2s'),('H2s measured s, gyro corrected',Uk,X,'H2s'),
                               ('H2s ideal s, gyro corrected',Uk,Xs,'H2s')]:
            for kap in ([1] if arm=='H0' else [1,5]):
                per,ex,tr,eh,exy=run_ekf(UU,XX,Tr,M,arm,a,b,rss=RSS,rrr=RRR,kappa_s=kap)
                rows.append(dict(run=run,seg=seg,variant=name,kappa=kap,head_rmse_deg=per.head_rmse.median(),
                    head_p95_deg=per.head_p95.median(),xy_rmse_cm=100*per.xy_rmse.median(),nees3=per.nees3.median()))
                print(rows[-1],flush=True)
pd.DataFrame(rows).round(3).to_csv(os.path.join(os.environ.get('WORK','.'),'out','heading_attribution.csv'),index=False)
