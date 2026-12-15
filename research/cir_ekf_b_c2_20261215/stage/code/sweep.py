import pandas as pd, numpy as np
import os
SS=os.environ.get('BC2_ROOT','../../data/b_c2_r13_20261211')+'/station_sweep/DATA_FUSION_20261206/'
XA,YA=5.3586,0.0156   # anchor (P012 station 0 deg spot), sweep/map frame
def build():
    P=pd.read_csv(SS+'rf_probes_r5.csv',encoding='utf-8-sig')
    P=P[P.probe!='POLL'].copy(); P['mw']=10**(P.fp_dbm/10)
    g=P.groupby(['new_name','rf_dir','txn'])
    T=g.apply(lambda q: pd.Series(dict(pA=q.mw[q.route=='A'].mean(),pB=q.mw[q.route=='B'].mean(),
        rng=q.range_direct_m.iloc[0],ok=q.txn_ok.iloc[0])),include_groups=False).reset_index()
    T=T.dropna(subset=['pA','pB']); T['s']=(T.pA-T.pB)/(T.pA+T.pB)
    Y=pd.read_csv(SS+'yaw_points.csv',encoding='utf-8-sig')[['attempt','rf_dir','psi_deg','x0_m','y0_cm','station_id','rf_usable','centre_weight']]
    T=T.merge(Y,left_on=['new_name','rf_dir'],right_on=['attempt','rf_dir'])
    T['dx']=T.x0_m-XA; T['dy']=T.y0_cm/100-YA
    return T
if __name__=='__main__':
    T=build(); T.to_pickle(os.path.join(os.environ.get('WORK','.'),'sweep_txn.pkl'))
    S=pd.read_csv(os.environ.get('EQ5_DATA','../awpl_station_sweep_eq5_20261209/data')+'/station_sweep_points.csv')
    m=T.groupby(['new_name','rf_dir']).s.mean().rename('s_mine').reset_index().merge(S,left_on=['new_name','rf_dir'],right_on=['station','rf_dir'])
    print(len(T),'txn; matched poses',len(m),'max|s_mine-s_meas|',np.abs(m.s_mine-m.s_meas).max().round(4),'psi match',np.abs(m.merge(T.groupby(['new_name','rf_dir']).psi_deg.first().reset_index(),on=['new_name','rf_dir']).eval('psi_deg_x-psi_deg_y')).max() if 'psi_deg_x' in m.merge(T.groupby(['new_name','rf_dir']).psi_deg.first().reset_index(),on=['new_name','rf_dir']).columns else '')
    w=T.groupby(['new_name','rf_dir']).agg(sd_s=('s','std'),n=('s','size'),sd_r=('rng',lambda v: np.std(v[(v>0.5)&(v<15)])))
    print('within-pose per-txn s std median',w.sd_s.median().round(4),'range std median',w.sd_r.median().round(4), 'txn per pose',w.n.median())
