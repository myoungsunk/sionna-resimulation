"""Station-sweep inputs of every scene in the layout calib.py reads (env C6). Positions x k, H of the scene, measured range residual of every packet kept; s columns are placeholders (NaN pattern only) and are replaced by sim.py."""
import json, os, shutil; import numpy as np, pandas as pd; from scenes import *
rd = lambda n: pd.read_csv(C6SRC/n, float_precision='round_trip'); C = json.loads((C6SRC/'coefficients.json').read_bytes()); AY = C['geometry']['map_anchor_m'][1]; b1 = C['range_model']['b1_m_fitted']
def sl(dx, dy, H): d2 = dx**2+dy**2; L = np.sqrt(d2+H*H); return L+b1*d2/(L*L)
for tag, (z, k) in SC.items():
    H = round(z-TAGZ, 6); D = SCN/tag; (D/'inputs').mkdir(parents=True, exist_ok=True); (D/'calibration').mkdir(exist_ok=True); q = json.loads(json.dumps(C)); q['geometry']['height_difference_m'] = H; q['geometry']['station_merge_gap_m'] *= k; q['covariance']['horizontal_knots_m'] = [v*k for v in C['covariance']['horizontal_knots_m']]; q['covariance']['bin_edges_m'] = [v*k for v in C['covariance']['bin_edges_m']]
    (D/'coefficients.json').write_text(json.dumps(q)); P = rd('inputs/poses.csv'); xy = P.set_index('pose_row')[['dx_m', 'y_m']]; new = lambda dx, dy: sl(dx*k, dy*k, H)-sl(dx, dy, H0)
    R = rd('inputs/range_for_Vr.csv'); R['rng'] += new(R.dx, R.dy); R['dx'] *= k; R['dy'] *= k; A = rd('inputs/range_for_kappa.csv'); p = xy.loc[A.pose_row]; A['range_direct_m'] += new(p.dx_m.to_numpy(), p.y_m.to_numpy()-AY)
    P['dx_m'] *= k; P['y_m'] += (k-1)*(P.y_m-AY); V, S = rd('calibration/sweeps_26.csv'), rd('calibration/stations_22.csv')
    for d in (V, S): d['dx'] *= k; d['dy'] *= k
    P.to_csv(D/'inputs/poses.csv', index=False); R.to_csv(D/'inputs/range_for_Vr.csv', index=False); A.to_csv(D/'inputs/range_for_kappa.csv', index=False); shutil.copy(C6SRC/'inputs/polarization.csv', D/'inputs'); V.to_csv(D/'calibration/sweeps_26.csv', index=False); S.to_csv(D/'calibration/stations_22.csv', index=False)
    for n in ('Loop', 'Zigzag'):
        t = D/f'inputs/{n}.npz'
        if not t.exists(): os.symlink((C6SRC/f'inputs/{n}.npz').resolve(), t)
    print(tag, 'H', H, 'station dx', S.dx.min().round(3), S.dx.max().round(3))
