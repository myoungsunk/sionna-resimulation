"""Stage 3 (R3, R4): range-residual substitution experiments on the unchanged C6 filter (diagnosis only).
e_r = r - [ell_ref + b0 + b1 d^2/ell^2], ell from the LiDAR reference, drive-frame anchor. No dynamic b_r subtracted.
Only leg-A range values inside the evaluation window are replaced; polarization and odometry are untouched."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, '/home/user/work/palo_final/code'); import ekf_diag as D
NREP = int(sys.argv[1]) if len(sys.argv) > 1 else 20
OUT = 'out'; rng = np.random.default_rng(20261222)
b0 = D.CONFIG['range_model']['b0_m_fixed'] if hasattr(D, 'CONFIG') else None
import ekf as E; b0, b1 = E.CONFIG['range_model']['b0_m_fixed'], E.CONFIG['range_model']['b1_m_fitted']; H = E.H
def prep(route):
    d = D.load(route); X = d['X'].copy(); Tr = d['Tr']; t0, t1 = d['win']
    xr, yr, yaw = (np.interp(X.t, Tr.t, Tr[k]) for k in ('x', 'y', 'yaw'))
    rho2 = (xr-D.AXd)**2 + (yr-D.AYd)**2; ell = np.sqrt(rho2 + H*H); model = ell + b0 + b1*rho2/(ell*ell)
    v = X.t.between(t0, t1) & np.isfinite(X.range_direct_m) & (X.range_direct_m > 0.5) & (X.range_direct_m < 15)
    e = (X.range_direct_m - model).where(v)
    cell_x = np.floor((xr - D.AXd)/0.25); dirn = np.sign(np.cos(yaw)); dbin = np.floor(np.sqrt(rho2)/0.25)
    return dict(d=d, X=X, v=v.values, e=e.values, model=model, cell=cell_x*10 + dirn, dbin=dbin, t=X.t.values)
def stats(P):
    e = P['e'][P['v']]; return dict(n=int(len(e)), mean_cm=100*e.mean(), rms_cm=100*np.sqrt(np.mean(e**2)), rms_demeaned_cm=100*e.std(), lag1=float(np.corrcoef(e[1:], e[:-1])[0, 1]), neg_frac=float(np.mean(e < 0)))
def with_e(P, enew):
    X = P['X'].copy(); r = X.range_direct_m.values.copy(); r[P['v']] = P['model'][P['v']] + enew; X['range_direct_m'] = r; return X
def shuffle_within(e, keys):
    out = e.copy()
    for k in np.unique(keys):
        i = np.where(keys == k)[0]; out[i] = e[rng.permutation(i)]
    return out
def block_shuffle(e, t, L=30.0):
    blk = np.floor((t - t[0])/L).astype(int); ub = np.unique(blk); order = rng.permutation(ub)
    return np.concatenate([e[blk == b] for b in order])[:len(e)]
def ar1(e):
    m, s, r = e.mean(), e.std(), np.corrcoef(e[1:], e[:-1])[0, 1]; z = np.empty(len(e)); z[0] = rng.normal()
    for i in range(1, len(e)): z[i] = r*z[i-1] + np.sqrt(1-r*r)*rng.normal()
    return m + s*z
rows = []
def go(route, cond, rep, enew, P, arms=('H1',)):
    X = with_e(P, enew) if enew is not None else P['X']
    for a in arms:
        per, *_ = D.run(route, a, X=X); h, p = D.table(per)
        rows.append(dict(route=route, condition=cond, rep=rep, arm=a, head_deg=h, pos_cm=p, e_mean_cm=100*np.mean(enew) if enew is not None else np.nan))
for route in ('Loop', 'Zigzag'):
    P = prep(route); e = P['e'][P['v']]; t = P['t'][P['v']]; cell = P['cell'][P['v']]; dbin = P['dbin'][P['v']]
    st = stats(P); st['route'] = route; json.dump(st, open(f'{OUT}/R3_residual_stats_{route}.json', 'w'), indent=1); print(st, flush=True)
    cm = pd.Series(e).groupby(cell).transform('mean').values
    go(route, 'R3-0 real', 0, None, P, ('H0', 'H1', 'H2'))
    go(route, 'perfect (model of reference)', 0, np.zeros_like(e), P, ('H1', 'H2'))
    go(route, 'R3-1 mean removed', 0, e - e.mean(), P, ('H1', 'H2'))
    go(route, 'R3-5 spatial cell mean only', 0, cm, P, ('H1', 'H2'))
    go(route, 'R3-7 cell mean removed (order kept)', 0, e - cm, P, ('H1', 'H2'))
    go(route, 'R3-1b mean only (constant)', 0, np.full_like(e, e.mean()), P, ('H1',))
    for k in range(NREP):
        go(route, 'R3-2 shuffle all', k, rng.permutation(e), P)
        go(route, 'R3-2b mean removed + shuffle', k, rng.permutation(e - e.mean()), P)
        go(route, 'R3-3 shuffle within 0.25 m distance bins', k, shuffle_within(e, dbin), P)
        go(route, 'R3-4 shuffle within x-bin x direction cells', k, shuffle_within(e, cell), P)
        go(route, 'R3-6 30 s block shuffle', k, block_shuffle(e, t), P)
        go(route, 'AR(1) synthetic, same mean/sd/lag-1', k, ar1(e), P)
    pd.DataFrame(rows).to_csv(f'{OUT}/R3_runs.csv', index=False)
df = pd.DataFrame(rows); df.to_csv(f'{OUT}/R3_runs.csv', index=False)
s = df.groupby(['route', 'condition', 'arm']).agg(n=('rep', 'size'), head_median=('head_deg', 'median'), head_p05=('head_deg', lambda v: np.percentile(v, 5)),
    head_p95=('head_deg', lambda v: np.percentile(v, 95)), pos_median=('pos_cm', 'median')).reset_index()
s.to_csv(f'{OUT}/R3_summary.csv', index=False); print(s.round(2).to_string())
