import sys; sys.path.insert(0,'/home/user/w/rx/research/awpl_rxlevel_recal_mw_20261213'); sys.path.insert(0,'/home/user/w/v2/c6x/code')
from recal import *; import pandas as pd; from calib import *
d=pd.read_csv('/home/user/w/tp/rf_probes_r5.csv',encoding='utf-8-sig',low_memory=False); print(d.probe.value_counts().to_dict(), d.new_name.nunique(), d.fp_dbm.describe().round(1).to_dict(), d.rx_dbm.describe().round(1).to_dict())
q=d[(d.txn_ok==1)&(d.probe!='POLL')&d.fp_dbm.notna()&d.rx_dbm.notna()].copy(); x0r,wr,_,_,_,sr,_=PARAMETERS['PRIMARY']
raw=lambda c: np.where(c>-88,(c-2.3334*88)/3.3334,c)
q['fp_dbm']=raw(q.fp_dbm.to_numpy()); q['rx_dbm']=raw(q.rx_dbm.to_numpy())
q['fp']=fp_recal(q.fp_dbm.to_numpy(),q.rx_dbm.to_numpy(),'PRIMARY'); q['tot']=np.interp(q.rx_dbm,fwd(INPUT_GRID,x0r,wr,sr),INPUT_GRID)
g=q.groupby(['new_name','rf_dir','txn','ctrl'])[['fp','tot','fp_dbm','rx_dbm']].mean().unstack('ctrl').dropna()
s=lambda c:np.tanh((g[c][1]-g[c][0])*np.log(10)/20)
r=pd.DataFrame(dict(s_fp=s('fp'),s_tot=s('tot'),s_rx=s('rx_dbm'))).reset_index(); print(len(r)); k=r.groupby(['new_name','rf_dir'])[['s_fp','s_tot','s_rx']].agg(['mean','std','count'])
# map rf_dir -> pose via published PRIMARY points
P=pd.read_csv('/home/user/w/rx/research/awpl_rxlevel_recal_mw_20261213/out/station_sweep_points_recal.csv'); m=P.merge(k['s_fp'][['mean','count']].reset_index(),left_on=['station','rf_dir'],right_on=['new_name','rf_dir'],how='left'); print('matched',m['mean'].notna().sum(),len(m),'max diff',(m['mean']-m.s_PRIMARY).abs().max(), 'median',(m['mean']-m.s_PRIMARY).abs().median())
r.to_csv('/home/user/w/tp/sweep_txn.csv',index=False)
