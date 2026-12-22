# audit: static within-pose lag-1, independent
import numpy as np, pandas as pd
T=pd.read_csv('meas_ffd_ekf_results/phase1_inputs/bc2/station_sweep/DATA_FUSION_20261206/rf_probes_r5.csv',usecols=['new_name','rf_dir','txn','txn_ok','probe','route','fp_dbm','rx_hw'])
print('txn spacing (rx_hw ticks of first probe per txn, median diff / 499.2e6/128 s):')
f=T.groupby(['new_name','rf_dir','txn']).rx_hw.first().groupby(level=[0,1]).diff().dropna(); print((f.median()/(499.2e6*128)), (f.quantile([.05,.95])/(499.2e6*128)).tolist())
T=T[(T.probe!='POLL')&(T.txn_ok==1)]; D=T.groupby(['new_name','rf_dir','txn','route']).fp_dbm.mean().unstack().dropna(); s=np.tanh((D.A-D.B)*np.log(10)/20).rename('s').reset_index()
K=pd.read_csv('research/pol_heading_causal_20261221/P0/runs/pose_levels/pose_levels_899.csv'); s=s.merge(K[['station','rf_dir','physical_block']],left_on=['new_name','rf_dir'],right_on=['station','rf_dir'])
rows=[]
for (a,b),x in s.groupby(['new_name','rf_dir']):
    k=x.txn.to_numpy(int); y=np.full(k.max()-k.min()+1,np.nan); y[k-k.min()]=x.s-x.s.mean(); v=np.nanmean(y**2)
    if len(x)>=15 and v>0: rows.append((x.physical_block.iloc[0],np.nanmean(y[1:]*y[:-1])/v,len(x)))
r=pd.DataFrame(rows,columns=['blk','r1','n']); print('poses',len(r),'raw lag1 mean over block means',r.groupby('blk').r1.mean().mean(),'with +1/n',(r.r1+1/r.n).groupby(r.blk).mean().mean(),'block-mean sd',(r.r1+1/r.n).groupby(r.blk).mean().std(),'blocks',r.blk.nunique())
