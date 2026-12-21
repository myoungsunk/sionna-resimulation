"""Reconcile reviewer §7 calibration-time figures with R5 pose timing (ludwyz sweep_pose_times.csv)."""
import pandas as pd, numpy as np
from pathlib import Path
O = Path(__file__).resolve().parent.parent/'out'
C6 = Path('/home/user/sionna-resimulation/research/awpl_c6_range_error_20261217')
d = pd.read_pickle(O/'lfs/sweep_txn.pkl')
t = pd.read_csv(O/'ludwyz/sweep_pose_times.csv')
sw = pd.read_csv(C6/'calibration/sweeps_26.csv')
poses = pd.read_csv(C6/'inputs/poses.csv')
d['campaign'] = d.new_name.str.split('/').str[1]; d['station'] = d.new_name.str.split('/').str[2]
pg = d.groupby(['new_name','campaign','station','rf_dir']).agg(psi=('psi_deg','first'), n=('txn','size')).reset_index()
pg = pg[pg.new_name.isin(sw.station)]
m = pg.merge(t, left_on=['campaign','station','rf_dir'], right_on=['campaign','station','attempt'], how='left')
m['span_s'] = (m.t1_us - m.t0_us)/1e6
# match the 895 valid poses by (station, psi)
poses['psi_r'] = poses.psi_deg.round(3); m['psi_r'] = m.psi.round(3)
v = poses.merge(m, left_on=['station','psi_r'], right_on=['new_name','psi_r'], how='left')
print('adopted-sweep poses in sweep_txn:', len(pg), ' valid poses:', len(poses), ' matched with timing:', v.span_s.notna().sum(), ' dup:', v.pose_row.duplicated().sum())
print('valid poses: status', v.status.value_counts().to_dict(), ' n_result', v.n_result.describe()[['min','50%','max']].to_dict())
r = {}
r['sum_span_valid_min'] = v.span_s.sum()/60
r['mean_span_valid_s'] = v.span_s.mean(); r['median_span_valid_s'] = v.span_s.median()
r['sum_span_adopted_all_min'] = m.span_s.sum()/60; r['n_adopted_poses'] = len(m)
# per-sweep RF work span: first pose t0 -> last pose t1 (within boot) over valid poses
st = v.groupby(['new_name','boot']).agg(t0=('t0_us','min'), t1=('t1_us','max'), n=('pose_row','size')).reset_index()
st['dur_min'] = (st.t1-st.t0)/6e7
print(st.to_string())
r['sum_sweep_span_valid_min'] = st.dur_min.sum(); r['per_physical_station_min(22)'] = st.dur_min.sum()/22; r['per_sweep_min(26)'] = st.dur_min.sum()/26
# reviewer-number back-solves
r['reviewer_8.79s_x895_min'] = 8.79*895/60; r['reviewer_282.76/895_s'] = 282.76*60/895; r['reviewer_282.76/26_min'] = 282.76/26
r['corridor_m'] = sw.dx.max()-sw.dx.min()
dxs = np.sort(sw.dx.values); r['physical_stations_0.05m'] = int(1+(np.diff(dxs)>=0.05).sum())
r['txn_per_valid_pose'] = len(pd.read_csv(C6/'inputs/polarization.csv'))/len(poses)
for k, val in r.items(): print(f'{k:35s} {val}')
pd.Series(r).to_csv(O/'caltime_summary.csv'); st.to_csv(O/'caltime_per_sweep.csv', index=False); v.to_csv(O/'caltime_valid_poses.csv', index=False)
