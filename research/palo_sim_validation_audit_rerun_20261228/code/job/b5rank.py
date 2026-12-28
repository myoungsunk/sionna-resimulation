from b1full import *
ANC = [(1.311, .9), (5.311, -.9), (1.311, -.9)]
def H_(kind, dx, dy, p, D=.16):
    x, y = dx, dy; r2 = np.maximum(x*x+y*y, 1e-9); L = np.sqrt(r2+H*H); z = 0*x; e = lambda ax, ay: np.stack([(x-ax)/np.sqrt((x-ax)**2+(y-ay)**2+H*H), (y-ay)/np.sqrt((x-ax)**2+(y-ay)**2+H*H), z], 1)
    if kind == 'r': return e(0, 0)/.1
    if kind == 'phi': return np.stack([-y/r2, x/r2, z], 1)/np.deg2rad(5)*(np.sqrt(r2)/L)[:, None]
    if kind == 'beta': return np.stack([-y/r2, x/r2, z-1], 1)/np.deg2rad(5)*(np.sqrt(r2)/L)[:, None]
    if kind == 'two':
        o = 0
        for s in (1, -1): X, Y = x+s*D/2*np.cos(p), y+s*D/2*np.sin(p); l = np.sqrt(X*X+Y*Y+H*H); o = o+s*np.stack([X/l, Y/l, s*D/2*(-X*np.sin(p)+Y*np.cos(p))/l], 1)
        return o/.042
    if kind.startswith('a'): a = ANC[int(kind[1])]; return e(a[0]-kern.AX, a[1]-kern.AY)/.1
    if kind == 's': c = {**C22, 'kr': 25., 'ks': 38.}; m = np.ones(len(x), bool); return rows(x, y, p, m, m, c, 's')[0][0]
def rk(kinds, x, y, p):
    P = np.zeros((len(x), 3, 3)); P[:, range(3), range(3)] = 1; P[:, 0, 2] = -(y-y[0]); P[:, 1, 2] = x-x[0]; A = np.concatenate([np.einsum('ni,nij->nj', H_(k, x, y, p), P) for k in kinds]+[np.zeros((3, 3))]); _, s, v = np.linalg.svd(A, full_matrices=False); s = s**2; r = int((s > 1e-10*s[0]).sum()); xi = np.array([-y[0], x[0], 1.]); ph = np.array([-y[0], x[0], 0]); n = v[-1]; N = v[r:]
    head = np.linalg.norm(N[:, 2]) if len(N) else 0.; return r, s[-1]/s[0], (ang(N, xi) if r < 3 else np.nan), (ang(N, ph) if r < 3 else np.nan), head
M = {'range only': ['r'], 'range+beta (tag AoA)': ['r', 'beta'], 'range+phi (anchor AoA)': ['r', 'phi'], 'two tags': ['r', 'two'], '2 anchors': ['r', 'a0'], '3 anchors': ['r', 'a0', 'a1'], '4 anchors': ['r', 'a0', 'a1', 'a2'], 'range+s': ['r', 's']}
t = np.linspace(0, 1, 34); TR = {n: pose(n)[3] for n in DRV}
for nm, k in M.items():
    w = [rk(k, a[0], a[1], np.unwrap(a[2])) for a in TR.values()]; q = [rk(k, *(np.full(5, v) for v in (x, y, p))) for x, y, p in zip(PX, PY, PSI) if np.hypot(x, y) > .05]; q = np.array(q)
    ln = rk(k, -2+1*t, 0*t+.3, 0*t); tu = rk(k, 0*t-1.5, 0*t+.3, 2*np.pi*t); print('%-24s whole drives rank %s ratio %.1g..%.1g null-xi %.1f | line %d | turn in place %d | standstill rank %s, null: xi %.1f phi %.1f, heading part of null max %.2f med %.2f' % (nm, sorted({x[0] for x in w}), min(x[1] for x in w), max(x[1] for x in w), np.nanmedian([x[2] for x in w]) if w[0][0] < 3 else np.nan, ln[0], tu[0], dict(zip(*np.unique(q[:, 0].astype(int), return_counts=True))), np.nanmedian(q[:, 2]) if (q[:, 0] < 3).any() else np.nan, np.nanmedian(q[:, 3]) if (q[:, 0] < 3).any() else np.nan, q[:, 4].max(), np.median(q[:, 4])))
