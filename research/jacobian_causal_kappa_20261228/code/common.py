"""Data, stop masks and kappas shared by the runs of this folder."""
import sys; sys.path[:0] = ['/home/user/w/job', str(__import__('pathlib').Path(__file__).parent)]
from worlds import *; import kernj, kernz
O = ['Loop', 'Zigzag', 'B', 'b_seam055', 'c2a', 'c2s', 'c2orig', 'c2t']; RES = Path(__file__).resolve().parent.parent/'results'
def get(n):
    U, X, T = load(n, 'data'); X = X.copy(); z = X[:, 2]; X[~((z > .5) & (z < 15)), 2] = np.nan; return U, X, T
def rho(U, t, F, K):
    """rho[j, k-1] between packet j and packet j-k; odometry only"""
    dt = np.diff(U[:, 0]); y = np.r_[0, np.cumsum(.5*(U[1:, 2]+U[:-1, 2])*dt)]; ym = np.r_[0, .5*(y[1:]+y[:-1])]; a, b, c = (np.interp(t, U[:, 0], v) for v in (np.cumsum(U[:, 1]*np.cos(ym)), np.cumsum(U[:, 1]*np.sin(ym)), y)); R = np.zeros((len(t), K))
    for k in range(1, min(K, len(t)-1)+1): dp = np.rad2deg(np.abs((c[k:]-c[:-k]+np.pi) % (2*np.pi)-np.pi)); R[k:, k-1] = F['w']*np.exp(-k/F['tau']-dp/F['Lpsi']-np.hypot(a[k:]-a[:-k], b[k:]-b[:-k])/F['Lx'])
    return R
def straight(F, K, dt, v=.03): k = np.arange(1, K+1); return float(1+2*np.sum(F['w']*np.exp(-k/F['tau']-v*dt*k/F['Lx'])))
SW_S, SW_R = straight(FS, 100, .3), straight(FR, 50, .6)
def kappas(n):
    """dict of (ks, kr) per packet row of X; range kappa at rows without a valid range = value of the last valid one"""
    U, X, T = get(n); ps = np.arange(len(X)); pr = np.flatnonzero(np.isfinite(X[:, 2])); o = {}; Rm = {}
    for nm, ix, F, K, sw in (('s', ps, FS, 100, SW_S), ('r', pr, FR, 50, SW_R)):
        R = rho(U, X[ix, 0], F, K); r = R.sum(1); on = 1+2*np.cumsum(r)/np.arange(1, len(r)+1); lc = 1+2*r; el = X[ix, 0]-X[0, 0]; f = lambda v: v[np.clip(np.searchsorted(ix, ps, 'right')-1, 0, None)]
        o[nm] = dict(whole=np.full(len(X), on[-1]), online=f(on), online_start=f(np.where(el < 30, np.maximum(on, sw), on)), local=f(lc), sweep=np.full(len(X), sw)); Rm[nm] = R
    o['s']['whole'][:] = Path_(U, X[:, 0], 100).kappa(FS); o['r']['whole'][:] = Path_(U, X[pr, 0], 50).kappa(FR)
    return o, Rm
def still(U, hold=1., causal=True):
    a = (np.abs(U[:, 1]) < 1e-6) & (np.abs(U[:, 2]) < np.deg2rad(.5)); z = np.zeros(len(U), bool); t0 = None; runs = []
    if causal:
        for k in range(len(U)):
            if not a[k]: t0 = None; continue
            if t0 is None: t0 = U[k, 0]
            z[k] = U[k, 0]-t0 >= hold
        return z
    e = np.flatnonzero(np.diff(np.r_[0, a, 0]))
    for i, j in zip(e[::2], e[1::2]):
        if U[j-1, 0]-U[i, 0] >= hold: z[i:j] = 1
    return z
def boot(v, n=10000): g = np.random.default_rng(20261228); v = np.asarray(v); return np.quantile(v[g.integers(0, len(v), (n, len(v)))].mean(1), (.025, .975))
