"""AWPL 쪽 12-11 스냅숏 코드(phase1_inputs/analysis)를 고치지 않고 불러 C2/B를 재생. 읽기 전용, 출력은 scratch."""
import os,sys,numpy as np,pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); A=r'D:/SLAM_bot/meas_ffd_ekf_results/phase1_inputs'
os.environ.update(BC2_ROOT=A+'/bc2',WORK=HERE+'/work',EQ5_DATA=r'D:/SLAM_bot/artifacts/AWPL_STATION_SWEEP_EQ5_20261209/data')
sys.path.insert(0,A+'/analysis'); sys.dont_write_bytecode=True
if not os.path.exists(HERE+'/work/sweep_txn.pkl'):
    import sweep; sweep.build().to_pickle(HERE+'/work/sweep_txn.pkl')
from v5common import *   # Model4, RR, ZS, DYF, KAP, run_ekf5, load_run
print('stations',len(ST),'KAP(driving)',{k:round(v,2) for k,v in KAP.items()},'RHO',{k:round(v,3) for k,v in RHO.items()},'DYF',DYF.round(3),'ZS M4',ZS['M4'].round(4),'sqrt',np.sqrt(ZS['M4']).round(3),'RR elev sqrt',np.sqrt(RR['elev']).round(3))
print('elev coef',Model4(ST,'M4','elev').c.round(4))
# 정지 sweep 잔차의 lag-1 (pose 순서, station 안): M4 in-sample
r1=[]
for st,g in S.groupby('station'):
    g=g.sort_values('psi_deg'); e=g.s_meas.values-Model(ST,'M4').hs(g.dx_m.values+AXd,np.deg2rad(g.psi_deg.values))[0]; r1.append(np.corrcoef(e[:-1],e[1:])[0,1])
print('static in-sample pose-order lag1 per station: median %.3f mean %.3f'%(np.median(r1),np.mean(r1)))
ONE=np.ones(3); rows=[]; TS=pd.read_csv(r'C:/Users/Myoungsun Kim/Obsidian Vault/03_Research/EKF/awpl/figures/ekf_results_20261214/ekf_timeseries_Zigzag.csv')
PS=pd.read_csv(r'C:/Users/Myoungsun Kim/Obsidian Vault/03_Research/EKF/awpl/figures/ekf_results_20261214/rmse_per_seed.csv')
for run in sys.argv[1].split(','):
    U,Tr,X=load_run(run); segs=dict((s,(a,b)) for s,a,b in segments(run,X,Tr)); a,b=segs['full']; starts={'P01':a}
    if run=='C2':
        g0=TS.iloc[0]; q=Tr[Tr.t<a+150]; j=np.argmin(np.hypot(q.x-(g0.dx_gt_m+AXd),q.y-(g0.dy_gt_m+AYd))); tv=q.t.iloc[j]; starts['vertex']=tv
        print('vertex t-a %.1f s, pos err %.4f m, truth yaw %.3f vs stored GT %.3f deg; stored span %.1f s, mine %.1f s'%(tv-a,np.hypot(q.x.iloc[j]-(g0.dx_gt_m+AXd),q.y.iloc[j]-(g0.dy_gt_m+AYd)),np.degrees(q.yaw.iloc[j]),g0.yaw_gt_deg,TS.t_s.iloc[-1],b-tv))
    for sn,t0 in starts.items():
        for name,arm,kw in [('H0','H0',{}),('H1 kr1','H1',{}),('H1 kr7.16','H1',dict(kappa_r=7.16)),
              ('H2 M4 kapDrive dyfDrive kr1 (12-11)','H2',dict(kappa_s=KAP[run],dyf=DYF)),
              ('H2 M4 kap7.80 dyfOff kr1','H2',dict(kappa_s=7.80,dyf=ONE)),
              ('H2 M4 kap8.76 dyfOff kr1','H2',dict(kappa_s=8.76,dyf=ONE)),
              ('H2 M4 kap8.76 dyfOff kr7.16','H2',dict(kappa_s=8.76,dyf=ONE,kappa_r=7.16)),
              ('H2 M4 kap1 dyfOff kr1','H2',dict(kappa_s=1.0,dyf=ONE)),
              ('H2 M5 kap8.76 dyfOff kr1','H2m5',dict(kappa_s=8.76,dyf=ONE))]:
            mk='M5' if arm=='H2m5' else 'M4'; ar='H2' if arm=='H2m5' else arm; k=dict(dyf=DYF,kappa_s=1.0); k.update(kw)
            per,ex,tr,(tt,eh)=run_ekf5(U=U,X=X,Tr=Tr,model=Model4(ST,mk,'elev'),arm=ar,t0=t0,t1=b,rss=ZS[mk],rrr=RR['elev'],variant='A',**k)
            rows.append(dict(run=run,start=sn,cfg=name,head_med=per.head_rmse.median(),head_pooled=np.sqrt((eh**2).mean()),xy_med_cm=100*per.xy_rmse.median(),nees3=per.nees3.median(),mirror=int(per.mirror.sum()),rej_s=ex['rej_s'],n=len(tt)))
            print(rows[-1],flush=True)
            if run=='C2' and sn=='vertex' and name=='H0':
                st=PS[(PS.route=='Zigzag')&(PS.arm=='H0')].sort_values('seed'); print('  stored H0 per-seed vs mine: max abs diff %.3f deg (stored median %.3f, mine %.3f)'%(np.abs(st.head_rmse_deg.values-per.head_rmse.values).max(),st.head_rmse_deg.median(),per.head_rmse.median()))
    pd.DataFrame(rows).round(3).to_csv(HERE+f'/awpl_replay_{sys.argv[1].replace(",","_")}.csv',index=False)
