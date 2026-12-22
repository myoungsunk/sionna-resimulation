import sys, numpy as np, pandas as pd
sys.path.insert(0,'.')
from meas_ffd_forward import load_forward, RT_ANCHOR
K='artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git'
fw=load_forward('deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip','deliverables/AWPL_3ZONE_GITHUB_20261210/payload',bank41=(),bank257=(K+'/LP_plus45_bank.npz',K+'/LP_minus45_bank.npz'))
q=lambda x,y,deg: fw.bank.q_map(np.column_stack((x,y,np.radians(deg))).astype(float),RT_ANCHOR)
R=pd.read_csv('research/pol_heading_causal_20261221/P6/results/residuals.csv',low_memory=False)
body={'B':0.008,'C2':0.163,'A1_R19B':-0.088,'A2_R19B':0.104,'A2_R20':-0.236,'C2S_R20':-0.419,'S1_R18':-0.231,'S2_R18':-1.787}
for run,z in R.groupby('run',sort=False):
    z=z[np.isfinite(z.s6)]; f=lambda D,zz=z: zz.s6.values-q(zz.x.values,zz.y.values,np.degrees(zz.yaw.values)+D)
    e0=f(0); o={D:np.sqrt(np.mean(f(D)**2)) for D in (-4,4)}; eb=f(body[run])
    zs=z.iloc[::3]; DG=np.arange(-44,44.1,2.0); v=np.array([np.mean(f(D,zs)**2) for D in DG]); k=DG[v.argmin()]; DF=np.arange(k-2,k+2.1,.5); vf=np.array([np.mean(f(D)**2) for D in DF]); j=vf.argmin()
    print(run,len(z),'s3 diff %.1e'%np.nanmax(np.abs(e0-(z.s6-z.s3).values)),'rmse0 %.3f'%np.sqrt(np.mean(e0**2)),' '.join('%+d:%.3f'%(D,x) for D,x in o.items()),'body %.3f bias %.3f->%.3f'%(np.sqrt(np.mean(eb**2)),e0.mean(),eb.mean()),'| fit D %.1f expl %.3f'%(DF[j],1-vf[j]/np.mean(e0**2)),flush=True)
