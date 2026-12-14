import pandas as pd,numpy as np,sys
sys.path.insert(0,'/home/user/work/code_r30')
SS='/home/user/work/stage/inputs/station_sweep/DATA_FUSION_20261206/'
P=pd.read_csv(SS+'rf_probes_r5.csv',encoding='utf-8-sig')
T=P.groupby(['new_name','rf_dir','txn']).agg(leg=('pair_leg','first'),rng=('range_direct_m','first'),ok=('txn_ok','first'),
   fd=('fw_delta_b_minus_a_m','first')).reset_index()
P2=P[P.probe!='POLL'].copy(); P2['mw']=10**(P2.fp_dbm/10)
pw=P2.groupby(['new_name','rf_dir','txn','route']).mw.mean().unstack(); T=T.merge(pw.reset_index(),on=['new_name','rf_dir','txn'])
T=T[(T.rng>0.5)&(T.rng<15)]
T['own_strong']=np.where(T.leg=='A',T.A>T.B,T.B>T.A)
# per pose medians
g=T.groupby(['new_name','rf_dir','leg']).rng.median().unstack()
d=(g.B-g.A).dropna(); print('pose-level median(B)-median(A) m: n %d mean %.4f median %.4f std %.4f'%(len(d),d.mean(),d.median(),d.std()))
# within-pose std per leg
s=T.groupby(['new_name','rf_dir','leg']).rng.std().unstack(); print('within-pose std median A %.4f B %.4f'%(s.A.median(),s.B.median()))
# by station
st=T.groupby(['new_name','leg']).rng.median().unstack(); st['d']=st.B-st.A; print(st.d.describe().round(4))
# strong vs weak own port
T2=T.merge(g.mean(axis=1).rename('pm').reset_index(),on=['new_name','rf_dir'])
T2['e']=T2.rng-T2.pm
print(T2.groupby(['leg','own_strong']).e.agg(['count','mean','std']).round(4))
print('fw_delta_b_minus_a describe',T.fd.describe().round(4).to_dict())
