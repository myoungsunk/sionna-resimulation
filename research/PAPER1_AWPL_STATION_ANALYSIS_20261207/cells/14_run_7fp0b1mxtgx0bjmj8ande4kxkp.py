# cell 14 | run run_7fp0b1mxtgx0bjmj8ande4kxkp | status succeeded | admitted 2026-12-07T08:57:18.482Z
# B 포트 거리와 B−A 도착 차가 포트 전력·heading에 따라 달라지는지 확인
# group: range: antenna delay, y-offset 가설, two-port ranging 규칙
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import numpy as np, pandas as pd
U = '/mnt/user-data/uploads/DATA_FUSION_20261206/'
X_NADIR, H = 5.3586, 1.24
cols = ['new_name', 'rf_dir', 'txn', 'txn_ok', 'pair_leg', 'probe', 'route', 'fp_dbm', 'fp_index', 'range_direct_m', 'range_a_direct_m', 'range_b_direct_m', 'fw_delta_b_minus_a_m', 'rx_dt_b_minus_a_m']
pr = pd.read_csv(U + 'rf_probes_r5.csv', low_memory=False, usecols=cols)
yp = pd.read_csv(U + 'yaw_points.csv'); yp = yp[(yp.set == 'new') & (yp.is_retry_dir == 0)][['attempt', 'rf_dir', 'station_id', 'nominal_deg', 'psi_deg', 'x0_m', 'fp_A', 'fp_B', 'fp_D']]
ok = pr[(pr.txn_ok == 1)]
tx = ok.drop_duplicates(['new_name', 'rf_dir', 'txn']).merge(yp, left_on=['new_name', 'rf_dir'], right_on=['attempt', 'rf_dir'])
tx['rho'] = tx.x0_m - X_NADIR; tx['true'] = np.sqrt(H ** 2 + tx.rho ** 2)
near = tx[tx.rho.abs() <= 1.5].copy()
print("transactions within 1.5 m of nadir:", len(near), "| legs:", near.pair_leg.value_counts().to_dict())
q = lambda v, p: float(np.nanquantile(v, p))
# (1) per-port range bias b = range - true, by which port is co-polarized (heading)
near['Dbin'] = pd.cut(near.fp_D, [-40, -10, -3, 3, 10, 40], labels=['A weaker >10 dB', 'A weaker 3-10', 'within 3 dB', 'B weaker 3-10', 'B weaker >10 dB'])
for leg, col in (('A', 'range_a_direct_m'), ('B', 'range_b_direct_m')):
    d = near[near[col].notna()].copy(); d['b'] = d[col] - d['true']
    print(f"\nleg {leg}: b = range - sqrt(h^2+rho^2), h = {H} m, by A-B power difference of the pose")
    print(d.groupby('Dbin', observed=True).agg(txns=('b', 'size'), median=('b', 'median'), p10=('b', lambda v: q(v, .1)), p90=('b', lambda v: q(v, .9)), sd=('b', 'std'), mad=('b', lambda v: float(np.median(np.abs(v - np.median(v))))), share_off_gt_0p3=('b', lambda v: float(np.mean(np.abs(v - np.median(v)) > 0.3)))).round(3).to_string())
# (2) B minus A arrival difference inside one transaction
for c in ('fw_delta_b_minus_a_m', 'rx_dt_b_minus_a_m'):
    d = near[near[c].notna()]
    print(f"\n{c}: n={len(d)} overall median {d[c].median():+.3f} m")
    print(d.groupby('Dbin', observed=True).agg(txns=(c, 'size'), median=(c, 'median'), p10=(c, lambda v: q(v, .1)), p90=(c, lambda v: q(v, .9)), mad=(c, lambda v: float(np.median(np.abs(v - np.median(v)))))).round(3).to_string())
# (3) heading 0 and 90/270, robust per-station bias for each leg
def robust(sub, col, label):
    d = sub[sub[col].notna()].copy(); d['b'] = d[col] - d['true']
    g = d.groupby('station_id').agg(rho=('rho', 'first'), b_med=('b', 'median'), b_mean=('b', 'mean'), n=('b', 'size'), out=('b', lambda v: float(np.mean(np.abs(v - np.median(v)) > 0.3)))).reset_index()
    g = g[(g.n >= 5) & (g.rho.abs() <= 0.7)]
    print(f"{label}: stations {len(g)} | median of station medians {g.b_med.median():+.3f} m, sd of station medians {g.b_med.std(ddof=1):.3f} | mean of station means {g.b_mean.mean():+.3f}, sd {g.b_mean.std(ddof=1):.3f} | outlier share (>0.3 m from station median) {g.out.mean():.3f}")
    return g
print("\nwithin 0.7 m of nadir, h = %.2f m" % H)
z0 = tx[tx.nominal_deg == 0]; z90 = tx[tx.nominal_deg.isin([90, 270])]; z180 = tx[tx.nominal_deg == 180]
gA0 = robust(z0, 'range_a_direct_m', 'heading 0, leg A (A co-polarized)'); gB0 = robust(z0, 'range_b_direct_m', 'heading 0, leg B (B cross-polarized)')
robust(z180, 'range_a_direct_m', 'heading 180, leg A (A co-polarized)'); robust(z180, 'range_b_direct_m', 'heading 180, leg B (B cross-polarized)')
robust(z90, 'range_b_direct_m', 'heading 90/270, leg B (B co-polarized)'); robust(z90, 'range_a_direct_m', 'heading 90/270, leg A (A cross-polarized)')
print("\nheading 0, leg B, per station:"); print(gB0.round(3).to_string(index=False))
print("pose power at heading 0 near nadir: A %.1f dBm, B %.1f dBm (medians)" % (z0[z0.rho.abs() <= 0.7].fp_A.median(), z0[z0.rho.abs() <= 0.7].fp_B.median()))

