# audit Part A: pose_levels split/values, s_meas dB vs mW
import numpy as np, pandas as pd
R='research/pol_heading_causal_20261221/'
L=pd.read_csv(R+'P0/runs/pose_levels/pose_levels_899.csv',float_precision='round_trip')
P=pd.read_csv('deliverables/AWPL_3ZONE_GITHUB_20261210/payload/results/predictions.csv',float_precision='round_trip')
M=pd.read_csv('artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/research/awpl_station_sweep_eq5_20261209/data/station_sweep_points.csv',float_precision='round_trip')
print('rows',len(L),len(P),len(M)); print(L.split.value_counts().to_dict())
L['sweep']=L.station; print('sweeps per split',L.groupby('split').station.nunique().to_dict(),'blocks',L.groupby('split').physical_block.nunique().to_dict(), 'blocks crossing', int((L.groupby('physical_block').split.nunique()>1).sum()))
k=['station','rf_dir']
a=L.merge(P,on=k,suffixes=('','_p'),validate='1:1'); print('merged',len(a),'split mismatch',int((a.split!=a.split_p).sum()),'block mismatch',int((a.physical_block!=a.physical_block_p).sum()),'same row order',bool((L[k].values==P[k].values).all()))
print('max|s_L6-pred.s_meas|',(a.s_L6-a.s_meas).abs().max(),'max|s_L4-q|',(a.s_L4-a.q).abs().max())
b=L.merge(M,on=k,suffixes=('','_m'),validate='1:1'); print('vs points: max|s_L6-s_meas|',(b.s_L6-b.s_meas).abs().max(),'max|s_L5-s_sim|',(b.s_L5-b.s_sim).abs().max(),'x,y,psi max diff',(b.x_m-b.x_m_m).abs().max(),(b.y_m-b.y_m_m).abs().max(),(b.psi_deg-b.psi_deg_m).abs().max())
print('yaw_source',M.yaw_source.value_counts().to_dict())
for x,y in (('s_L3','s_L4'),('s_L4','s_L5'),('s_L5','s_L6'),('s_L4','s_L6')): print(x,y,'rms',np.sqrt(((L[x]-L[y])**2).mean()),'max',(L[x]-L[y]).abs().max())
# s_meas two ways
T=pd.read_csv('meas_ffd_ekf_results/phase1_inputs/bc2/station_sweep/DATA_FUSION_20261206/rf_probes_r5.csv',usecols=['new_name','rf_dir','txn','txn_ok','probe','route','fp_dbm'])
print('probe rows',len(T)); T=T[(T.probe!='POLL')&(T.txn_ok==1)]
g=T.groupby(['new_name','rf_dir','txn','route']).fp_dbm
db=g.mean().unstack().dropna(); mw=g.agg(lambda v: 10*np.log10(np.mean(10**(v/10)))).unstack().dropna()
s=lambda D: np.tanh((D.A-D.B)*np.log(10)/20)
t=pd.DataFrame(dict(s_db=s(db),s_mw=s(mw))).reset_index()
print('txn n',len(t),'txn-level rms(db-mw)',np.sqrt(((t.s_db-t.s_mw)**2).mean()),'max',(t.s_db-t.s_mw).abs().max())
p=t.groupby(['new_name','rf_dir']).agg(s_db=('s_db','mean'),s_mw=('s_mw','mean'),sd_db=('s_db','std'),n=('s_db','size')).reset_index().merge(P[k+['s_meas','epoch_n','epoch_sd']],left_on=['new_name','rf_dir'],right_on=k,validate='1:1')
print('poses',len(p),'max|s_db-s_meas|',(p.s_db-p.s_meas).abs().max(),'rms',np.sqrt(((p.s_db-p.s_meas)**2).mean()),'| max|s_mw-s_meas|',(p.s_mw-p.s_meas).abs().max(),'rms',np.sqrt(((p.s_mw-p.s_meas)**2).mean()))
print('pose rms(db-mw)',np.sqrt(((p.s_db-p.s_mw)**2).mean()),'max',(p.s_db-p.s_mw).abs().max(),'epoch_n mismatch',int((p.n!=p.epoch_n).sum()),'max|sd-epoch_sd| ddof1',(p.sd_db-p.epoch_sd).abs().max(),'n med/min/max',p.n.median(),p.n.min(),p.n.max(),'sd median',p.sd_db.median())
# pose-level meas_A/B recompute (finding 8)
s2=np.tanh((M.meas_A_dbm-M.meas_B_dbm)*np.log(10)/20); print('pose-level dBm recompute: sign mismatches',int((np.sign(s2)!=np.sign(M.s_meas)).sum()),'rms',np.sqrt(((s2-M.s_meas)**2).mean()))
