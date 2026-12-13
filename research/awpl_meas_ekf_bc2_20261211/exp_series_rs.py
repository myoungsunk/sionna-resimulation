"""RERUN_PLAN_ROUTE_START_20261211 s3: seed-median |heading error| series from the route start (R2), columns as exp_series_sr.py plus H2-F.
Init heading error 0 and 30 deg (sign alternating over seeds, sigma0 = max(err, 3 deg)), ZUPT on, 20 seeds, kappa_s 7.31 for every run."""
import os,sys; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'rs'))
from common_rs import *
OUT=os.path.join(os.environ['SR_WORK'],'out'); os.makedirs(OUT,exist_ok=True)
RUNS=os.environ.get('RUNS','B,C2,S1_R18,S2_R18,A1_R19B,A2_R19B,A2_R20,C2S_R20,B_SEAM055_R20').split(',')
NAMES=['H0','H2','H2-F','H2s pose']; M5=Model(ST,'M5'); rows=[]
for run in RUNS:
    use_run(run); U,Tr,X=load_run(run); b=min(X.t.max(),Tr.t.max()); a=float(STARTS.loc[run].r2_mono)
    for off in [0,30]:
        res={}
        for name in NAMES:
            _,_,_,(tt,eh)=arm_rs(name,U,X,Tr,a,b,psi0_off_deg=off,psi0_sig_deg=max(off,3)); res[name]=(tt,np.median(np.abs(eh),1))
        tt=res['H0'][0]; assert all(np.array_equal(tt,res[n][0]) for n in NAMES)
        x,y,p=np.interp(tt,Tr.t,Tr.x),np.interp(tt,Tr.t,Tr.y),np.interp(tt,Tr.t,Tr.yaw)
        dp=np.deg2rad(1.0); sens=np.abs(M5.hs(x,p+dp)[0]-M5.hs(x,p-dp)[0])/2
        rows.append(pd.DataFrame(dict(run=run,basis='R2',init_err_deg=off,t_s=tt-a,x_m=x,y_m=y,psi_true_deg=np.rad2deg(np.angle(np.exp(1j*p))),
            dx_anchor_m=x-AXd,range_zone=zidx(x-AXd),ds_dpsi_M5_per_deg=sens,
            H0_deg=res['H0'][1],H2_M5_kappa_s_deg=res['H2'][1],H2F_deg=res['H2-F'][1],H2s_pose_deg=res['H2s pose'][1])))
        print(run,off,len(tt),'end H0 %.2f H2 %.2f H2-F %.2f H2s %.2f'%tuple(res[n][1][-1] for n in NAMES),flush=True)
pd.concat(rows).round(4).to_csv(OUT+f'/exp_series_rs_{"_".join(RUNS)}.csv',index=False)
