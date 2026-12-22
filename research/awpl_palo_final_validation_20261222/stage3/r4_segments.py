"""R4: where does the Loop heading error grow? Split every interval between consecutive range updates by motion
(turning if the reference heading changes > 0.5 deg over the interval, else straight) and by horizontal distance to the
anchor (< 0.5 m near, else far). Per seed: summed heading-error change, summed direct range correction, and the
range-driven b_g increments' contribution to the final error. Unchanged C6 filter (stage2 logs)."""
import numpy as np, pandas as pd, sys
sys.path.insert(0, '/home/user/work/palo_final/code'); import ekf_diag as D
rows = []
for arm in ('H1', 'H2'):
    z = np.load(f'/home/user/work/palo_final/stage2/out/log_Loop_{arm}.npz'); m = z['q'] == 'r'
    t = z['t'][m]; psi = z['psi'][m]; psir = z['psir'][m]; dps = z['dpsi'][m]; dbg = z['dbg'][m]; xr = z['xr'][m]; yr = z['yr'][m]
    e = psi - psir[:, None]                       # before-update error at each range update (unwrapped)
    de = np.diff(e, axis=0)                       # change between consecutive range updates (includes the update at k)
    turn = np.abs(np.rad2deg(np.diff(psir))) > 0.5
    near = np.hypot(xr[:-1]-D.AXd, yr[:-1]-D.AYd) < 0.5
    tend = t[-1]; bias_c = -dbg[:-1]*(tend - t[:-1, None])
    dur = np.diff(t)
    for mot in (False, True):
        for nr in (False, True):
            k = (turn == mot) & (near == nr)
            rows.append(dict(arm=arm, motion='turn' if mot else 'straight', zone='near <0.5 m' if nr else 'far', time_frac=float(dur[k].sum()/dur.sum()),
                n_updates=int(k.sum()), d_e_psi_deg=float(np.rad2deg(np.median(de[k].sum(0)))), direct_range_deg=float(np.rad2deg(np.median(dps[:-1][k].sum(0)))),
                range_bias_path_deg=float(np.rad2deg(np.median(bias_c[k].sum(0)))), abs_d_e_psi_per_100s_deg=float(np.rad2deg(np.median(np.abs(de[k].sum(0))))/max(dur[k].sum(), 1e-9)*100)))
df = pd.DataFrame(rows); df.to_csv('out/R4_segments.csv', index=False); print(df.round(3).to_string())
