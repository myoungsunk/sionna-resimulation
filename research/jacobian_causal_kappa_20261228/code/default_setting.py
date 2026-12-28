"""Default EKF setting for NEW validations (chosen by MSK, 2026-12-28 19:16 KST). The paper setting and numbers already reported are not affected.
Station model, V_s, V_r, seeds, gate 10.83, start = data start: as before (PRIMARY, 22 stations, M4, DYF off). Changed:
  derivative  slope of the straight line between stations, i.e. of the model that is evaluated ('exact' in kernj.py)
  kappa       constants from the station sweep alone, straight path at .03 m/s: s 39.97, range 32.42. No drive data enter.
  ZUPT        off
Ranges outside 0.5-15 m are dropped.
Use:   from default_setting import JAC, KAPPA_S, KAPPA_R, option          kernj.run(U, X, T, [option(C22), option(C22, use_s=0)])
Other kernels: multiply V_s by KAPPA_S and V_r by KAPPA_R, and take the slope from segment_slope(prof, dx).
Check: python3 default_setting.py   (repeats the eight measured drives)"""
JAC, KAPPA_S, KAPPA_R, ZUPT, RANGE_WINDOW_M = 'exact', 39.973356563861856, 32.41927123415165, None, (.5, 15.)
def option(c, use_r=1, use_s=1, **e):
    """c: a calibration of calib.calibrate. e: anything else that kernj.opt takes."""
    import kernj; return kernj.opt({**c, 'ks': KAPPA_S, 'kr': KAPPA_R}, use_r, use_s, JAC, KAPPA_S, KAPPA_R, ZUPT, **e)
def segment_slope(prof, dx):
    """d(c0, a, b)/dx of the interpolated station model, 3 x len(dx); 0 outside the station range"""
    import numpy as np; from calib import KNOT
    dx = np.asarray(dx, float); i = np.clip(np.searchsorted(KNOT, np.clip(dx, KNOT[0], KNOT[-1]), side='right')-1, 0, len(KNOT)-2); return (np.diff(prof[:3], axis=1)/np.diff(KNOT))[:, i]*((dx > KNOT[0]) & (dx < KNOT[-1]))
def _drive(n):
    from common import get, C22, kernj, np
    U, X, T = get(n); o = kernj.run(U, X, T, [option(C22, r, s) for r, s in ((0, 0), (1, 0), (1, 1))]); return [(np.median(o['head'][i]), np.median(o['xy'][i])) for i in range(3)]
if __name__ == '__main__':
    from common import *; import j1
    # The constants come out of least_squares fits, so their last digits depend on the CPU kernels and library versions: up to 1.4e-9 relative over seven
    # environments. The smallest real change tried (one lag less in the sum) moves them by 7.7e-4. The limit 1e-6 sits between (results/kappa_selfcheck_tolerance.txt).
    assert max(abs(SW_S/KAPPA_S-1), abs(SW_R/KAPPA_R-1)) < 1e-6, 'kappa of the station sweep differs from the stored constants: %r %r' % (SW_S, SW_R)
    x = np.linspace(-3.6, 3.4, 5001); x = x[np.abs(x[:, None]-KNOT).min(1) > 1e-4]; f = lambda d: np.stack([np.interp(d, KNOT, v) for v in C22['prof'][:3]]); e = np.abs(segment_slope(C22['prof'], x)-(f(x+1e-6)-f(x-1e-6))/2e-6).max(); assert e < 1e-6
    with Pool(4) as p: r = np.array(p.map(_drive, O, chunksize=1))
    q = pd.read_csv(RES/'posthoc_exact_kappa.csv'); q = q[q.kap == 'sweep']; A = ['DR', 'DR+range', 'DR+range+s']; t = pd.DataFrame({(a, v): r[:, i, j] for i, a in enumerate(A) for j, v in enumerate(('heading deg', 'position cm'))}, index=O)
    d = max(np.abs(r[:, i, j]-q[q.arm == a].set_index('drive')[v][O]).max() for i, a in enumerate(A) if i for j, v in enumerate(('head', 'xy'))); t.loc['mean'] = t.mean(); pd.set_option('display.width', 200); print(t.round(2).to_string()); print('slope against finite difference, max %.1e per m' % e); print('largest difference from posthoc_exact_kappa.csv (sweep) %.1e' % d); assert d < 1e-6; print('PASS')
