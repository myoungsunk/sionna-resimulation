"""Heading RMSE of H0 (DR), H1 (DR + range) and H2 (DR + range + dual-LP s) binned along four axes.

Runs the frozen AWPL C6 filter (c6_snapshot = research/awpl_c6_range_error_20261217 at commit 1c66685,
files byte-identical, checked against its SHA256SUMS) on the two Paper 1 drives, Loop (R30 b_loop3) and
Zigzag (C2). All three arms use the same inputs, the same 20 seeds (10..29) and the same box start (win[0]).

Axes, evaluated at every RF epoch t of the filter trace (one epoch per RF transaction in the window):
  elapsed time   t - t0                                   [s]
  distance       sum |ds| of wheel odometry since t0      [m]
  rotation       sum |0.5 (wz_k + wz_k-1) dt| of the gyro since t0 (same increment the filter integrates)  [deg]
  anchor dist.   horizontal distance of the LiDAR map reference (x, y) to the anchor  [m]

Per bin and per seed: RMSE of the signed heading error over the epochs in the bin.
Reported: median, 25th and 75th percentile over the 20 seeds.

Usage:  python -B code/run_axes.py            (from this directory; writes results/ and figures/)
"""
from pathlib import Path
import sys, os, json, hashlib, tempfile
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent.parent
SNAP = HERE / 'c6_snapshot'
sys.path.insert(0, str(SNAP / 'code'))
import ekf  # noqa: E402  (frozen C6 kernel; ROOT resolves to c6_snapshot)

ROUTES = ['Loop', 'Zigzag']          # Paper 1 drives (C6 release inputs, Table I reproduced)
SUPP = ['B']                         # supplementary: R13 b_loop3 recording, inputs built by code/prep_B.py
SUPP_DIR = HERE / 'supplementary_inputs'
ARMS = ['H0', 'H1', 'H2']
TABLE_I = {('Loop', 'H0'): 12.67, ('Loop', 'H1'): 40.35, ('Loop', 'H2'): 5.36,
           ('Zigzag', 'H0'): 6.51, ('Zigzag', 'H1'): 5.33, ('Zigzag', 'H2'): 2.03}
# Bin widths (see README): chosen so the shorter drive (Zigzag, 368 s, 6.6 m, 436 deg) still has >= 5 bins
# and every kept bin holds >= MIN_EPOCHS RF epochs (0.3 s spacing).
BINS = {'distance_m': 1.0, 'elapsed_s': 60.0, 'rotation_deg': 90.0, 'anchor_dist_m': 0.25}
MIN_EPOCHS = 30
OUT = HERE / 'results'


def npz_path(route):
    return SNAP / 'inputs' / f'{route}.npz' if route in ROUTES else SUPP_DIR / f'{route}.npz'


def run_route(route, arm):
    if route in ROUTES:
        return ekf.run(route, arm)
    # same kernel, calibration and seeds; only the input file differs
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp); (tmp / 'inputs').mkdir()
        os.symlink(SNAP / 'calibration', tmp / 'calibration'); os.symlink(npz_path(route), tmp / 'inputs' / f'{route}.npz')
        root, ekf.ROOT = ekf.ROOT, tmp
        ekf.CONFIG['filter']['routes'][route] = {}
        try:
            return ekf.run(route, arm)
        finally:
            ekf.ROOT = root; del ekf.CONFIG['filter']['routes'][route]


def axes(route, t):
    with np.load(npz_path(route), allow_pickle=False) as f:
        U, Tr, (t0, t1) = f['U'], f['Tr'], f['win']
    u = U[(U[:, 0] >= t0) & (U[:, 0] <= t1)]
    dt = np.diff(u[:, 0])
    dpm = 0.5 * (u[1:, 2] + u[:-1, 2]) * dt
    tu = u[:, 0]
    dist = np.r_[0, np.cumsum(np.abs(u[1:, 1]))]
    rot = np.r_[0, np.cumsum(np.abs(dpm))]
    rot_signed = np.r_[0, np.cumsum(dpm)]
    # filter epochs come after the odometry sample that triggered them: use the last odometry sample <= t
    i = np.clip(np.searchsorted(tu, t, side='right') - 1, 0, len(tu) - 1)
    x = np.interp(t, Tr[:, 0], Tr[:, 1]); y = np.interp(t, Tr[:, 0], Tr[:, 2])
    ax_, ay_ = ekf.AXd, ekf.AYd
    return pd.DataFrame(dict(t=t, elapsed_s=t - t0, distance_m=dist[i], rotation_deg=np.rad2deg(rot[i]),
                             rotation_signed_deg=np.rad2deg(rot_signed[i]),
                             anchor_dist_m=np.hypot(x - ax_, y - ay_), x_ref=x, y_ref=y))


def binned(A, H, axis, width):
    v = A[axis].to_numpy()
    edges = np.arange(0, np.nanmax(v) + width, width)
    k = np.clip(np.digitize(v, edges) - 1, 0, len(edges) - 2)
    rows = []
    for b in range(len(edges) - 1):
        m = k == b
        n = int(m.sum())
        if n < MIN_EPOCHS:
            continue
        row = dict(axis=axis, bin_lo=edges[b], bin_hi=edges[b + 1], bin_mid=0.5 * (edges[b] + edges[b + 1]),
                   n_epochs=n, duration_s=round(n * 0.3, 1))
        for arm in ARMS:
            r = np.sqrt((H[arm][m] ** 2).mean(0))  # per seed
            row.update({f'{arm}_med': np.median(r), f'{arm}_q25': np.percentile(r, 25), f'{arm}_q75': np.percentile(r, 75),
                        f'{arm}_mirror_seeds': int((np.sqrt((H[arm][m] ** 2).mean(0)) > 30).sum())})
        rows.append(row)
    return pd.DataFrame(rows)


def drift_fit(A, h):
    """Per seed least squares of the signed heading error.
    time only:        e = e0 + b t
    time + rotation:  e = e0 + b t + k theta_signed (signed gyro rotation); only separable when t and theta are not collinear."""
    out = {}
    for name, cols in (('t', [A.elapsed_s / 60.0]), ('t_rot', [A.elapsed_s / 60.0, A.rotation_signed_deg / 100.0])):
        X = np.c_[np.ones(len(A)), *cols]
        coef, *_ = np.linalg.lstsq(X, h, rcond=None)
        res = h - X @ coef
        out[f'{name}_drift_deg_per_min'] = np.median(coef[1])
        if name == 't_rot':
            out['t_rot_scale_deg_per_100deg'] = np.median(coef[2])
        out[f'{name}_resid_rms_deg'] = np.median(np.sqrt((res ** 2).mean(0)))
    out['corr_t_rotation_signed'] = float(np.corrcoef(A.elapsed_s, A.rotation_signed_deg)[0, 1])
    return out


def growth_slopes(B):
    """Least-squares slope of the per-bin seed-median heading RMSE against the bin centre (monotone axes only)."""
    rows = []
    for (route, axis), g in B.groupby(['route', 'axis'], sort=False):
        if axis == 'anchor_dist_m':
            continue
        unit = {'distance_m': 'deg_per_m', 'elapsed_s': 'deg_per_min', 'rotation_deg': 'deg_per_100deg'}[axis]
        x = g.bin_mid.to_numpy() * (1 / 60 if axis == 'elapsed_s' else 0.01 if axis == 'rotation_deg' else 1)
        for arm in ARMS:
            y = g[f'{arm}_med'].to_numpy()
            rows.append(dict(route=route, axis=axis, arm=arm, unit=unit, slope=np.polyfit(x, y, 1)[0],
                             first_bin=y[0], last_bin=y[-1], max_bin=y.max(), n_bins=len(y)))
    return pd.DataFrame(rows)


def main():
    OUT.mkdir(exist_ok=True)
    allbins, summ, fits, receipts = [], [], [], {}
    for route in ROUTES + SUPP:
        H, T = {}, None
        for arm in ARMS:
            per, tr, chk = run_route(route, arm)
            med = float(per.head_rmse.median())
            if route in ROUTES:
                assert round(med, 2) == TABLE_I[route, arm], (route, arm, med)  # reproduces C6 Table I
            if T is None:
                T = tr['t']
            assert np.array_equal(T, tr['t'])  # identical epochs for every arm
            H[arm] = tr['h']
            receipts[f'{route}_{arm}'] = dict(median_heading_rmse_deg=med, epochs=int(len(T)),
                                              seeds=[int(s) for s in per.seed], gates_sha256=chk['gates'])
            print(route, arm, round(med, 2), flush=True)
        A = axes(route, T)
        if '--save-errors' in sys.argv:  # epoch x seed signed errors, not committed (regenerated in ~20 s)
            np.savez_compressed(OUT / f'heading_error_{route}.npz', t=T, seeds=np.array(ekf.SEEDS),
                                **{arm: H[arm] for arm in ARMS})
        ep = A.copy()
        for arm in ARMS:
            ep[f'{arm}_abs_med_deg'] = np.median(np.abs(H[arm]), 1)
        ep.round(5).to_csv(OUT / f'epochs_{route}.csv', index=False)
        for axis, w in BINS.items():
            b = binned(A, H, axis, w); b.insert(0, 'route', route); allbins.append(b)
        for arm in ARMS:
            r = np.sqrt((H[arm] ** 2).mean(0))
            summ.append(dict(route=route, set='paper' if route in ROUTES else 'supplementary', arm=arm, heading_rmse_med=np.median(r), q25=np.percentile(r, 25),
                             q75=np.percentile(r, 75), duration_s=A.elapsed_s.iloc[-1], distance_m=A.distance_m.iloc[-1],
                             rotation_deg=A.rotation_deg.iloc[-1]))
            f = drift_fit(A, H[arm]); f.update(route=route, arm=arm); fits.append(f)
    B = pd.concat(allbins, ignore_index=True)
    B.round(4).to_csv(OUT / 'binned_heading_rmse.csv', index=False)
    pd.DataFrame(summ).round(4).to_csv(OUT / 'whole_drive_summary.csv', index=False)
    F = pd.DataFrame(fits); F = F[['route', 'arm'] + [c for c in F.columns if c not in ('route', 'arm')]]
    F.round(4).to_csv(OUT / 'signed_error_fit.csv', index=False)
    growth_slopes(B).round(4).to_csv(OUT / 'growth_slopes.csv', index=False)
    snap = {p.relative_to(SNAP).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(SNAP.rglob('*')) if p.is_file() and '__pycache__' not in p.parts}
    supp = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(SUPP_DIR.glob('*'))}
    (OUT / 'receipt.json').write_text(json.dumps(dict(c6_source='analysis/awpl-c6-range-error-20261217 @ 1c66685',
                                                      snapshot_sha256=snap, supplementary_sha256=supp, bins=BINS, min_epochs=MIN_EPOCHS,
                                                      numpy=np.__version__, pandas=pd.__version__, runs=receipts), indent=2))


if __name__ == '__main__':
    main()
