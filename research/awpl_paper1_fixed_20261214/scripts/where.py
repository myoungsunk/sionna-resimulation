import os,sys,pickle,numpy as np,pandas as pd
R2={};R1={}
for f in ('/home/user/work/r30w/route_start_times_fd350ad.csv','/home/user/work/code_r30/short_routes/route_start_times.csv'):
    for _,r in pd.read_csv(f).iterrows(): R2.setdefault(r.run,r.r2_mono); R1.setdefault(r.run,r.r1_mono)
for run in ['b_loop3_rf','C2','B','b_seam055_rf','c2a_rf','c2s_rf','c2t_rf','c2orig_rf']:
    m=pickle.load(open(f'/home/user/work/r30w/zeta/rec_{run}.pkl','rb'))['meta']; Tr=m['Tr']
    def at(t): i=np.searchsorted(Tr.t,t); i=min(i,len(Tr)-1); return Tr.x.iloc[i],Tr.y.iloc[i],np.rad2deg(Tr.yaw.iloc[i])
    s=f"{run}: eval t0 {m['t0']-Tr.t.min():+.1f}s pos %.2f,%.2f yaw %.0f"%at(m['t0'])
    if run in R2: s+=f" | R2 {R2[run]-Tr.t.min():+.1f}s pos %.2f,%.2f yaw %.0f"%at(R2[run])
    if run in R1 and np.isfinite(R1[run]): s+=f" | R1 {R1[run]-Tr.t.min():+.1f}s pos %.2f,%.2f"%at(R1[run])[:2]
    print(s, '| dur %.0f'%(m['t1']-m['t0']))
