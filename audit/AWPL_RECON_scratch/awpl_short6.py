"""AWPL 12-11 스냅숏 필터(M4 현장 프로파일, 고정 kappa)를 짧은 주행 6개에 적용. 입력은 phase2_short_cache(읽기만)."""
import os,sys,json,numpy as np,pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); A=r'D:/SLAM_bot/meas_ffd_ekf_results/phase1_inputs'; C=r'D:/SLAM_bot/meas_ffd_ekf_results/phase2_short_cache'
os.environ.update(BC2_ROOT=A+'/bc2',WORK=HERE+'/work',EQ5_DATA=r'D:/SLAM_bot/artifacts/AWPL_STATION_SWEEP_EQ5_20261209/data'); sys.path.insert(0,A+'/analysis'); sys.dont_write_bytecode=True
from v5common import *
SPAN=json.load(open(C+'/short_routes_export_report.json',encoding='utf8'))['runs']; ONE=np.ones(3); rows=[]
for run in ['A1_R19B','A2_R19B','A2_R20','C2S_R20','S1_R18','S2_R18']:
    X=pd.read_csv(f'{C}/{run}/rf_txn_{run}.csv'); U=pd.read_csv(f'{C}/{run}/controls.csv').sort_values('t'); Tr=pd.read_csv(f'{C}/{run}/truth.csv').dropna(subset=['x','y','yaw']).sort_values('t'); Tr['yaw']=np.unwrap(Tr.yaw)
    if 't' not in X: X['t']=X.t_begin_mono_ns*1e-9
    X=X[X.ok==True].sort_values('t').copy(); X.loc[X.pair_leg!='A','range_direct_m']=np.nan
    q=SPAN[run]['rf_control_reference_overlap_s']; a,b=float(q['start']),float(q['end'])
    for name,arm,mk,kw in [('H0','H0','M4',{}),('H1 kr1','H1','M4',{}),('H1 kr7.16','H1','M4',dict(kappa_r=7.16)),
         ('H2 M4 kap8.76 kr7.16','H2','M4',dict(kappa_s=8.76,kappa_r=7.16)),('H2 M4 kap8.76 kr1','H2','M4',dict(kappa_s=8.76)),('H2 M4 kap1 kr1','H2','M4',{}),('H2 M5 kap8.76 kr7.16','H2','M5',dict(kappa_s=8.76,kappa_r=7.16))]:
        per,ex,tr,(tt,eh)=run_ekf5(U=U,X=X,Tr=Tr,model=Model4(ST,mk,'elev'),arm=arm,t0=a,t1=b,rss=ZS[mk],rrr=RR['elev'],dyf=ONE,variant='A',**kw)
        rows.append(dict(run=run,cfg=name,head_med=per.head_rmse.median(),head_pooled=np.sqrt((eh**2).mean()),xy_med_cm=100*per.xy_rmse.median(),nees3=per.nees3.median(),mirror=int(per.mirror.sum()),n=len(tt)))
        print(rows[-1]['run'],name,'med %.2f pooled %.2f xy %.1f nees %.1f n %d'%tuple(rows[-1][k] for k in ('head_med','head_pooled','xy_med_cm','nees3','n')),flush=True)
R=pd.DataFrame(rows); R.round(3).to_csv(HERE+'/awpl_short6.csv',index=False)
print(R.pivot(index='cfg',columns='run',values='head_med').round(2).assign(mean=lambda d:d.mean(1).round(2)).to_string())
