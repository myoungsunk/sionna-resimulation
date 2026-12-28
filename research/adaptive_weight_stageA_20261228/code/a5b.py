"""A5, ADDED after A4 and A6 had been seen.
(iv) single-update gains followed to the END of the drive: their sum over all updates that Qhist (U5) weakened = first-order forecast of the change of the drive's squared heading error. Compared with the change that really happened when all of them were weakened together.
(vi) gyro bias: estimate of F and of Qhist against the bias seen by the reference (slope of integrated gyro minus reference yaw).
(vii) one-update gain of the multipliers that U5 chose, held-out and fitted on all drives."""
from oracle import *; import branch as br
@njit(parallel=True, cache=True)
def rest(U, X, KS, KR, ix, tick, pre, P, m, gk, R3, GA):
    n, S = m.shape; O = np.zeros((n, S)); G = len(gk)
    for a in prange(n):
        for q in range(S):
            if m[a, q] <= 1: continue
            xi = ix[a]; g = GA[a]; r = np.zeros(2)
            for j in range(2): s, C = pre[a, q].copy(), P[a, q].copy(); pol(s, C, X[xi, 1], KS[xi], m[a, q] if j else 1., 0); r[j] = cost(U, X, KS, KR, xi+1, tick[a], s, C, gk[g:], R3[g:], G-g)
            O[a, q] = r[0]-r[1]
    return O
if __name__ == '__main__':
    SH, M = (pickle.load(open(W/f'{q}.pkl', 'rb')) for q in ('shadow', 'm')); part = sys.argv[1]; rows = []; t0 = time.time()
    if part == 'sum':
        for n in ('c2t', 'Zigzag', 'c2orig', 'b_seam055', 'c2a', 'c2s', 'B', 'Loop'):
            sh = SH[n]; U, X, T, x0, ks, kr = drive(n); g = U[0, 0]+np.arange(1, int(np.floor(U[-1, 0]-U[0, 0]))+1); g = g[(g >= T[0, 0]) & (g <= T[-1, 0])]; gk = (np.searchsorted(U[:, 0], g, 'right')-1).astype(np.int64); R3 = np.stack([np.interp(g, T[:, 0], T[:, j]) for j in (1, 2, 3)], -1); f = value(sh, sched(sh, M['F'][n]))[0]
            for a in ('Qhist', 'U5'):
                O = rest(U, X, ks, kr, sh['ix'], sh['tick'], np.ascontiguousarray(sh['pre']), np.ascontiguousarray(sh['P']), M[a][n], gk, np.ascontiguousarray(R3), np.searchsorted(gk, sh['tick']).astype(np.int64)); v = value(sh, sched(sh, M[a][n]))[0]; fo = O.sum(0)/len(g); real = f**2-v**2; rows.append(dict(arm=a, drive=n, first_order_deg2=fo.mean(), real_deg2=real.mean(), corr_over_starts=np.corrcoef(fo, real)[0, 1], first_order_median=np.median(fo), real_median=np.median(real), half_of_abs_sum_from_share=(np.sort(np.abs(O.mean(1)))[::-1].cumsum() < .5*np.abs(O.mean(1)).sum()).mean()/max((np.abs(O.mean(1)) > 0).mean(), 1e-9)))
            print(n, round(time.time()-t0), 's', flush=True)
        d = pd.DataFrame(rows); d.to_csv(RES/'a5_first_order.csv', index=False, float_format='%.6g'); print(d.round(3).to_string())
    if part == 'bias':
        for n in DR:
            sh = SH[n]; U, X, T = sh['U'], sh['X'], sh['T']; q = run(n, sched(sh, sh['mQ']))[1][0]; dt = np.diff(U[:, 0]); y = np.r_[0, np.cumsum(.5*(U[1:, 2]+U[:-1, 2])*dt)]; e = y-np.interp(U[:, 0], T[:, 0], T[:, 3]); t = U[:, 0]-U[0, 0]; tot = np.polyfit(t, e, 1)[0]; b = np.zeros(len(t)); c = np.arange(0, t[-1], 10.); loc = [np.polyfit(t[k], e[k], 1)[0] for u in c for k in [np.abs(t-u) < 60]]; b = np.interp(t, c, loc); z = D*3600
            f = lambda h: (np.sqrt(((h[:, 3]-b[:, None])**2).mean(0)).mean()*D*60, (h[:, 3].mean()*D*60)); (ra, ma), (rb, mb) = f(sh['HI']), f(q); rows.append(dict(drive=n, minutes=t[-1]/60, ref_bias_deg_min=tot*D*60, ref_bias_local_sd=np.std(loc)*D*60, F_bias_mean=ma, Qhist_bias_mean=mb, F_rms_error=ra, Qhist_rms_error=rb))
        d = pd.DataFrame(rows); d.to_csv(RES/'a5_bias.csv', index=False, float_format='%.6g'); print(d.round(3).to_string())
    if part == 'one':
        BR = pickle.load(open(W/'branch.pkl', 'rb'))
        for n in DR:
            sh = SH[n]; A = [M[a][n] for a in ('U5', 'U5in', 'U5-RF', 'Qhist')]; (EH, EP, CH, PO, st), nn = br.go(sh, np.stack([np.ones_like(A[0])]+A, -1), 15)
            for H_ in (0, 5, 15):
                h, x = br.D_of(EH, EP, H_); k = nn >= H_
                for j, a in enumerate(('U5', 'U5in', 'U5-RF', 'Qhist')): w = A[j][k] > 1; rows.append(dict(arm=a, H=H_, drive=n, D_all_deg2=h[k][..., j+1].mean(), D_weakened_deg2=h[k][..., j+1][w].mean() if w.any() else 0., best_possible=np.maximum(h[k][..., j+1], 0).mean() if a == 'Qhist' else np.nan))
        d = pd.DataFrame(rows); d.to_csv(RES/'a6_one_update_gain.csv', index=False, float_format='%.6g'); d['route'] = d.drive.map(GRP); g = d.groupby(['arm', 'H', 'route'], sort=False).D_all_deg2.mean().unstack()[GROUPS]; g['groups>0'] = (g > 0).sum(1); print(g.round(5).to_string())
