"""Claim B: Loop (R30 b_loop3) rescoring against the R30 map-registration trajectories of commit 1690fb5b
(map_reference/trajectories/b_loop3_no_curtain.csv = primary, b_loop3_full_map.csv = curtain kept), extracted to /home/user/work/r30x.
Existing reference = Loop.npz Tr (built in evidence/original_code/C6_distance_20261216/prepare.py:65-70 from
ekf_timeseries_Loop.csv yaw_gt_deg plus two 'original paper map ICP' scans), NOT b_loop3_rf_map.csv."""
import numpy as np, pandas as pd
from common import *
R = '/home/user/work/r30x'
z = load_route('Loop'); Tr = z['Tr']
t, _, _ = load_series('Loop', 'H2')
old = np.interp(t, Tr[:, 0], Tr[:, 3])
mapcsv = pd.read_csv(REPO/'research/cir_ekf_v5_v6_20261215/work/r30/b_loop3_rf_map.csv')
refs = {
    'no_curtain': pd.read_csv(f'{R}/b_loop3_no_curtain.csv').rename(columns={'t_mono_s': 't', 'yaw_rad': 'yaw'}),
    'full_map': pd.read_csv(f'{R}/b_loop3_full_map.csv').rename(columns={'t_mono_s': 't', 'yaw_rad': 'yaw'}),
    'b_loop3_rf_map.csv(v5_v6 work/r30)': mapcsv,
}
same = bool(np.array_equal(mapcsv.t.values, refs['no_curtain'].t.values) and
            np.allclose(mapcsv.yaw.values, np.unwrap(refs['no_curtain'].yaw.values), atol=0, rtol=0))
print('b_loop3_rf_map.csv identical to no_curtain (t, unwrapped yaw):', same)
base = table('Loop'); rows = [dict(reference='existing Loop.npz Tr', **{a: base[a]['median'] for a in ARMS})]
for k, d in refs.items():
    y = np.unwrap(d.yaw.values); new = np.interp(t, d.t.values, y)
    dd = np.rad2deg(wrap(new - old)); a = np.abs(dd)
    res = table('Loop', (d.t.values, y))
    rows.append(dict(reference=k, **{x: res[x]['median'] for x in ARMS}, signed_median_deg=np.median(dd),
                     absdiff_median_deg=np.median(a), absdiff_p95_deg=np.percentile(a, 95), absdiff_max_deg=a.max(),
                     diff_rms_deg=np.sqrt((dd**2).mean())))
    for c, col in (('x', 'x_m' if 'x_m' in d else 'x'), ('y', 'y_m' if 'y_m' in d else 'y')):
        pd_ = np.interp(t, d.t.values, d[col].values) - np.interp(t, Tr[:, 0], Tr[:, 1 if c == 'x' else 2])
        rows[-1][f'{c}_diff_median_cm'] = 100*np.median(pd_)
df = pd.DataFrame(rows); print(df.round(4).T.to_string())
df.to_csv(OUT/'claim_B_loop_reference.csv', index=False)
dump('claim_B_check.json', dict(b_loop3_rf_map_equals_no_curtain=same))
