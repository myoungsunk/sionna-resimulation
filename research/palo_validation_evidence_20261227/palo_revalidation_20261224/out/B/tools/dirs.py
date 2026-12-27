import pandas as pd
P=pd.read_csv('work/stage/eq5/station_sweep_points.csv'); P['i']=(P.nominal_deg/10).round().astype(int)
assert (P.nominal_deg==10*P.i).all(); num=P.rf_dir.str.extract(r'^P(\d+)')[0].astype(int)
print('i range',P.i.min(),P.i.max(),'dup (station,i):',P.duplicated(['station','i']).sum(),'rf_dir number-1 != i:',(num-1!=P.i).sum(),'retry names',P.rf_dir.str.contains('_R').sum())
print(P[P.rf_dir.str.contains('_R')][['station','rf_dir','nominal_deg']].to_string()); d=P.psi_deg-P.nominal_deg
print('psi-nominal: median %.2f min %.2f max %.2f'%(d.median(),d.min(),d.max()))
R=[dict(station=s,n=len(g),missing_index=' '.join(map(str,sorted(set(range(36))-set(g.i)))),**{f'n_start{k}':g.i[g.i%4==k].nunique() for k in range(4)}) for s,g in P.groupby('station')]
R=pd.DataFrame(R); R.to_csv('direction_coverage_36.csv',index=False); print(R.to_string())
