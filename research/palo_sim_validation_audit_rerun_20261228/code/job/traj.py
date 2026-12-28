"""Truth paths for B2, B6, B4 (exact unicycle paths) and the RT poses they need. Coordinates relative to the anchor."""
from worlds import *
from scipy.ndimage import gaussian_filter1d as gf
OM = 1.82; TRK = .144
def rebuild(t, x, y, p):
    """nodes -> gyro at nodes (trapezoid consistent), wheel step, exact unicycle truth"""
    w = np.gradient(p, t); dps = .5*(w[1:]+w[:-1])*np.diff(t); psi = p[0]+np.r_[0, np.cumsum(dps)]; pm = .5*(psi[1:]+psi[:-1]); ds = np.r_[0, np.diff(x)*np.cos(pm)+np.diff(y)*np.sin(pm)]; X = x[0]+np.r_[0, np.cumsum(ds[1:]*np.cos(pm))]; Y = y[0]+np.r_[0, np.cumsum(ds[1:]*np.sin(pm))]; return dict(t=t, ds=ds, w=w, x=X, y=Y, p=psi)
def smooth(name):
    U, X, T, P = pose(name); t = U[:, 0]; s = 1/np.median(np.diff(t)); x, y, p = (gf(np.interp(t, T[:, 0], T[:, k]), s) for k in (1, 2, 3)); return t, x-kern.AX, y-kern.AY, p, X
def drive(name): t, x, y, p, X = smooth(name); return rebuild(t, x, y, p), X
def scaled(name, v):
    t, x, y, p, X = smooth(name); r = rebuild(t, x, y, p); da = np.abs(r['ds']); dp = np.abs(np.r_[0, np.diff(r['p'])]); st = np.maximum(da/v, dp/min(v/TRK, OM)); k = st > .02*np.median(np.diff(t)); T = np.cumsum(st); u = np.arange(0, T[-1], .05); keep = np.r_[True, np.diff(T) > 1e-9]; f = lambda q: gf(np.interp(u, T[keep], q[keep]), 4); return rebuild(u, f(r['x']), f(r['y']), f(r['p']))
def at(r, t): return tuple(np.interp(t, r['t'], r[k]) for k in ('x', 'y', 'p'))
def office(n):
    d = pd.read_csv(f'/home/user/w/office/research/OFFICE_DATA_ALL_20261118/maps/inputs/{n}_ROUTE_POSE.csv'); p = np.unwrap(np.deg2rad(d.yaw_body_deg.to_numpy(float))); u = np.arange(0, d.t_s.iloc[-1], .05); return rebuild(u, *(gf(np.interp(u, d.t_s, q), 4) for q in (d.x_m.to_numpy()-5., d.y_m.to_numpy()-2.2, p)))
SPEED = (.02, .1, .3, .5)
if __name__ == '__main__':
    J = {}
    for n in DRV:
        r, X = drive(n); J[f'b2_{n}'] = np.c_[at(r, X[:, 0])]
        for v in SPEED:
            r = scaled(n, v); t = np.arange(.3, r['t'][-1]-.04, .3); J[f'b6_{n}_{v}_A'] = np.c_[at(r, t)]; J[f'b6_{n}_{v}_B'] = np.c_[at(r, t+.032)]
            if v in (.02, .5): print(n, v, 'dur %.0f s' % r['t'][-1], 'updates', len(t), 'path rebuilt end error', np.round(np.hypot(r['x'][-1]-scaled(n, .02)['x'][-1], r['y'][-1]-scaled(n, .02)['y'][-1]), 3), 'max yaw rate %.0f' % np.rad2deg(np.abs(r['w']).max()))
    for n in ('O01', 'O02', 'O03'): r = office(n); t = np.arange(.3, r['t'][-1]-.04, .3); J[f'b4_{n}'] = np.c_[at(r, t)]; print(n, len(t), r['x'].min(), r['x'].max(), r['y'].min(), r['y'].max())
    J['b4_sweep'] = np.c_[PX, PY, PSI]; np.savez('/home/user/w/tr/poses.npz', **J); print('positions', sum(len(v) for k, v in J.items()))
