"""ADDED after A4: how long one correction lives against how long the heading error keeps its sign; checks without a verdict (prefix, packet time, kappa rows)."""
from branch import *
@njit(parallel=True, cache=True)
def live(U, X, KS, KR, ix, tick, pre, P, GK, R3, H_, step):
    n, S = pre.shape[0], pre.shape[1]; O = np.full((n, S, H_+1, 2), np.nan)
    for a in prange(n):
        if a % step: continue
        for q in range(S):
            xi = ix[a]; r = np.full((2, H_, 3), np.nan)
            for j in range(2): s, C = pre[a, q].copy(), P[a, q].copy(); pol(s, C, X[xi, 1], KS[xi], 4. if j else 1., 0); O[a, q, 0, j] = s[2]; e1, e2, c = np.empty(H_), np.empty(H_), np.empty((H_, 3)); roll(U, X, KS, KR, xi+1, tick[a], s, C, 0, GK[a], R3[a], GK[a, H_], e1, e2, c, r[j])
            O[a, q, 1:, 0] = r[0, :, 0]; O[a, q, 1:, 1] = r[1, :, 0]
    return O
if __name__ == '__main__':
    SH, M = (pickle.load(open(W/f'{q}.pkl', 'rb')) for q in ('shadow', 'm')); rows = []; TAU = (0, 5, 15, 30, 60, 120)
    for n in DR:
        sh = SH[n]; U, X, T, x0, ks, kr = drive(n); k, R3, nn = marks(U, T, sh['t'], 120); GK = np.concatenate([k, nn[:, None]], 1).astype(np.int64); O = live(U, X, ks, kr, sh['ix'], sh['tick'], np.ascontiguousarray(sh['pre']), np.ascontiguousarray(sh['P']), GK, np.ascontiguousarray(R3), 120, 8); sel = (np.arange(len(k)) % 8 == 0) & (nn >= 120); d = O[sel][..., 1]-O[sel][..., 0]; g, h = sh['grid'][2:]; t0 = np.interp(U[sh['tick'], 0], T[:, 0], T[:, 3]); e0 = D*wrap(O[sel][:, :, 0, 0]-t0[sel][:, None])
        for tau in TAU: e = e0 if tau == 0 else D*wrap(O[sel][:, :, tau, 0]-R3[sel][:, tau-1, 2][:, None]); rows.append(dict(drive=n, tau=tau, correction_left=np.abs(d[:, :, tau]).sum()/np.abs(d[:, :, 0]).sum(), error_corr=np.mean([(e0[:, q]*e[:, q]).sum()/np.sqrt((e0[:, q]**2).sum()*(e[:, q]**2).sum()) for q in range(20)]), same_sign=(np.sign(e0) == np.sign(e)).mean()))
    d = pd.DataFrame(rows); d.to_csv(RES/'a5_lifetime.csv', index=False, float_format='%.6g'); d['route'] = d.drive.map(GRP); g = d.groupby(['route', 'tau'], sort=False).mean(numeric_only=True); print(g.unstack().round(2).to_string())
    print('\nprefix check: log cut at half, all states up to the cut')
    for n in ('Loop', 'c2a'):
        U, X, T, x0, ks, kr = drive(n); c = U[len(U)//2, 0]; a = full(U, X, ks, kr, x0, sched(SH[n], M['U5'][n]), 0, P0)[0]; i, j = U[:, 0] <= c, X[:, 0] <= c; b = full(U[i], X[j], ks[j], kr[j], x0, sched(SH[n], M['U5'][n])[j], 0, P0)[0]; print(n, np.abs(a[:i.sum()]-b).max())
    rows = []
    for kap in ('sweep', 'online', 'online_start'):
        for n in DR:
            f = value(SH[n], sched(SH[n], M['F'][n]), 0, kap)
            if kap == 'sweep': f0 = f
            base = value(SH[n], sched(SH[n], M['F'][n]))
            for a in ('F', 'Qhist', 'U5'): v = value(SH[n], sched(SH[n], M[a][n]), 0, kap); rows.append(dict(kappa=kap, arm=a, drive=n, head=np.median(v[0]), xy=np.median(v[1]), gain_same_row=np.median(f[0]-v[0]), gain_vs_sweepF=np.median(base[0]-v[0])))
    d = pd.DataFrame(rows); d.to_csv(RES/'kappa_rows.csv', index=False, float_format='%.6g'); d['route'] = d.drive.map(GRP); g = d.groupby(['kappa', 'arm', 'route'], sort=False).mean(numeric_only=True); s = g.groupby(['kappa', 'arm'], sort=False).mean(); s['better_vs_row'] = (g.gain_same_row > 0).groupby(['kappa', 'arm'], sort=False).sum(); s['better_vs_F'] = (g.gain_vs_sweepF > 0).groupby(['kappa', 'arm'], sort=False).sum(); print(s.round(4).to_string())
    rows = []
    for n in DR: b = run(n)[2]; rows.append(dict(drive=n, **{f'{int(1e3*s)} ms': np.median(run(n, shift=s)[2][0]) for s in (0., .045, .1)}, **{f'gain {int(1e3*s)} ms': np.median(b[0]-run(n, shift=s)[2][0]) for s in (.045, .1)}))
    d = pd.DataFrame(rows).set_index('drive'); d.to_csv(RES/'packet_time.csv', float_format='%.6g'); d.loc['group mean'] = d.groupby(GRP).mean().mean(); print(d.round(3).to_string())
