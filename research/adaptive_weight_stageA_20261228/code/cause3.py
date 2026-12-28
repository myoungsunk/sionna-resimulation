"""Follow-ups, written after cause.py and cause2.py had been seen. usage: cause3.py now|map
now: nu is mostly the s error (88-97 % of nu^2 at the weakened updates), so the filter's own PRESENT |nu| tells which s is wrong. Rule without fitting: m = clip(nu^2/(g V), 1, cap), g = mean e^2/V of the other route groups. The rules of Stage A had left the present nu out.
     Also: does the loss of U5 and Qhist go away when the constant gyro bias is taken out?
map: the main arm of mapbias.py for every one of the 27 fixed parameter sets, no choice inside the folds."""
from cause import *
@njit(parallel=True, cache=True)
def nurun(U, X, KS, KR, x0, P0, g, cap, pw):
    n, N, S = len(U), len(X), len(x0); HI = np.empty((n, 5, S)); M = np.ones((N, S))
    for q in prange(S):
        s = np.zeros(5); s[:3] = x0[q]; P = P0.copy(); xi = 0; HI[0, :, q] = s
        for k in range(1, n):
            dt = U[k, 0]-U[k-1, 0]; prop(s, P, dt, U[k, 1], .5*(U[k, 2]+U[k-1, 2])*dt)
            while xi < N and X[xi, 0] <= U[k, 0]:
                if np.isfinite(X[xi, 2]): rng(s, P, X[xi, 2], KR[xi])
                if np.isfinite(X[xi, 1]):
                    a, B = s.copy(), P.copy(); o = pol(a, B, X[xi, 1], KS[xi], 1., 0); r = o[4]**2/(g*o[5]/KS[xi]); m = min(max(r if pw == 2 else np.sqrt(r), 1.), cap)
                    if pw == 0: m = cap if r > 4 else 1.
                    M[xi, q] = m; pol(s, P, X[xi, 1], KS[xi], m, 0)
                xi += 1
            HI[k, :, q] = s
    return HI, M
if __name__ == '__main__':
    SH, M_ = (pickle.load(open(W/f'{q}.pkl', 'rb')) for q in ('shadow', 'm')); part = sys.argv[1]; rows = []
    if part == 'now':
        r = {n: (SH[n]['e']**2/np.interp(SH[n]['r'], VK, VS)).mean() for n in DR}
        for n in DR:
            sh = SH[n]; f = sh['grid']; U, X, T, x0, ks, kr = drive(n); o = [np.mean([r[a] for a in DR if GRP(a) == h]) for h in GROUPS if h != GRP(n)]; g = float(np.mean(o))
            for lab, cap, pw in (('present nu^2, m 1..4', 4., 2), ('present nu^2, no cap', 1e6, 2), ('present |nu| (Huber), no cap', 1e6, 1), ('drop s with |nu| > 2 sigma', 1e6, 0)): HI, m = nurun(U, X, ks, kr, x0, P0, g, cap, pw); v = grid(U, T, HI); rows.append(dict(arm=lab, drive=n, gain=np.median(f[0]-v[0]), harm=np.median(v[1]-f[1]), weakened=(m[sh['ix']] > 1).mean()))
            dt = np.diff(U[:, 0]); y = np.r_[0, np.cumsum(.5*(U[1:, 2]+U[:-1, 2])*dt)]; bias = np.polyfit(U[:, 0], y-np.interp(U[:, 0], T[:, 0], T[:, 3]), 1)[0]; Ug = U.copy(); Ug[:, 2] -= bias; q = {a: grid(U, T, full(Ug, X, ks, kr, x0, np.ascontiguousarray(sched(sh, M_[a][n])), 0, P0)[0]) for a in ('F', 'U5', 'Qhist')}
            for a in ('U5', 'Qhist'): rows.append(dict(arm=f'{a}, gyro bias taken out of both filters', drive=n, gain=np.median(q['F'][0]-q[a][0]), harm=np.median(q[a][1]-q['F'][1]), weakened=np.nan))
        d = pd.DataFrame(rows); d.to_csv(RES/'cause_present_nu.csv', index=False, float_format='%.6g'); print(show(d, 'gain').round(3).to_string()); print(show(d, 'harm').round(2).to_string()); print(show(d, 'weakened').round(2).to_string())
    else:
        import mapbias as mb; t0 = time.time(); D_ = {n: (np.ascontiguousarray(np.stack([SH[n]['ref'][:, 0]-AX, SH[n]['ref'][:, 1]-AY, SH[n]['ref'][:, 2]], 1)), np.ascontiguousarray(SH[n]['e'])) for n in DR}
        for hx in mb.HXY:
            for hp in mb.HPSI:
                for g in GROUPS:
                    tr = [n for n in DR if GRP(n) != g]; q = np.stack(np.meshgrid(mb.GX, mb.GY, mb.GP, indexing='ij'), -1).reshape(-1, 3); B = mb.combine(q, tr, D_, hx, hp, mb.LAMB)
                    for l, b in zip(mb.LAMB, B):
                        T = np.ascontiguousarray(b.reshape(len(mb.GX), len(mb.GY), len(mb.GP)))
                        for n in [a for a in DR if GRP(a) == g]: v = mb.runb(n, T); f = SH[n]['grid']; rows.append(dict(h_xy=hx, h_psi=hp, lam=l, drive=n, gain=np.median(f[0]-v[0]), harm=np.median(v[1]-f[1])))
                print(hx, hp, round(time.time()-t0), 's', flush=True)
        d = pd.DataFrame(rows); d.to_csv(RES/'map_all_parameters.csv', index=False, float_format='%.6g'); t = show(d, 'gain', ('h_xy', 'h_psi', 'lam')); t['harm'] = show(d, 'harm', ('h_xy', 'h_psi', 'lam'))['median']; print(t.round(3).to_string()); print('sets that meet the criterion', int(((t['median'] >= .2) & (t.better >= 5) & (t.harm <= 1)).sum()), 'of', len(t))
