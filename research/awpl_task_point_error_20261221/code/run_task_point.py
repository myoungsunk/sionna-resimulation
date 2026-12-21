"""Virtual task point error for H0 (DR), H1 (DR + range) and H2 (DR + range + dual-LP s).

A virtual task point is fixed in the robot frame at distance L straight ahead of the robot reference point:
    p_task = p_robot + R(psi) [L, 0]^T,      L = 0, 0.5, 1, 2, 3 m
It is evaluated on the estimated state (x_hat, y_hat, psi_hat) and on the reference trajectory (x, y, psi),
and the difference is the task point error. This is a virtual analysis on existing drives; it is NOT a
forklift (or any end-effector) experiment.

Filter runs: the frozen AWPL C6 kernel (PRIMARY, M4 22 stations, DYF off, ZUPT off, same seeds 10..29, box start)
from ../awpl_heading_rmse_vs_axes_20261221 (branch claude/project-thread-25c1mz, commit 4d93b47), with the
copy-only recording patch of its run_diag.py so that the estimated state is available per RF epoch.
Checks: (1) patched run gives bit-identical heading error traces and per-seed RMSE as the unpatched ekf.run;
(2) Paper 1 Table I heading RMSE medians are reproduced; (3) L = 0 position error equals the kernel's own
position error trace to 1e-9 m.  Reference: the same interpolation the kernel uses (np.interp of the LiDAR map
reference x, y, yaw; yaw is stored unwrapped).

Error decomposition at every epoch and seed (vectors in the map frame):
    e_task(L) = e_p + e_L,     e_p = p_hat - p   (body position error, = e_task(0))
                               e_L = L [u(psi_hat) - u(psi)],  u(a) = (cos a, sin a),  |e_L| = 2 L |sin(e_psi/2)|
    |e_task|^2 = |e_p|^2 + |e_L|^2 + 2 e_p . e_L
Per seed: RMSE, median and p95 of |e_task| over the epochs; mean of each of the three MSE terms.
Reported: median and IQR over the 20 seeds.

Usage: python -B code/run_task_point.py      (from this folder; writes results/)
"""
from pathlib import Path
import sys, json, hashlib, os
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent.parent
SRC_DIR = HERE.parent / 'awpl_heading_rmse_vs_axes_20261221'
sys.path.insert(0, str(SRC_DIR / 'code'))
import run_axes as RA   # noqa: E402  (frozen C6 kernel, routes, seeds, Table I check)
import run_diag as RD   # noqa: E402  (copy-only recording patch of the same kernel)
ekf = RA.ekf

LS = [0.0, 0.5, 1.0, 2.0, 3.0]
ROUTES = RA.ROUTES + RA.SUPP          # Loop, Zigzag (paper), B (supplementary)
ARMS = RA.ARMS
BINS = {'distance_m': RA.BINS['distance_m'], 'elapsed_s': RA.BINS['elapsed_s']}
MIN_EPOCHS = RA.MIN_EPOCHS
OUT = HERE / 'results'


def states(route, arm):
    """Estimated (x, y, psi) per epoch and seed from the patched kernel, plus the unpatched traces."""
    per0, tr0, _ = RA.run_route(route, arm)
    ns = RD.ns
    ns['REC'] = {'r': [], 's': []}; ns['EPO'] = EPO = []; ns['BACC'] = [0.0]
    if route in RA.ROUTES:
        ns['ROOT'] = ekf.ROOT
        per, tr, _ = ns['run'](route, arm)
    else:
        saved = ekf.run
        ekf.run = lambda r, a, *k, **kw: RD._patched_with_root(r, a)
        try:
            per, tr, _ = RA.run_route(route, arm)
        finally:
            ekf.run = saved
    np.testing.assert_array_equal(tr['h'], tr0['h'])
    np.testing.assert_array_equal(per.head_rmse.values, per0.head_rmse.values)
    t = np.array([e[0] for e in EPO]); assert np.array_equal(t, tr0['t'])
    xh = np.array([e[1] for e in EPO]); yh = np.array([e[2] for e in EPO]); ph = np.array([e[3] for e in EPO])
    return t, xh, yh, ph, per0, tr0


def seed_stats(a):          # a: epochs x seeds, non-negative error magnitudes
    return np.sqrt((a ** 2).mean(0)), np.median(a, 0), np.percentile(a, 95, 0)


def q(v):
    return dict(med=np.median(v), q25=np.percentile(v, 25), q75=np.percentile(v, 75))


def main():
    OUT.mkdir(exist_ok=True)
    summ, perseed, binned, epo_rows, receipts = [], [], [], {}, {}
    for route in ROUTES:
        with np.load(RA.npz_path(route), allow_pickle=False) as f:
            Tr = f['Tr']
        A = pd.read_csv(SRC_DIR / 'results' / f'epochs_{route}.csv')
        ep = A[['t', 'elapsed_s', 'distance_m', 'anchor_dist_m']].copy()
        for arm in ARMS:
            t, xh, yh, ph, per0, tr0 = states(route, arm)
            assert np.allclose(A.t, t, atol=1e-5, rtol=0)
            med_h = float(per0.head_rmse.median())
            if route in RA.ROUTES:
                assert round(med_h, 2) == RA.TABLE_I[route, arm], (route, arm, med_h)
            x = np.interp(t, Tr[:, 0], Tr[:, 1])[:, None]; y = np.interp(t, Tr[:, 0], Tr[:, 2])[:, None]
            psi = np.interp(t, Tr[:, 0], Tr[:, 3])[:, None]
            epx, epy = xh - x, yh - y
            assert np.allclose(np.hypot(epx, epy), tr0['p'] / 100.0, atol=1e-9, rtol=0)     # kernel's own position error
            epsi = (ph - psi + np.pi) % (2 * np.pi) - np.pi
            assert np.allclose(np.rad2deg(epsi), tr0['h'], atol=1e-9, rtol=0)            # kernel's own heading error
            ux, uy = np.cos(psi), np.sin(psi)          # true forward axis
            receipts[f'{route}_{arm}'] = dict(median_heading_rmse_deg=med_h, median_xy_rmse_m=float(per0.xy_rmse.median()),
                                              epochs=int(len(t)), seeds=[int(s) for s in per0.seed])
            for L in LS:
                elx = L * (np.cos(ph) - np.cos(psi)); ely = L * (np.sin(ph) - np.sin(psi))
                ex, ey = epx + elx, epy + ely
                e = np.hypot(ex, ey)
                rmse, med, p95 = seed_stats(e)
                body2 = (epx ** 2 + epy ** 2).mean(0); lev2 = (elx ** 2 + ely ** 2).mean(0)
                cross = (2 * (epx * elx + epy * ely)).mean(0)
                lon = ex * ux + ey * uy; lat = -ex * uy + ey * ux       # along / across the true heading
                row = dict(route=route, set='paper' if route in RA.ROUTES else 'supplementary', arm=arm, L_m=L)
                for name, v in (('rmse_m', rmse), ('median_m', med), ('p95_m', p95),
                                ('body_rms_m', np.sqrt(body2)), ('lever_rms_m', np.sqrt(lev2)), ('cross_ms_m2', cross),
                                ('lon_rmse_m', np.sqrt((lon ** 2).mean(0))), ('lat_rmse_m', np.sqrt((lat ** 2).mean(0)))):
                    for k, val in q(v).items():
                        row[f'{name}_{k}'] = val
                row['lever_share_of_mse_med'] = np.median(lev2 / (rmse ** 2)) if L > 0 else 0.0
                row['heading_rmse_deg_med'] = med_h
                summ.append(row)
                for s, seed in enumerate(per0.seed):
                    perseed.append(dict(route=route, arm=arm, L_m=L, seed=int(seed), rmse_m=rmse[s], median_m=med[s],
                                        p95_m=p95[s], body_rms_m=np.sqrt(body2[s]), lever_rms_m=np.sqrt(lev2[s]),
                                        cross_ms_m2=cross[s], heading_rmse_deg=per0.head_rmse.values[s]))
                ep[f'{arm}_L{L:g}_abs_med_m'] = np.median(e, 1)
                for axis, w in BINS.items():
                    v = A[axis].to_numpy(); edges = np.arange(0, np.nanmax(v) + w, w)
                    k = np.clip(np.digitize(v, edges) - 1, 0, len(edges) - 2)
                    for b in range(len(edges) - 1):
                        m = k == b
                        if m.sum() < MIN_EPOCHS:
                            continue
                        r = np.sqrt((e[m] ** 2).mean(0)); rb = np.sqrt(((epx[m] ** 2 + epy[m] ** 2)).mean(0))
                        rl = np.sqrt((elx[m] ** 2 + ely[m] ** 2).mean(0))
                        binned.append(dict(route=route, axis=axis, arm=arm, L_m=L, bin_lo=edges[b], bin_hi=edges[b + 1],
                                           bin_mid=0.5 * (edges[b] + edges[b + 1]), n_epochs=int(m.sum()),
                                           rmse_med=np.median(r), rmse_q25=np.percentile(r, 25), rmse_q75=np.percentile(r, 75),
                                           body_rms_med=np.median(rb), lever_rms_med=np.median(rl)))
            print(route, arm, 'heading', round(med_h, 2), 'xy', round(float(per0.xy_rmse.median()), 3), flush=True)
        epo_rows[route] = ep
    S = pd.DataFrame(summ); S.round(5).to_csv(OUT / 'task_point_summary.csv', index=False)
    pd.DataFrame(perseed).round(5).to_csv(OUT / 'task_point_per_seed.csv', index=False)
    pd.DataFrame(binned).round(5).to_csv(OUT / 'task_point_binned.csv', index=False)
    for route, ep in epo_rows.items():
        ep.round(5).to_csv(OUT / f'epochs_{route}.csv', index=False)
    # break-even lever arm: L at which the heading (lever) term alone equals the body position term, per seed
    P = pd.DataFrame(perseed); P1 = P[P.L_m == 1.0]
    be = []
    for (route, arm), g in P1.groupby(['route', 'arm'], sort=False):
        Lstar = g.body_rms_m / g.lever_rms_m          # lever_rms is linear in L
        be.append(dict(route=route, arm=arm, lever_rms_per_m_med=g.lever_rms_m.median(), body_rms_m_med=g.body_rms_m.median(),
                       L_break_even_m_med=Lstar.median(), L_break_even_m_q25=Lstar.quantile(.25), L_break_even_m_q75=Lstar.quantile(.75)))
    pd.DataFrame(be).round(4).to_csv(OUT / 'break_even_L.csv', index=False)
    # paired ratio H2 / H0 and H2 / H1 per seed (same seed, same start, same data)
    rows = []
    for (route, L), g in P.groupby(['route', 'L_m'], sort=False):
        w = g.pivot(index='seed', columns='arm', values='rmse_m')
        for ref in ('H0', 'H1'):
            rr = w['H2'] / w[ref]
            rows.append(dict(route=route, L_m=L, ratio=f'H2/{ref}', median=rr.median(), q25=rr.quantile(.25), q75=rr.quantile(.75),
                             seeds_H2_better=int((rr < 1).sum()), n_seeds=len(rr)))
    pd.DataFrame(rows).round(4).to_csv(OUT / 'paired_ratio.csv', index=False)
    src = {p.relative_to(SRC_DIR).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
           for d in ('c6_snapshot', 'supplementary_inputs', 'code') for p in sorted((SRC_DIR / d).rglob('*'))
           if p.is_file() and '__pycache__' not in p.parts}
    (OUT / 'receipt.json').write_text(json.dumps(dict(
        source='research/awpl_heading_rmse_vs_axes_20261221 @ claude/project-thread-25c1mz 4d93b47 (C6 release 1c66685)',
        source_sha256=src, L_m=LS, bins=BINS, min_epochs=MIN_EPOCHS, numpy=np.__version__, pandas=pd.__version__,
        runs=receipts), indent=2))


if __name__ == '__main__':
    main()
