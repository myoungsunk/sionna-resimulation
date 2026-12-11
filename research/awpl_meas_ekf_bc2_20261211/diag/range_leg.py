import os,sys; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ekf_v2 import *
RRR2=loso_r2(); ZS=loso('M5')[0]**2+SIG_SP**2; DYF=np.array([1.0,1.684,1.268]); KAP={'B':8.29,'C2':6.32}
for run in ['B','C2']:
    U=inputs(run); Tr,_=truth(run); X=txn(run); X=X[X.ok==True].copy()
    t0=max(X.t.min(),Tr.t.min())-0.5; t1=min(X.t.max(),Tr.t.max()); segs=[('full',t0,t1)]
    if run=='B':
        L=lidar(run); L=L[L.ok]; W=L.groupby('win').t.agg(['min','max']); segs.append(('lap1',W.loc['L006','min'],W.loc['T019','max']))
    XA=X.copy(); XA.loc[XA.pair_leg!='A','range_direct_m']=np.nan
    for seg,a,b in segs:
        for nm,XX in [('both legs',X),('leg A only',XA)]:
            for arm in ['H1','H2']:
                per,ex,tr=run_ekf2(U,XX,Tr,Model2(ST2,'M5'),arm,a,b,rss=ZS,rrr=RRR2,dyf=DYF,kappa_s=KAP[run])
                print(run,seg,arm,nm,'%.2f deg %.1f cm nees %.1f mirror %d rb %.3f'%(per.head_rmse.median(),100*per.xy_rmse.median(),per.nees3.median(),per.mirror.sum(),per.rb_final.median()),flush=True)
