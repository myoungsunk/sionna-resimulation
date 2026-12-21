"""Claim A: Zigzag (C2) reference heading = unwrap(map-ICP yaw) - delta, delta = median(map yaw - LiDAR fused yaw)
over early part (LiDAR fx < 1 m), as in research/awpl_meas_ekf_bc2_20261211/truth.py:3-11.
Reproduces delta, checks it equals Zigzag.npz Tr, then rescoring with alternative delta definitions.
LFS blobs materialized to /home/user/work/lfs_c2 (mapicp_C2.pkl, lidar_estimate.jsonl from research/cir_ekf_b_c2_20261215/stage)."""
import json, numpy as np, pandas as pd
from common import *
LFS = '/home/user/work/lfs_c2'
D = pd.read_pickle(f'{LFS}/mapicp_C2.pkl').dropna(subset=['mx']).sort_values('t')
rows = []
for l in open(f'{LFS}/lidar_estimate.jsonl'):
    if not l.strip(): continue
    r = json.loads(l)
    if r.get('kind') != 'scan': continue
    f = r.get('fit')
    rows.append(dict(t=r['scan_t'], ok=r.get('error') is None and f is not None,
                     fx=f[0] if f else np.nan, fyaw=f[2] if f else np.nan))
L = pd.DataFrame(rows); L = L[L.ok]
fy = np.interp(D.t, L.t, np.unwrap(L.fyaw)); my = np.unwrap(D.myaw.values)
diff = my - fy
early = np.interp(D.t, L.t, L.fx) < 1.0
z = load_route('Zigzag'); Tr = z['Tr']; t0, t1 = z['win']
def delta_of(mask):
    d = np.median(diff[mask]); return float(np.angle(np.exp(1j*d)))
defs = {
    'existing_early_fx<1m': early,
    'early_and_before_eval_start': early & (D.t.values < t0),
    'early_and_t<=first_odometry_in_window': early & (D.t.values <= z['U'][z['U'][:, 0] >= t0, 0][0]),
    'before_eval_start_all': D.t.values < t0,
    'full_record': np.ones(len(D), bool),
    'eval_window_only': (D.t.values >= t0) & (D.t.values <= t1),
}
yaw0 = my - delta_of(early)
chk = dict(n_map=len(D), n_Tr=len(Tr), max_abs_t_diff=float(np.abs(D.t.values - Tr[:, 0]).max()) if len(D) == len(Tr) else None,
           max_abs_yaw_diff_rad=float(np.abs(yaw0 - Tr[:, 3]).max()) if len(D) == len(Tr) else None)
early_t = D.t.values[early]
chk.update(early_samples=int(early.sum()), early_t_first=float(early_t.min()), early_t_last=float(early_t.max()),
           eval_start=float(t0), early_after_eval_start_s=float(early_t.max() - t0),
           early_samples_after_eval_start=int((early_t >= t0).sum()))
print(chk)
base = table('Zigzag')
out = []
for k, m in defs.items():
    d = delta_of(m); res = table('Zigzag', (D.t.values, my - d))
    out.append(dict(definition=k, n=int(m.sum()), delta_deg=np.rad2deg(d),
                    H0=res['H0']['median'], H1=res['H1']['median'], H2=res['H2']['median']))
df = pd.DataFrame(out); print(df.round(4).to_string())
df.to_csv(OUT/'claim_A_zigzag_offset.csv', index=False)
dump('claim_A_check.json', dict(check=chk, base={a: base[a]['median'] for a in ARMS}))
