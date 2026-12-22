import os,sys,numpy as np,pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); A=r'D:/SLAM_bot/meas_ffd_ekf_results/phase1_inputs'
os.environ.update(BC2_ROOT=A+'/bc2',WORK=HERE+'/work',EQ5_DATA=r'D:/SLAM_bot/artifacts/AWPL_STATION_SWEEP_EQ5_20261209/data'); sys.path.insert(0,A+'/analysis'); sys.dont_write_bytecode=True
from model import *
print(T.columns.tolist(), len(T))
M=Model(ST,'M4'); out=[]
for kind in ('insample','loso'):
    num=den=0; rs=[]; rr=[]
    for i,r in ST.iterrows():
        Mi=M if kind=='insample' else Model(ST.drop(i).reset_index(drop=True),'M4')
        tt=T[(T.new_name==r.station)&(T.ok==1)].sort_values(['rf_dir','txn'])
        e=tt.s.values-Mi.hs(tt.dx.values+AXd,np.deg2rad(tt.psi_deg.values))[0]
        rs.append(np.corrcoef(e[:-1],e[1:])[0,1])
        v=tt.rng.values; ok=(v>0.5)&(v<15); er=v[ok]-(np.sqrt(tt.dx.values[ok]**2+tt.dy.values[ok]**2+1.568**2)+0.8431+0.3051*np.hypot(tt.dx.values[ok],tt.dy.values[ok])/np.sqrt(tt.dx.values[ok]**2+tt.dy.values[ok]**2+1.568**2))
        rr.append(np.corrcoef(er[:-1],er[1:])[0,1])
    c=np.array(rs); cr=np.array(rr)
    print(kind,'s txn-level lag1 over station sequence: mean %.3f median %.3f -> kappa(mean) %.2f'%(c.mean(),np.median(c),(1+c.mean())/(1-c.mean())),'| range lag1 mean %.3f -> kappa %.2f'%(cr.mean(),(1+cr.mean())/(1-cr.mean())))
