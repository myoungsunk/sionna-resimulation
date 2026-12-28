exec(open('/root/w/coef.py').read().split("M, T, L = coef")[0])
from itertools import combinations
g = SW.dx.diff().ge(.05).cumsum().values; nm = [SW.station[g == k].tolist() for k in range(22)]; dxs = S22.dx.values
PO['st'] = PO.station.map({n: k for k, v in enumerate(nm) for n in v}); q = 2*np.deg2rad(PO.psi_deg.values); X = np.c_[np.ones(len(PO)), np.cos(q), np.sin(q)]; px = PO.dx_m.values; st_ = PO.st.values
def cls(i, j):
    a, b = abs(dxs[i]), abs(dxs[j]); return 'ends' if min(a, b) > 2.4 else 'inner' if max(a, b) < 1.2 else 'middle' if min(a, b) >= 1.2 and max(a, b) <= 2.4 else 'mixed'
rng = np.random.default_rng(0)
for c in ('s_PRIMARY', 'rt', 'los'):
    ok = np.isfinite(PO[c].values); y = PO[c].values; C = pd.DataFrame([np.linalg.lstsq(X[m := (PO.station.values == n) & ok], y[m], rcond=None)[0] for n in SW.station]).groupby(g).mean().values; R = []
    for i in range(11):
        for j in range(12, 22):
            s = [i, 11, j]; pr = sum(np.interp(px, dxs[s], C[s, k])*X[:, k] for k in range(3)); m = ok & ~np.isin(st_, s); R.append((cls(i, j), np.sqrt(np.mean((y-pr)[m]**2)), np.sqrt(np.mean((y-pr)[m & (abs(px) > 2.4)]**2))))
    R = pd.DataFrame(R, columns=['c', 'all', 'far']); fl = np.sqrt(np.mean((y-sum(C[st_, k]*X[:, k] for k in range(3)))[ok]**2)); print(c, 'in-sweep 3-term residual', fl.round(3)); print(R.groupby('c').median().round(3).T.to_string())
