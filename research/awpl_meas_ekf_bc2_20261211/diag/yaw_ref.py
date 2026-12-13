"""Heading reference check: (1) constant offset between sweep psi convention and drive truth yaw, fitted from s;
(2) map-ICP yaw noise and drift against the gyro."""
import os,sys; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from load import *; from truth import truth; from model import *
from ekf_meas import inputs
for run in ['B','C2']:
    Tr,delta=truth(run); D=pd.read_pickle(os.path.join(os.environ.get('WORK','.'),f'mapicp_{run}.pkl')).dropna(subset=['mx']).sort_values('t')
    X=txn(run); X=X[(X.ok==True)&np.isfinite(X.s)]
    x=np.interp(X.t,Tr.t,Tr.x); p_tr=np.interp(X.t,Tr.t,Tr.yaw); p_icp=p_tr+delta
    print('\n==',run,'delta (mapICP - kit) %.2f deg'%np.rad2deg(delta))
    for mk in ['M4','M5']:
        M=Model(ST,mk); offs=np.deg2rad(np.arange(-8,8.01,0.25))
        for nm,p in [('truth (mapICP-delta)',p_tr),('raw mapICP yaw',p_icp)]:
            r=[np.sqrt(np.mean((X.s.values-M.hs(x,p+o)[0])**2)) for o in offs]; i=int(np.argmin(r))
            # block bootstrap over 30-s blocks for CI
            blk=((X.t-X.t.min())//30).values; ub=np.unique(blk); bs=[]
            rg=np.random.default_rng(0)
            for _ in range(200):
                m=np.isin(blk,rg.choice(ub,len(ub)))
                rr=[np.mean((X.s.values[m]-M.hs(x[m],p[m]+o)[0])**2) for o in offs]; bs.append(np.rad2deg(offs[int(np.argmin(rr))]))
            print('  %s %-22s best offset %+.2f deg (block-bootstrap 90%% %+.2f..%+.2f), rms %.4f vs %.4f at 0'%(mk,nm,np.rad2deg(offs[i]),*np.percentile(bs,[5,95]),r[i],r[len(offs)//2]))
    # map-ICP yaw vs gyro: per-scan noise and slow drift
    U=inputs(run); ig=np.r_[0,np.cumsum(0.5*(U.wz.values[1:]+U.wz.values[:-1])*np.diff(U.t.values))]
    g=np.interp(D.t,U.t,ig); y=np.unwrap(D.myaw.values); d=y-g
    dd=np.diff(d); print('  mapICP yaw - gyro: scan-to-scan diff std %.3f deg -> per-scan yaw noise ~%.3f deg'%(np.rad2deg(np.std(dd)),np.rad2deg(np.std(dd)/np.sqrt(2))))
    t=D.t.values-D.t.values[0]; c=np.polyfit(t,d,1); res=d-np.polyval(c,t)
    print('  linear gyro bias fit %.4f deg/s; residual after bias: std %.2f deg, max |.| %.2f deg'%(np.rad2deg(c[0]),np.rad2deg(res.std()),np.rad2deg(np.abs(res).max())))
    sm=pd.Series(res).rolling(50,center=True,min_periods=10).mean().values
    print('  slow residual (5 s mean) range %.2f deg'%np.rad2deg(np.nanmax(sm)-np.nanmin(sm)))
    # delta stability along run: mapICP - kit fit yaw in windows
    L=lidar(run); L=L[L.ok]; ky=np.interp(D.t,L.t,np.unwrap(L.fyaw)); dl=np.rad2deg(y-ky); dl=dl-360*np.round(np.median(dl)/360)
    q=pd.Series(dl).groupby((t//100).astype(int)).median().round(2).tolist(); print('  (mapICP - kit) yaw per 100 s:',q)
