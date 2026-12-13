import os,sys; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ekf_v2 import *
RRR2=loso_r2(); ZS=loso('M5')[0]**2+SIG_SP**2; DYF=np.array([1.0,1.684,1.268])
U=inputs('B'); Tr,_=truth('B'); X=txn('B'); X=X[X.ok==True].copy()
L=lidar('B'); L=L[L.ok]; W=L.groupby('win').t.agg(['min','max']); a,b=W.loc['L006','min'],W.loc['T019','max']
M=Model2(ST2,'M5'); x,y=(np.interp(X.t,Tr.t,v) for v in (Tr.x,Tr.y)); h=M.hr(x,y)[0]; e=X.range_direct_m.values-h
rg=np.random.default_rng(1); ok=(X.range_direct_m>0.5)&(X.range_direct_m<15)
for nm,z in [('synthetic: h(truth) + white 0.12 m',h+rg.normal(0,0.12,len(h))),
             ('synthetic: h(truth) - 0.10 + white 0.20 m',h-0.10+rg.normal(0,0.20,len(h))),
             ('h(truth) + measured residual, time-shuffled',h+np.where(ok,rg.permutation(np.where(ok,e,0)),0)),
             ('measured',X.range_direct_m.values)]:
    Xs=X.copy(); Xs['range_direct_m']=np.where(ok,z,X.range_direct_m)
    for kr in [1,3]:
        per,ex,tr=run_ekf2(U,Xs,Tr,M,'H1',a,b,rss=ZS,rrr=RRR2,dyf=DYF,kappa_r=kr)
        print('B lap1 H1 %-46s kappa_r %d: %.2f deg %.1f cm nees %.1f mirror %d rb %.3f'%(nm,kr,per.head_rmse.median(),100*per.xy_rmse.median(),per.nees3.median(),per.mirror.sum(),per.rb_final.median()),flush=True)
