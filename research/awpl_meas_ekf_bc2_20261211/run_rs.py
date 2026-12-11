"""RERUN_PLAN_ROUTE_START_20261211: v5 EKF from the route start (R2), P01 for comparison, R1 sensitivity (B, A2_R20).
Arms H0, H1, H2 (M5, kappa_s 7.31), H2-F (H2 without s updates where estimated |dx| >= 2.0 m), H2s pose (reference).
Initial state at the start time: truth + 0.1 m position / 3 deg heading noise, 20 seeds (10-29). Truth delta: default (early) for every run.
Env: RUNS (comma list), BC2_ROOT, BC2_WORK, SR_ROOT, SR_WORK."""
import os,sys; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'rs'))
from common_rs import *
OUT=os.path.join(os.environ['SR_WORK'],'out'); os.makedirs(OUT,exist_ok=True)
RUNS=os.environ.get('RUNS','B,C2,S1_R18,S2_R18,A1_R19B,A2_R19B,A2_R20,C2S_R20,B_SEAM055_R20').split(',')
NAMES=list(ARMS_RS); rows=[]; pose=[]
for run in RUNS:
    use_run(run); U,Tr,X=load_run(run); b=min(X.t.max(),Tr.t.max()); r=STARTS.loc[run]
    for basis,a in bases(run,X,Tr):
        x,y,p=(np.interp(a,Tr.t,Tr[c]) for c in ('x','y','yaw'))
        pose.append(dict(run=run,basis=basis,t_mono=round(a,3),truth_x_m=x,truth_y_m=y,truth_psi_deg=np.rad2deg(np.angle(np.exp(1j*p))),
                         truth_gap_s=float(np.min(np.abs(Tr.t.values-a)))))
        dur=b-a; incl=bool(r.route_complete==True) or dur>=200
        k=(Tr.t>=a)&(Tr.t<=b); path=np.hypot(np.diff(Tr.x[k]),np.diff(Tr.y[k])).sum()
        for name in NAMES:
            per,ex,tr,(tt,eh)=arm_rs(name,U,X,Tr,a,b)
            l60=(tt-tt[0])>(tt[-1]-tt[0]-60)
            rows.append(dict(run=run,plan_name=r.plan_name,basis=basis,arm=name,t0_mono=round(a,3),duration_s=round(dur,1),path_m=path,
                included=incl,route_complete=r.route_complete,n_txn=int(((X.t>=a)&(X.t<=b)).sum()),kappa_s=(KAP_ALL if name in ('H2','H2-F') else np.nan),
                head_rmse_deg=per.head_rmse.median(),head_p95_deg=per.head_p95.median(),last60_rmse_deg=np.median(np.sqrt((eh[l60]**2).mean(0))),
                xy_rmse_cm=100*per.xy_rmse.median(),nees3=per.nees3.median(),mirror_seeds=int(per.mirror.sum())))
            q=rows[-1]; print(run,basis,name,'%.2f (last60 %.2f) %.1f cm mirror %d'%(q['head_rmse_deg'],q['last60_rmse_deg'],q['xy_rmse_cm'],q['mirror_seeds']),flush=True)
tag='_'.join(RUNS)
pd.DataFrame(rows).round(4).to_csv(OUT+f'/ekf_rs_summary_{tag}.csv',index=False)
pd.DataFrame(pose).round(4).to_csv(OUT+f'/rs_start_pose_{tag}.csv',index=False)
