"""Zigzag reference-heading offset vs the LiDAR yaw extrinsic.
mapicp.py registers laser points as body points with LASER_X only (no yaw extrinsic); the R30 map reference
(1690fb5b map_reference/README.md) applies laser_yaw_rad 0.0314. So map-ICP yaw ~= body yaw + 1.799 deg (if the
sign convention matches). truth.py subtracts delta = 2.536 deg (aligns to the live LiDAR estimate).
Rescore Zigzag with delta = 0.0314 rad (extrinsic only) and a sweep of constant offsets."""
import numpy as np, pandas as pd
from common import *
D = pd.read_pickle('/home/user/work/lfs_c2/mapicp_C2.pkl').dropna(subset=['mx']).sort_values('t')
my = np.unwrap(D.myaw.values)
rows = []
for d_deg in [0.0, 1.0, np.rad2deg(0.0314), 2.0, 2.4218, 2.5361, 3.0, 3.5]:
    r = table('Zigzag', (D.t.values, my - np.deg2rad(d_deg)))
    rows.append(dict(delta_deg=round(d_deg, 4), H0=r['H0']['median'], H1=r['H1']['median'], H2=r['H2']['median']))
df = pd.DataFrame(rows); print(df.round(3).to_string()); df.to_csv(OUT/'claim_A_offset_sweep.csv', index=False)
