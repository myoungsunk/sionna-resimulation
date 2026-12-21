"""Candidate definitions for reviewer §7: 131.18 min pure RF txn time, 282.76 min RF work, 8.79 s/pose, 12.85 min/station."""
import pandas as pd, numpy as np
from pathlib import Path
O = Path(__file__).resolve().parent.parent/'out'
C6 = Path('/home/user/sionna-resimulation/research/awpl_c6_range_error_20261217')
F = pd.read_csv(O/'r5_files.csv'); T = pd.read_csv(O/'r5_txn.csv')
v = pd.read_csv(O/'caltime_valid_poses.csv').rename(columns={'station_y':'station'}).drop(columns=['path'],errors='ignore')  # 895 valid poses with (campaign, station, rf_dir)
pol = pd.read_csv(C6/'inputs/polarization.csv'); rk = pd.read_csv(C6/'inputs/range_for_kappa.csv')
sw = pd.read_csv(C6/'calibration/sweeps_26.csv')
v = v.merge(F[['campaign','station','attempt','path','point_start_us','point_ready_us','last_esp_us']].rename(columns={'attempt':'rf_dir'}),
            on=['campaign','station','rf_dir'], how='left', suffixes=('','_f'))
assert v.path.notna().all() and len(v) == 895
tx = T.groupby('path').agg(b0=('begin','min'), e1=('end','max'), n_res=('txn','size'))
v = v.join(tx, on='path')
v['span_all_txn_s'] = (v.e1 - v.b0)/1e6
v['pointstart_to_last_s'] = (v.last_esp_us - v.point_start_us)/1e6
v['pointstart_to_lasttxn_s'] = (v.e1 - v.point_start_us)/1e6
# retained txns only
Tm = T.merge(v[['pose_row','path']], on='path')
for nm, keep in [('pol', pol), ('rng', rk)]:
    k = Tm.merge(keep[['pose_row','txn']].drop_duplicates(), on=['pose_row','txn'])
    g = k.groupby('pose_row').agg(b=('begin','min'), e=('end','max'))
    v = v.join(((g.e-g.b)/1e6).rename(f'span_kept_{nm}_s'), on='pose_row')
R = {}
for c in ['span_all_txn_s','span_kept_pol_s','span_kept_rng_s','pointstart_to_lasttxn_s','pointstart_to_last_s']:
    R[c+'_sum_min'] = v[c].sum()/60; R[c+'_mean_s'] = v[c].mean()
# all attempt files in the 26 adopted sweeps (incl. failed/R2 attempts not in the 895)
F['new_name'] = 'R5/' + F.campaign + '/' + F.station
Fa = F[F.new_name.isin(sw.station)].join(tx, on='path')
R['files_in_adopted_sweeps'] = len(Fa)
Fa['ps_to_last_s'] = (Fa.last_esp_us - Fa.point_start_us)/1e6
Fa['txn_span_s'] = (Fa.e1 - Fa.b0)/1e6
R['adopted_all_files_ps_to_last_sum_min'] = Fa.ps_to_last_s.sum()/60
R['adopted_all_files_txn_span_sum_min'] = Fa.txn_span_s.sum()/60
# per-sweep span of RF activity counted only while RF runs: sum over poses; also first PS->last esp within sweep
for k, val in R.items(): print(f'{k:45s} {val:.4f}' if isinstance(val, float) else f'{k:45s} {val}')
v.to_csv(O/'caltime_valid_poses_txn.csv', index=False); pd.Series(R).to_csv(O/'caltime_candidates.csv')
