"""Filter-internal diagnostics for H0 / H1 / H2 on the same C6 runs as run_axes.py.

The frozen C6 kernel (c6_snapshot/code/ekf.py) is run with recording lines inserted by source patching.
The patch only copies values; the script checks that the patched run gives exactly the same signed heading
error traces and per-seed RMSE as the unpatched ekf.run.

Recorded per RF epoch and seed:
  e_psi        wrap(psi_hat - psi)                                     heading error
  sig_psi      sqrt(P_psi,psi) after the epoch's updates               filter heading sigma
  x_hat, y_hat estimated position
  K_psi_r      heading row of the range Kalman gain, PH[psi]/S, before gating (nan: no range update attempted)
  nu_r         range innovation z - h_r(x_hat) - b_r_hat
  ok_r         passed the NIS gate (only gated updates change the state)
  dpsi_r       applied heading correction from range = K_psi_r * nu_r * ok_r   (0 when no update)
  K_psi_s, nu_s, ok_s, dpsi_s   same for the polarization update (H2 only)
  bg_int       -sum b_g_hat dt: heading change caused through the estimated gyro bias (range and s also correct
               heading indirectly by changing b_g). Check: e_psi(arm) - e_psi(H0) = cum dpsi_r + cum dpsi_s + bg_int.
Derived:
  alpha  = atan2(y - y_a, x - x_a)   bearing of the robot seen from the anchor (truth);  alpha_hat from (x_hat, y_hat)
  e_alpha = wrap(alpha_hat - alpha),  e_beta = wrap(e_psi - e_alpha)   (relative heading beta = psi - alpha)
  range residual vs truth: z - h_r(x_true, y_true)  (same range model, without the filter's b_r state)

Usage: python -B code/run_diag.py     (writes results/diag/*.csv, run before plot_diag.py)
"""
from pathlib import Path
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_axes as RA  # noqa: E402
ekf = RA.ekf
OUT = RA.HERE / 'results' / 'diag'

SRC = (RA.SNAP / 'code' / 'ekf.py').read_text()
PATCHES = [
    # integral of the estimated gyro bias used in propagation (heading change caused through the b_g state)
    ("            dpe=dpm-St[:,3]*dt; pm=St[:,2]+dpe/2; c,s=np.cos(pm),np.sin(pm)\n",
     "            BACC[0]=BACC[0]+St[:,3]*dt\n"
     "            dpe=dpm-St[:,3]*dt; pm=St[:,2]+dpe/2; c,s=np.cos(pm),np.sin(pm)\n"),
    # record gain and innovation of each scalar update, after gating, before the state change
    ("                    K=PH/Sn[:,None]; K[~ok]=0; St=St+K*nu[:,None]\n",
     "                    REC[q].append((row.t,(PH[:,2]/Sn).copy(),nu.copy(),ok.copy()))\n"
     "                    K=PH/Sn[:,None]; K[~ok]=0; St=St+K*nu[:,None]\n"),
    # record estimate and heading variance at every epoch
    ("                out.append(dict(t=tt,ex=e[:,0],ey=e[:,1],eh=e[:,2],nees=nees,rb=St[:,4].copy()))\n",
     "                out.append(dict(t=tt,ex=e[:,0],ey=e[:,1],eh=e[:,2],nees=nees,rb=St[:,4].copy()))\n"
     "                EPO.append((tt,St[:,0].copy(),St[:,1].copy(),St[:,2].copy(),P[:,2,2].copy(),BACC[0].copy()))\n"),
]
for old, new in PATCHES:
    assert SRC.count(old) == 1, old
    SRC = SRC.replace(old, new)
ns = dict(ekf.__dict__)
exec(compile(SRC, 'ekf_diag', 'exec'), ns)


def wrapd(a):
    return (a + 180.0) % 360.0 - 180.0


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for route in RA.ROUTES + RA.SUPP:
        with np.load(RA.npz_path(route), allow_pickle=False) as f:
            X = pd.DataFrame(f['X'], columns=['t', 's', 'range_direct_m'])
            Tr = pd.DataFrame(f['Tr'], columns=['t', 'x', 'y', 'yaw'])
        model = ekf.Model(pd.read_csv(RA.SNAP / 'calibration/stations_22.csv', float_precision='round_trip'))
        frames = {}
        for arm in RA.ARMS:
            # reference (unpatched) and patched runs must agree exactly
            per0, tr0, _ = RA.run_route(route, arm)
            # the patched kernel needs the same ROOT handling; supplementary routes use a temporary ROOT
            if route in RA.ROUTES:
                ns['ROOT'] = ekf.ROOT; ns['REC'] = REC = {'r': [], 's': []}; ns['EPO'] = EPO = []; ns['BACC'] = [0.0]
                per, tr, _ = ns['run'](route, arm)
            else:
                ns['REC'] = REC = {'r': [], 's': []}; ns['EPO'] = EPO = []; ns['BACC'] = [0.0]
                saved = ekf.run
                ekf.run = lambda r, a, *k, **kw: _patched_with_root(r, a)
                try:
                    per, tr, _ = RA.run_route(route, arm)
                finally:
                    ekf.run = saved
            np.testing.assert_array_equal(tr['h'], tr0['h'])
            np.testing.assert_array_equal(per.head_rmse.values, per0.head_rmse.values)
            t = np.array([e[0] for e in EPO])
            assert np.array_equal(t, tr['t'])
            xh = np.array([e[1] for e in EPO]); yh = np.array([e[2] for e in EPO]); Ppsi = np.array([e[4] for e in EPO])
            S = xh.shape[1]
            d = {'e_psi': tr['h'], 'sig_psi': np.rad2deg(np.sqrt(Ppsi)), 'x_hat': xh, 'y_hat': yh,
                 'bg_int': -np.rad2deg(np.array([e[5] for e in EPO]))}   # heading change through the b_g state, deg
            for q in 'rs':
                K = np.full((len(t), S), np.nan); nu = K.copy(); ok = np.zeros((len(t), S), bool)
                idx = {tt: i for i, tt in enumerate(t)}
                for (tt, k, v, o) in REC[q]:
                    i = idx[tt]; K[i], nu[i], ok[i] = k, v, o
                d[f'K_psi_{q}'] = np.rad2deg(K)                  # deg per metre (range) or deg per unit s
                d[f'nu_{q}'] = nu
                d[f'ok_{q}'] = ok
                d[f'dpsi_{q}'] = np.where(ok, np.rad2deg(K) * nu, 0.0)   # deg
            frames[arm] = d
        for arm in ('H1', 'H2'):
            f = frames[arm]
            lhs = (f['e_psi'] - frames['H0']['e_psi'] + 180) % 360 - 180
            rhs = np.cumsum(f['dpsi_r'], 0) + np.cumsum(f['dpsi_s'], 0) + f['bg_int']
            dev = np.abs((lhs - rhs + 180) % 360 - 180)
            assert dev.max() < 1e-6, (route, arm, dev.max())
        # truth geometry at epochs
        xt = np.interp(t, Tr.t, Tr.x); yt = np.interp(t, Tr.t, Tr.y)
        dist = np.hypot(xt - ekf.AXd, yt - ekf.AYd)
        alpha = np.rad2deg(np.arctan2(yt - ekf.AYd, xt - ekf.AXd))
        zr = X.set_index('t').reindex(t).range_direct_m.to_numpy()
        hr_true = model.hr(xt, yt)[0]
        ax = pd.read_csv(RA.OUT / f'epochs_{route}.csv')
        assert np.allclose(ax.t, t)
        base = pd.DataFrame(dict(t=t, elapsed_s=ax.elapsed_s, distance_m=ax.distance_m, anchor_dist_m=dist,
                                 alpha_deg=alpha, range_z_m=zr, range_resid_truth_m=np.where((zr > 0.5) & (zr < 15), zr - hr_true, np.nan)))  # same validity gate as the filter
        cols = {}
        for arm, d in frames.items():
            ah = np.rad2deg(np.arctan2(d['y_hat'] - ekf.AYd, d['x_hat'] - ekf.AXd))
            e_alpha = wrapd(ah - alpha[:, None]); e_beta = wrapd(d['e_psi'] - e_alpha)
            d['e_alpha'] = e_alpha; d['e_beta'] = e_beta
            d['pos_err_m'] = np.hypot(d['x_hat'] - xt[:, None], d['y_hat'] - yt[:, None])
            np.savez_compressed(OUT / f'diag_{route}_{arm}.npz', t=t, **{k: v for k, v in d.items()})
            med = lambda a: np.nanmedian(a, 1)
            cols.update({f'{arm}_e_psi_med': med(d['e_psi']), f'{arm}_e_psi_q25': np.nanpercentile(d['e_psi'], 25, 1),
                         f'{arm}_e_psi_q75': np.nanpercentile(d['e_psi'], 75, 1),
                         f'{arm}_abs_e_psi_med': med(np.abs(d['e_psi'])), f'{arm}_sig_psi_med': med(d['sig_psi']),
                         f'{arm}_frac_seeds_outside_2sig': np.mean(np.abs(d['e_psi']) > 2 * d['sig_psi'], 1),
                         f'{arm}_e_alpha_med': med(e_alpha), f'{arm}_e_beta_med': med(e_beta),
                         f'{arm}_abs_e_alpha_med': med(np.abs(e_alpha)), f'{arm}_abs_e_beta_med': med(np.abs(e_beta)),
                         f'{arm}_pos_err_med_m': med(d['pos_err_m']),
                         f'{arm}_K_psi_r_med': med(d['K_psi_r']), f'{arm}_nu_r_med': med(d['nu_r']),
                         f'{arm}_dpsi_r_med': med(d['dpsi_r']), f'{arm}_cum_dpsi_r_med': med(np.cumsum(d['dpsi_r'], 0)),
                         f'{arm}_ok_r_frac': np.where(np.isfinite(d['K_psi_r']).any(1), d['ok_r'].mean(1), np.nan),
                         f'{arm}_K_psi_s_med': med(d['K_psi_s']), f'{arm}_dpsi_s_med': med(d['dpsi_s']),
                         f'{arm}_cum_dpsi_s_med': med(np.cumsum(d['dpsi_s'], 0)), f'{arm}_bg_int_med': med(d['bg_int'])})
        pd.concat([base, pd.DataFrame(cols)], axis=1).round(5).to_csv(OUT / f'diag_epochs_{route}.csv', index=False)
        print(route, 'ok', flush=True)


def _patched_with_root(route, arm):
    ns['ROOT'] = ekf.ROOT          # run_route has pointed ekf.ROOT at its temporary layout
    ns['CONFIG'] = ekf.CONFIG
    return ns['run'](route, arm)


if __name__ == '__main__':
    main()
