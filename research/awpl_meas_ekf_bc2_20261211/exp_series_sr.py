"""Seed-median |heading error| time series for the 2026-12-11 short-route drives, same settings as exp_series.py (v4 geometry,
ZUPT on, 20 seeds; init error 0 and 30 deg, sign alternating over seeds, sigma0 = max(err, 3 deg)) and as run_sr.py
(kappa_s = mean of B and C2, no tuning). Adds the truth pose and, for gate design, the M5 heading sensitivity and range zone."""
import os,sys
import v5common as V
import load,still
from v5common import *
from model import Model,ST,AXd,zidx
KAP_NEW=float(np.mean([KAP['B'],KAP['C2']]))
load.ROOT=os.environ['SR_ROOT']; still.ROOT=os.environ['SR_ROOT']; os.environ['WORK']=os.environ['SR_WORK']
OUT=os.path.join(os.environ['SR_WORK'],'out'); os.makedirs(OUT,exist_ok=True)
RUNS=os.environ.get('RUNS','S1_R18,S2_R18,A1_R19B,A2_R19B,A2_R20,C2S_R20,B_SEAM055_R20').split(',')
NAMES=['H0','H2 M5 kappa','H2s pose']
def arm_sr(name,U,X,Tr,a,b,**kw):
    arm,mk,var=ARMS[name]; M=Model4(ST,mk,'elev')
    return run_ekf5(U=U,X=X,Tr=Tr,model=M,arm=arm,t0=a,t1=b,rss=ZS[mk],rrr=RR['elev'],dyf=DYF,
                    variant=('B' if var=='B' else 'A'),kappa_s=(KAP_NEW if var=='A' else 1.0),zupt=True,**kw)
M5=Model(ST,'M5'); rows=[]
for run in RUNS:
    U,Tr,X=load_run(run); a=max(X.t.min(),Tr.t.min())-0.5; b=min(X.t.max(),Tr.t.max())
    for off in [0,30]:
        res={}
        for name in NAMES:
            _,_,_,(tt,eh)=arm_sr(name,U,X,Tr,a,b,psi0_off_deg=off,psi0_sig_deg=max(off,3)); res[name]=(tt,np.median(np.abs(eh),1))
        tt=res['H0'][0]; assert all(np.array_equal(tt,res[n][0]) for n in NAMES)
        x,y,p=np.interp(tt,Tr.t,Tr.x),np.interp(tt,Tr.t,Tr.y),np.interp(tt,Tr.t,Tr.yaw)
        dp=np.deg2rad(1.0); sens=np.abs(M5.hs(x,p+dp)[0]-M5.hs(x,p-dp)[0])/2
        rows.append(pd.DataFrame(dict(run=run,seg='full',init_err_deg=off,t_s=tt-tt[0],x_m=x,y_m=y,psi_true_deg=np.rad2deg(np.angle(np.exp(1j*p))),
            dx_anchor_m=x-AXd,range_zone=zidx(x-AXd),ds_dpsi_M5_per_deg=sens,
            H0_deg=res['H0'][1],H2_M5_kappa_s_deg=res['H2 M5 kappa'][1],H2s_pose_deg=res['H2s pose'][1])))
        print(run,off,len(tt),'end H0 %.2f H2 M5k %.2f H2s %.2f'%tuple(res[n][1][-1] for n in NAMES),flush=True)
    pd.concat(rows).round(4).to_csv(OUT+f'/exp_series_sr_{"_".join(RUNS)}.csv',index=False)
