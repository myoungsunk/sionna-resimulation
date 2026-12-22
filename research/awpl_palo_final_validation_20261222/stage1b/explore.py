import sys,numpy as np,pandas as pd
C6=sys.argv[1]
P=pd.read_csv(f'{C6}/inputs/poses.csv'); T=pd.read_csv(f'{C6}/inputs/polarization.csv')
n=P[P.station=='R5/campaign_p012/P001']
print(n[['pose_row','psi_deg','s_PRIMARY']].to_string())
t=T[T.pose_row.isin(n.pose_row)]
print('txn',len(t), t.groupby('pose_row').size().describe())
g=t.groupby('pose_row').s
m=pd.DataFrame(dict(mean=g.mean(),tanh_mean_atanh=np.tanh(g.apply(lambda v: np.arctanh(v).mean())),med=g.median()))
m['pose']=n.set_index('pose_row').s_PRIMARY
for c in ['mean','tanh_mean_atanh','med']: print(c, np.abs(m[c]-m.pose).max())
print(len(T), T.groupby('pose_row').size().sum())
