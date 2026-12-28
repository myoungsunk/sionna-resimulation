"""What the sweep-only kappa is at .06 m/s, and what happens if the .03 m/s values are used on a drive that runs at .06. No drive at .06 is scored (LF, LR untouched).
1 kappa from common.py's own formula straight(F, K, dt, v), only v changed.
2 IMITATED .06 m/s on the eight drives measured near .03: time halved, gyro rate doubled, and every second pair of packets kept (a pair = one s with range + one s
  without), so the packet interval stays .3 s and the distance between packets doubles. Two halves of the packets, averaged. The turns also run twice as fast, and
  gyro and wheel noise are those of the slow drive, so this shows the effect of kappa, not the accuracy of a real .06 drive.
3 The same mismatch at the real speed: kappas too large by the same factors on the unchanged drives."""
from score1s import *
V = (.03, .06); KS = {v: (straight(FS, 100, .3, v), straight(FR, 50, .6, v)) for v in V}; F_ = [KS[.03][i]/KS[.06][i] for i in (0, 1)]
def fast(n, ph):
    U, X, T = (v.copy() for v in get(n)); a = U[0, 0]; X = X[(np.arange(len(X))//2) % 2 == ph]
    for v in (U, X, T): v[:, 0] = a+(v[:, 0]-a)/2
    U[:, 2] *= 2; return U, X, T
def f(n):
    R = []
    for ph in (0, 1):
        D = fast(n, ph)
        for v in V: R.append(dict(drive=n, case='imitated .06', ph=ph, kappa=f'for {v}', **score(*D, ks=KS[v][0], kr=KS[v][1])[0]))
    D = get(n)
    for nm, k in (('right', KS[.03]), ('too large', (KS[.03][0]*F_[0], KS[.03][1]*F_[1]))): R.append(dict(drive=n, case='real .03', ph=0, kappa=nm, **score(*D, ks=k[0], kr=k[1])[0]))
    U, X, _ = get(n); w = Path_(U, X[:, 0], 100).kappa(FS); G = [fast(n, p) for p in (0, 1)]; return R, dict(drive=n, slow=w, fast=np.mean([Path_(g[0], g[1][:, 0], 100).kappa(FS) for g in G]))
if __name__ == '__main__':
    pd.set_option('display.width', 220); print('sweep-only kappa (s, range):', {v: tuple(round(x, 2) for x in KS[v]) for v in V}, 'factor', np.round(F_, 2))
    print('time step between packets kept:', {n: np.round(np.median(np.diff(fast(n, 0)[1][:, 0])), 3) for n in O[:2]}, 'share with range', {n: np.isfinite(fast(n, 0)[1][:, 2]).mean().round(2) for n in O[:2]})
    with Pool(4) as p: r = p.map(f, O, chunksize=1)
    D = pd.DataFrame(sum((x[0] for x in r), [])); D.to_csv(OUT/'kappa_speed_runs.csv', index=False, float_format='%.6g'); print('kappa of s along the driven path, real and imitated speed'); print(pd.DataFrame([x[1] for x in r]).set_index('drive').round(1).T.to_string())
    g = D.groupby(['case', 'kappa', 'drive'])[['DR+range 1s', 'DR+range+s 1s', 'DR+range+s xy 1s', 'main', 'aux', 'nees']].mean()
    for c in ('DR+range+s 1s', 'DR+range 1s', 'main', 'aux', 'DR+range+s xy 1s', 'nees'): t = g[c].unstack('drive')[O]; t['mean'] = t.mean(axis=1); print(c); print(t.round(2).to_string())
