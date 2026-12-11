import os,sys; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ekf_v2 import *
RRR2=loso_r2(); ZS=loso('M5')[0]**2+SIG_SP**2; DYF=np.array([1.0,1.684,1.268])
U=inputs('B'); Tr,_=truth('B'); X=txn('B'); X=X[X.ok==True]
L=lidar('B'); L=L[L.ok]; W=L.groupby('win').t.agg(['min','max']); a,b=W.loc['L006','min'],W.loc['T019','max']
for arm in ['H1','H2']:
    for kr,rz,nm in [(1,(0,1,2),'kappa_r 1'),(3,(0,1,2),'kappa_r 3'),(1,(1,2),'no range |dx|<0.8'),(3,(1,2),'kappa_r 3, no range |dx|<0.8'),(1,(2,),'range only |dx|>=2')]:
        per,ex,tr=run_ekf2(U,X,Tr,Model2(ST2,'M5'),arm,a,b,rss=ZS,rrr=RRR2,dyf=DYF,variant='A',kappa_s=8.29,kappa_r=kr,rzones=rz)
        print('B lap1',arm,nm,'%.2f deg %.1f cm nees %.1f mirror %d rb %.3f'%(per.head_rmse.median(),100*per.xy_rmse.median(),per.nees3.median(),per.mirror.sum(),per.rb_final.median()),flush=True)
