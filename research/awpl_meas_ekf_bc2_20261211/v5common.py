"""Shared setup for the v5 experiments: v4 geometry (h = 1.568 m, elevation-dependent range bias), and run_ekf5 =
run_ekf2 with a settable initial heading error (alternating sign over seeds) and initial heading sigma."""
import os,sys,inspect; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ekf_v2 import *
import ekf_v2
_d=os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(_d,'run_v4.py')).read().split('rows=[]\nfor run')[0])   # Model4, RR, ZS, DYF, KAP
src=inspect.getsource(ekf_v2.run_ekf2).replace('def run_ekf2(','def run_ekf5(').replace('rb0=0.1,','rb0=0.1,psi0_off_deg=0.0,psi0_sig_deg=3.0,')
src=src.replace("St[:,2]=tp(a)+np.array([g.normal(0,np.deg2rad(3)) for g in rng])",
 "St[:,2]=tp(a)+np.deg2rad(psi0_off_deg)*np.where(np.arange(S)%2==0,1,-1)+np.array([g.normal(0,np.deg2rad(3)) for g in rng])")
src=src.replace("P[:,2,2]=np.deg2rad(3)**2","P[:,2,2]=np.deg2rad(psi0_sig_deg)**2")
src=src.replace('psi0_sig_deg=3.0,','psi0_sig_deg=3.0,zupt=False,')
src=src.replace("    ut,uw,ud=u.t.values,u.wz.values,u.ds.values\n","    ut,uw,ud=u.t.values,u.wz.values,u.ds.values\n    ust=u.still.values if (zupt and 'still' in u) else np.zeros(len(u),bool)\n")
src=src.replace("        P=F@P@F.transpose(0,2,1)+Q\n",
 "        P=F@P@F.transpose(0,2,1)+Q\n"
 "        if ust[k]:  # zero-rate update at standstill: measured rate = gyro bias + white noise\n"
 "            Hz=np.zeros((S,NS)); Hz[:,3]=1.0; Rz=ARW**2/dt; nu=uw[k]-St[:,3]; PH=P[:,:,3]; Sn=P[:,3,3]+Rz; K=PH/Sn[:,None]\n"
 "            St=St+K*nu[:,None]; IKH=np.tile(np.eye(NS),(S,1,1))-np.einsum('si,sj->sij',K,Hz); P=IKH@P@IKH.transpose(0,2,1)+np.einsum('si,sj->sij',K,K)*Rz\n")
src=src.replace('return per,ex,trace','return per,ex,trace,(np.array([o["t"] for o in out]),eh)')
assert 'ust[k]' in src and 'ust=u.still' in src and 'psi0_off_deg)*' in src and 'psi0_sig_deg)**2' in src
exec(src)
def segments(run,X,Tr):
    t0=max(X.t.min(),Tr.t.min())-0.5; t1=min(X.t.max(),Tr.t.max()); segs=[('full',t0,t1)]
    if run=='B':
        L=lidar(run); L=L[L.ok]; W=L.groupby('win').t.agg(['min','max'])
        segs+=[('lap1',W.loc['L006','min'],W.loc['T019','max']),('lap2_partial',W.loc['L020','min'],min(W.loc['L027','max'],t1))]
    return segs
def load_run(run):
    U=inputs(run); Tr,delta=truth(run); X=txn(run); X=X[X.ok==True].copy()
    X.loc[X.pair_leg!='A','range_direct_m']=np.nan
    from still import still_flags
    U=U.assign(still=still_flags(run,len(U),U.ds.values))
    return U,Tr,X
ARMS={'H0':('H0','M4','-'),'H1':('H1','M4','-'),'H2s pose':('H2s','M4','B'),'H2 M5 kappa':('H2','M5','A'),'H2 M4 pose':('H2','M4','B')}
def run_arm(name,run,U,X,Tr,a,b,**kw):
    arm,mk,var=ARMS[name]
    return run_ekf2_compat(arm,mk,var,run,U,X,Tr,a,b,**kw)
def run_ekf2_compat(arm,mk,var,run,U,X,Tr,a,b,**kw):
    M=Model4(ST,mk,'elev')
    return run_ekf5(U=U,X=X,Tr=Tr,model=M,arm=arm,t0=a,t1=b,rss=ZS[mk],rrr=RR['elev'],dyf=DYF,
                    variant=('B' if var=='B' else 'A'),kappa_s=(KAP[run] if var=='A' else 1.0),**kw)
