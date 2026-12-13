"""Latest EKF (v4 geometry h = 1.568 m, elevation range bias, ZUPT on every arm; v5common) on the 2026-12-11 short-route drives
(branch data/short-routes-20261211). Observation-model constants (station table, R_ss, R_rr, |dy| factor) come from the station sweep and B/C2
exactly as in v4; kappa_s for the new runs = mean of the B and C2 values (no tuning on the new runs). Truth = scan-to-reference-map ICP, as for B/C2.
Run with BC2_ROOT pointing at the B/C2 data (for the model constants) and SR_ROOT/SR_WORK at the short-route data."""
import os,sys
import v5common as V
import load,still
from v5common import *
KAP_NEW=float(np.mean([KAP['B'],KAP['C2']]))
load.ROOT=os.environ['SR_ROOT']; still.ROOT=os.environ['SR_ROOT']; os.environ['WORK']=os.environ['SR_WORK']
OUT=os.path.join(os.environ['SR_WORK'],'out'); os.makedirs(OUT,exist_ok=True)
RUNS=os.environ.get('RUNS','S1_R18,S2_R18,A1_R19B,A2_R19B,A2_R20,C2S_R20,B_SEAM055_R20').split(',')
NAMES=['H0','H1','H2s pose','H2 M5 kappa','H2 M4 pose']
def run_arm_sr(name,run,U,X,Tr,a,b,**kw):
    arm,mk,var=ARMS[name]; M=Model4(ST,mk,'elev')
    return run_ekf5(U=U,X=X,Tr=Tr,model=M,arm=arm,t0=a,t1=b,rss=ZS[mk],rrr=RR['elev'],dyf=DYF,
                    variant=('B' if var=='B' else 'A'),kappa_s=(KAP_NEW if var=='A' else 1.0),zupt=True,**kw)
rows=[]
for run in RUNS:
    U,Tr,X=load_run(run); a=max(X.t.min(),Tr.t.min())-0.5; b=min(X.t.max(),Tr.t.max())
    xx,pp=np.interp(X.t,Tr.t,Tr.x),np.interp(X.t,Tr.t,Tr.yaw); ok=np.isfinite(X.s)
    e=X.s.values[ok]-Model(ST,'M5').hs(xx[ok],pp[ok])[0]; rho=np.corrcoef(e[:-1],e[1:])[0,1]
    k=(Tr.t>=a)&(Tr.t<=b); path=np.hypot(np.diff(Tr.x[k]),np.diff(Tr.y[k])).sum()
    for name in NAMES:
        per,ex,tr,(tt,eh)=run_arm_sr(name,run,U,X,Tr,a,b)
        rows.append(dict(run=run,arm=name,duration_s=b-a,path_m=path,x_min=Tr.x[k].min(),x_max=Tr.x[k].max(),y_min=Tr.y[k].min(),y_max=Tr.y[k].max(),
            n_txn=int(((X.t>=a)&(X.t<=b)).sum()),s_resid_rms_M5=np.sqrt(np.mean(e**2)),s_resid_rho1=rho,kappa_s_used=KAP_NEW,
            head_rmse_deg=per.head_rmse.median(),head_p95_deg=per.head_p95.median(),last60_rmse_deg=np.median(np.sqrt((eh[(tt-tt[0])>tt[-1]-tt[0]-60]**2).mean(0))),
            xy_rmse_cm=100*per.xy_rmse.median(),nees3=per.nees3.median()))
        r=rows[-1]; print(run,name,'%.2f deg (last60 %.2f) %.1f cm nees %.1f'%(r['head_rmse_deg'],r['last60_rmse_deg'],r['xy_rmse_cm'],r['nees3']),flush=True)
    pd.DataFrame(rows).round(3).to_csv(OUT+f'/ekf_sr_summary_{"_".join(RUNS) if len(RUNS)<3 else "all"}.csv',index=False)
