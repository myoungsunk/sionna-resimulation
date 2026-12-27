"""Reduced designs in C6 PRIMARY form: rows of stations_22.csv at the positions of the section-04 designs (out/04core/calib.pkl, station lists only),
b1 refitted on those rows with b0 fixed (the same formula returns the stored b1 for all 22). V_s, V_r, kappa stay the 22-station values:
they need raw PRIMARY sweeps, which 7a82dd8d does not hold, so these designs still use full-calibration variances."""
import json, pickle, shutil
from pathlib import Path
import numpy as np, pandas as pd
O = Path(__file__).resolve().parents[1]; C6 = O / 'lf_7a82dd8d/research/awpl_dlp_vs_anchors_20261221/c6_snapshot'; D = O / 'inputs/designs'; D.mkdir(exist_ok=True)
S = pd.read_csv(C6 / 'calibration/stations_22.csv', float_precision='round_trip'); cfg = json.loads((C6 / 'coefficients.json').read_bytes()); C = pickle.load(open(O.parent / '04core/calib.pkl', 'rb'))
def b1(q): r2 = q.dx ** 2 + q.dy ** 2; L2 = r2 + 1.568 ** 2; u = r2 / L2; return float(u @ (q.r_med - np.sqrt(L2) - 0.8813) / (u @ u))
assert abs(b1(S) - cfg['range_model']['b1_m_fitted']) < 1e-12
shutil.copyfile(C6 / 'calibration/stations_22.csv', D / 'C6_S22_path_stations.csv'); shutil.copyfile(C6 / 'coefficients.json', D / 'C6_S22_path_coefficients.json')
for k in ('T2o', 'T3o', 'T4o', 'LUT5s'):
    d = C[k]['STs'].dx.to_numpy(); i = np.abs(S.dx.to_numpy()[:, None] - d).argmin(0); assert len(set(i)) == len(d) and np.abs(S.dx.to_numpy()[i] - d).max() < 0.06, (k, d)
    q = S.iloc[np.sort(i)]; n = f'C6sub_{k[:-1]}'; q.to_csv(D / f'{n}_stations.csv', index=False, lineterminator='\n'); c = json.loads(json.dumps(cfg)); c['range_model']['b1_m_fitted'] = b1(q); c['station_count'] = len(q)
    (D / f'{n}_coefficients.json').write_bytes(json.dumps(c, indent=2).encode()); print(n, len(q), 'b1', round(b1(q), 4), 'dx', q.dx.round(2).tolist())
