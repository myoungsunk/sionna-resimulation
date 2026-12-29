"""Shared paths, calibrated model and loaders. Every script reads only files inside this package."""
from pathlib import Path
import json, numpy as np, pandas as pd
from scipy.optimize import least_squares
ROOT = Path(__file__).resolve().parent.parent; RES = ROOT/'results'; RES.mkdir(exist_ok=True)
CFG = json.loads((ROOT/'coefficients.json').read_bytes()); AX, AY = CFG['geometry']['drive_anchor_m']; H = CFG['geometry']['height_difference_m']; COV = CFG['covariance']
ST = pd.read_csv(ROOT/'calibration/stations_22.csv', encoding='utf-8-sig'); sx = ST.dx.values; C0, A, B = ST.c0.values, ST.a.values, ST.b.values
g0, gA, gB = (np.gradient(v, sx) for v in (C0, A, B))
GR = np.array(COV['horizontal_knots_m']); VS = np.array(COV['V_s']); VR = np.array(COV['V_r_m2'])
FS = dict(w=.8014, Lpsi=13.9762, Lx=.2276)      # s: correlation parameters fixed on 2026-12-28 (22-station sweep)
FR = dict(w=.7157, Lpsi=12.6837, Lx=.4733)      # range
pd.set_option('display.width', 240)

def hs(x, psi):
    """Calibrated observation model of the manuscript (22 stations, linear interpolation over dx). Returns h, dh/dpsi, dh/dx."""
    d = np.clip(x-AX, sx[0], sx[-1]); a, b = np.interp(d, sx, A), np.interp(d, sx, B); c2, s2 = np.cos(2*psi), np.sin(2*psi)
    return np.interp(d, sx, C0)+a*c2+b*s2, -2*a*s2+2*b*c2, np.interp(d, sx, g0)+np.interp(d, sx, gA)*c2+np.interp(d, sx, gB)*s2

def _route(path, win=None, need_s=True):
    f = np.load(path, allow_pickle=False); U, X, T, txn = f['U'], f['X'], f['Tr'], f['txn']; t0, t1 = win if win is not None else f['win']
    T = T[np.isfinite(T).all(1)]; yaw = np.unwrap(T[:, 3]); k = (X[:, 0] >= t0) & (X[:, 0] <= t1) & (X[:, 0] >= T[0, 0]) & (X[:, 0] <= T[-1, 0])
    if need_s: k &= np.isfinite(X[:, 1])
    t = X[k, 0]; d = dict(t=t, s=X[k, 1], rng=X[k, 2], x=np.interp(t, T[:, 0], T[:, 1]), y=np.interp(t, T[:, 0], T[:, 2]), psi=np.interp(t, T[:, 0], yaw), U=U[(U[:, 0] >= t0) & (U[:, 0] <= t1)], T=T, win=(t0, t1))
    h, dh, hx = hs(d['x'], d['psi']); V = np.interp(np.hypot(d['x']-AX, d['y']-AY), GR, VS); d.update(h=h, dh=dh, hx=hx, V=V, e=d['s']-h); d['z'] = d['e']/np.sqrt(V); return d
def load_paper(route, need_s=True): return _route(ROOT/'inputs'/f'{route}.npz', None, need_s)          # manuscript window stored in the file
def load_r30(name, win='data'):
    p = ROOT/'inputs/r30'/f'{name}.npz'
    if win == 'data':
        f = np.load(p, allow_pickle=False); X, T = f['X'], f['Tr']; win = (max(X[0, 0], T[0, 0])-.5, min(X[-1, 0], T[-1, 0]))
    return _route(p, win)
def path_len(d, step=10): return np.hypot(np.diff(d['x'][::step]), np.diff(d['y'][::step])).sum()

def sweep_combos():
    """Station sweep: one row per station x heading (mean and variance of repeated s), noise-model fit, per-station 2psi fit."""
    tx = pd.read_csv(ROOT/'inputs/sweep/sweep_txn.csv'); pt = pd.read_csv(ROOT/'inputs/sweep/station_sweep_points_recal.csv')
    def lag1(x):
        x = np.asarray(x); x = x-x.mean(); return np.nan if len(x) < 8 or x.var() == 0 else (x[1:]*x[:-1]).sum()/(x*x).sum()
    agg = tx.sort_values('txn').groupby(['new_name', 'rf_dir']).s_fp.agg(n='count', s_mean='mean', s_var=lambda x: x.var(ddof=1), r1=lag1).reset_index()
    tx['par'] = tx.txn % 2; po = tx.groupby(['new_name', 'rf_dir', 'par']).s_fp.mean().unstack()
    agg = agg.merge((po[1]-po[0]).rename('odd_minus_even').reset_index(), on=['new_name', 'rf_dir'])
    full = agg.merge(pt, left_on=['new_name', 'rf_dir'], right_on=['station', 'rf_dir'], how='left')
    m = full[full.dx_m.notna() & (full.n >= 15)].copy()
    PA, PB = 10**(m.meas_A_dbm/10), 10**(m.meas_B_dbm/10); m['S'] = PA+PB; m['S_dbm'] = 10*np.log10(m.S); m['s_pow'] = (PA-PB)/(PA+PB)
    s, v, S = m.s_mean.values, m.s_var.values, m.S.values; f1 = (3/8)*(1-s**2)**2; f2 = 1.5*(1+s**2)/S**2
    def fit(use):
        def res(p):
            pred = np.zeros_like(v); k = 0
            for u, f in zip(use, (f1, f2, np.ones_like(v))):
                if u: pred = pred+np.exp(p[k])*f; k += 1
            return np.log(pred)-np.log(v)
        r = least_squares(res, [np.log(.01)]*use[0]+[np.log(np.median(v/f2))]*use[1]+[np.log(1e-4)]*use[2])
        return np.exp(r.x), np.sqrt(np.mean(r.fun**2)), 1-np.sum(r.fun**2)/np.sum((np.log(v)-np.log(v).mean())**2)
    fits = {nm: fit(u) for nm, u in [('eps only', (1, 0, 0)), ('sigma0 only', (0, 1, 0)), ('eps+sigma0 (A2)', (1, 1, 0)), ('eps+sigma0+const', (1, 1, 1)), ('const only', (0, 0, 1))]}
    a, b = fits['eps+sigma0 (A2)'][0]; m['v_pred'] = a*f1+b*f2; m['term1'] = a*f1; m['term2'] = b*f2; m['ad'] = m.dx_m.abs(); rows = []
    for st, g in m.groupby('station'):
        ps = np.deg2rad(g.psi_deg.values); Ad = np.c_[np.ones(len(g)), np.cos(2*ps), np.sin(2*ps)]; c = np.linalg.lstsq(Ad, g.s_mean.values, rcond=None)[0]; eta = np.hypot(c[1], c[2]); psi0 = .5*np.arctan2(c[2], c[1]); r = g.s_mean.values-Ad@c
        rows.append(dict(station=st, dx=g.dx_m.iloc[0], s0=c[0], eta=eta, psi0=np.rad2deg(psi0), fit_rmse=np.sqrt(np.mean(r**2)), n=len(g)))
        m.loc[g.index, 'eta'] = eta; m.loc[g.index, 'sin2D'] = np.abs(np.sin(2*(ps-psi0))); m.loc[g.index, 'resid'] = r
    m['sens'] = 2*m.eta*m.sin2D; m['bound_emp'] = np.rad2deg(np.sqrt(m.s_var)/m.sens); m['bound_mod'] = np.rad2deg(np.sqrt(m.v_pred)/m.sens)
    m['zone'] = pd.cut(m.ad, [0, .45, 1.65, 2.25, 3.5], include_lowest=True, labels=['0-0.45', '0.45-1.65', '1.65-2.25', '2.25-3.4'])
    return m, pd.DataFrame(rows).sort_values('dx'), fits, tx, full

def odo(route):
    """Odometry path of a manuscript route inside its window (dead-reckoned from wheel distance and gyro rate)."""
    with np.load(ROOT/'inputs'/f'{route}.npz', allow_pickle=False) as f: U, X, txn, (t0, t1) = f['U'], f['X'], f['txn'], f['win']
    k = (X[:, 0] >= t0) & (X[:, 0] <= t1); U = U[(U[:, 0] >= t0) & (U[:, 0] <= t1)]; X = X[k]; txn = txn[k]
    dt = np.diff(U[:, 0]); y = np.r_[0, np.cumsum(.5*(U[1:, 2]+U[:-1, 2])*dt)]; ym = np.r_[0, .5*(y[1:]+y[:-1])]; x = np.cumsum(U[:, 1]*np.cos(ym)); z = np.cumsum(U[:, 1]*np.sin(ym)); return U, X, txn, (x, z, y)
def _rho(F, a, b, c, k): return F['w']*np.exp(-np.rad2deg(np.abs((c[k:]-c[:-k]+np.pi) % (2*np.pi)-np.pi))/F['Lpsi']-np.hypot(a[k:]-a[:-k], b[k:]-b[:-k])/F['Lx'])
def kap_lag(route, F, K, rng_only):
    """Variance inflation along the odometry path, fixed number of lags (rule of kappa_fixed_paper_20261228: 100 lags for s, 50 for range)."""
    U, X, txn, (x, z, y) = odo(route); t = X[np.isfinite(X[:, 2]), 0] if rng_only else X[:, 0]; t = t[(t >= U[0, 0]) & (t <= U[-1, 0])]; a, b, c = (np.interp(t, U[:, 0], v) for v in (x, z, y)); n = len(t)
    return 1+2*sum(_rho(F, a, b, c, k).sum() for k in range(1, min(K+1, n)))/n
def kap_time(route, F, rng_only, stride=1, offset=0, horizon=30.15):
    """Same model for the updates that remain after keeping one transaction pair in `stride`: pairs within 30 s."""
    U, X, txn, (x, z, y) = odo(route); m = ((txn//2) % stride == offset) & (np.isfinite(X[:, 2]) if rng_only else np.isfinite(X[:, 1])); t = X[m, 0]; t = t[(t >= U[0, 0]) & (t <= U[-1, 0])]
    a, b, c = (np.interp(t, U[:, 0], v) for v in (x, z, y)); n = len(t); tot = 0.; k = 1
    while k < n:
        ok = (t[k:]-t[:-k]) <= horizon
        if not ok.any(): break
        tot += _rho(F, a, b, c, k)[ok].sum(); k += 1
    return 1+2*tot/n, n
