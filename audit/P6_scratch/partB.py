# audit Part B(b): independent recompute. Run from D:\SLAM_bot
import sys, numpy as np, pandas as pd
R='research/pol_heading_causal_20261221/P6/results/'
d=pd.read_csv(R+'residuals.csv',float_precision='round_trip'); M=pd.read_csv(R+'run_metrics.csv')
def my_acf(t,e,K):
    dt=np.median(np.diff(t)); sl=np.rint((t-t[0])/dt).astype(int); x=np.full(sl[-1]+1,np.nan); x[sl]=e-e.mean(); v=np.nanmean(x**2)
    r=[1.]
    for k in range(1,K+1):
        p=x[k:]*x[:-k]; r.append(np.nanmean(p)/v if np.isfinite(p).any() else np.nan)
    return np.array(r),sl
def geyer(r,n,w=True):
    s=0;k=1;r=np.nan_to_num(r)
    while k+1<len(r) and r[k]+r[k+1]>0:
        s+=((1-k/n)*r[k]+(1-(k+1)/n)*r[k+1]) if w else r[k]+r[k+1]; k+=2
    return n/(1+2*s),k
print('run n bias sd rmse | lag1_time lag1_pearson_adj lag1_index | P6: n bias rmse lag1 | slot_same tau1e neff_geyer neff_geyer_unw neff_firstneg neff_ar1 | P6 neff_acf neff_ar1 tau')
for run,g in d.groupby('run',sort=False):
    t=g.t.to_numpy(); e=g.e63.to_numpy(); n=len(e); r,sl=my_acf(t,e,(len(e))//2)
    adj=np.flatnonzero(np.abs(np.diff(t)-.3)<.05); pear=np.corrcoef(e[adj],e[adj+1])[0,1]; idx=np.corrcoef(e[:-1],e[1:])[0,1]
    tau=(np.argmax(r[1:]<np.exp(-1))+1)*.3
    rr=np.nan_to_num(r); fn=np.argmax(rr[1:]<0)+1; nfn=n/(1+2*rr[1:fn].sum())
    m=M[(M.run==run)&(M.residual=='e63')].iloc[0]
    print(run,n,round(e.mean(),4),round(e.std(ddof=1),4),round(np.sqrt((e**2).mean()),4),'|',round(r[1],4),round(pear,4),round(idx,4),'|',m.n,round(m.bias,4),round(m.rmse,4),round(m.lag1,4),'|',bool((sl==g.slot.to_numpy()).all()),round(tau,1),round(geyer(r,n)[0],1),round(geyer(r,n,False)[0],1),round(nfn,1),round(n*(1-r[1])/(1+r[1]),1),'|',round(m.neff_acf,1),round(m.neff_ar1,1),m.tau_1e_s, 'missing slots',sl[-1]+1-n,'cut_s',geyer(r,n)[1]*.3,m.acf_cut_s)
# raw check of s6
I='meas_ffd_ekf_results/phase1_inputs/'; S='meas_ffd_ekf_results/phase2_short_cache/'
for run in d.run.unique():
    rf=pd.read_csv(I+f'bc2/ekf_export/rf_txn_{run}.csv') if run in('B','C2') else pd.read_csv(S+f'{run}/rf_txn_{run}.csv')
    t=rf.t_begin_mono_ns*1e-9; g=d[d.run==run].merge(rf.assign(t_raw=t)[['txn','s','t_raw','fp_A_dbm','fp_B_dbm']],on='txn',validate='1:1')
    s_re=np.tanh((g.fp_A_dbm-g.fp_B_dbm)*np.log(10)/20)
    print(run,'raw rows',len(rf),'valid s',int(rf.s.notna().sum()),'in residuals',len(g),'max|s6-s|',(g.s6-g.s).abs().max(),'max|t-t_raw|',(g.t-g.t_raw).abs().max(),'max|s - tanh(fpA-fpB)|',(g.s-s_re).abs().max(),'dt med/max',np.median(np.diff(t[rf.s.notna()])),np.diff(t[rf.s.notna()]).max())
# full recompute for S1_R18 and B(L5) with the shared forward library (not P6 code)
sys.path.insert(0,'.')
from meas_ffd_forward import load_forward,_fp_tx0_swapped,RT_ANCHOR,REAR0,LAT0
from pathlib import Path
K=Path('artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git')
fw=load_forward('deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip','deliverables/AWPL_3ZONE_GITHUB_20261210/payload',bank41=(),bank257=(K/'LP_plus45_bank.npz',K/'LP_minus45_bank.npz'))
for run in ('S1_R18','A2_R20'):
    rf=pd.read_csv(S+f'{run}/rf_txn_{run}.csv'); T=pd.read_csv(S+f'{run}/truth.csv').dropna(subset=['t','x','y','yaw']).sort_values('t'); rf=rf[rf.s.notna()]; rf=rf[rf.t.between(T.t.iloc[0],T.t.iloc[-1])]
    st=np.column_stack((np.interp(rf.t,T.t,T.x)+REAR0,np.interp(rf.t,T.t,T.y)+LAT0,np.interp(rf.t,T.t,np.unwrap(T.yaw))))
    e=rf.s.to_numpy()-fw.bank.q_map(st,RT_ANCHOR); g=d[d.run==run]
    print(run,'raw recompute n',len(e),'bias',e.mean(),'rmse',np.sqrt((e**2).mean()),'| csv n',len(g), 'max|e-e63| on common txn',np.abs(pd.Series(e,index=rf.txn.values).reindex(g.txn.values).to_numpy()-g.e63.to_numpy()).max(), 'low_icp_quality frac',T.low_icp_quality.mean() if 'low_icp_quality' in T else None)
RT='artifacts/F6_MEASTRAJ_RT_GITHUB_20261213/data/F6_RF_PACKAGE_MEASTRAJ_20261212/'
for run in ('B','C2'):
    m=pd.read_csv(RT+run+'/RF_MEASUREMENTS.csv'); H=np.load(RT+run+'/H_full.npy'); print(run,'H',H.shape)
    m['s5']=_fp_tx0_swapped(H[...,0]); rf=pd.read_csv(I+f'bc2/ekf_export/rf_txn_{run}.csv')
    z=m.merge(rf[['txn','s']],on='txn',validate='1:1'); s3=fw.bank.q_map(np.column_stack((z.x_map_m,z.y_map_m,np.radians(z.yaw_deg))),RT_ANCHOR)
    g=d[(d.run==run)&d.e65.notna()].merge(z[['txn','s5','s','x_map_m','y_map_m','yaw_deg']],on='txn',validate='1:1')
    print(run,'RT poses',len(m),'matched to csv',len(g),'max|s5 mine-csv|',(g.s5_x-g.s5_y).abs().max(),'max|s_meas(pkg)-rf s|',(z.s_meas-z.s).abs().max(),'pose diff m',np.hypot(g.x-g.x_map_m,g.y-g.y_map_m).max(),
      'RMSE s6-s3(pkg pose, all pkg rows w/ s)',np.sqrt(np.nanmean((z.s-s3)**2)),'RMSE s6-s5',np.sqrt(np.nanmean((z.s-z.s5)**2)),'n',int(z.s.notna().sum()),'| csv same-pose e63 rmse',np.sqrt((g.e63**2).mean()),'e65',np.sqrt((g.e65**2).mean()),'n',len(g))
