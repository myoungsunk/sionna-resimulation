"""A5: why the whole-drive order turns over. Parts (i)-(iii) as in rules.py. Parts (iv), (v) were ADDED after A4 and A6 had been seen and are marked so.
usage: a5.py hybrid | drive"""
from branch import *
HOR_ = (1, 5, 15, 30, 60); NAMES = ('full', 'psi', 'bg', 'x,y,br', 'P')
@njit(parallel=True, cache=True)
def hyb(U, X, KS, KR, ix, tick, pre, P, m, GK, R3, H_, sel):
    """sum over 1..H of D (deg^2) for the five starts, and the channels of the heading difference (full - F) at each mark"""
    n, S = m.shape; O = np.full((n, S, 5, H_), np.nan); C = np.full((n, S, H_, 3), np.nan); dst = np.zeros((n, S, 5))
    for a in prange(n):
        for q in range(S):
            if not sel[a, q]: continue
            xi = ix[a]; s0, P_0 = pre[a, q].copy(), P[a, q].copy(); s1, P_1 = s0.copy(), P_0.copy(); pol(s0, P_0, X[xi, 1], KS[xi], 1., 0); pol(s1, P_1, X[xi, 1], KS[xi], m[a, q], 0); dst[a, q] = s1-s0; b, e2, c0, po = np.full(H_, np.nan), np.full(H_, np.nan), np.full((H_, 3), np.nan), np.full((H_, 3), np.nan); nn = GK[a, H_]; roll(U, X, KS, KR, xi+1, tick[a], s0.copy(), P_0.copy(), 0, GK[a], R3[a], nn, b, e2, c0, po)
            for j in range(5):
                s, Q = s0.copy(), P_0.copy()
                if j == 0: s, Q = s1.copy(), P_1.copy()
                if j == 1: s[2] = s1[2]
                if j == 2: s[3] = s1[3]
                if j == 3: s[0], s[1], s[4] = s1[0], s1[1], s1[4]
                if j == 4: Q = P_1.copy()
                h, c1 = np.full(H_, np.nan), np.full((H_, 3), np.nan); roll(U, X, KS, KR, xi+1, tick[a], s, Q, 0, GK[a], R3[a], nn, h, e2, c1, po); O[a, q, j] = b-h
                if j == 0: C[a, q] = (c1-c0)*D
    return O, C, dst
def shift(m, k): return np.roll(m, k, axis=0)
if __name__ == '__main__':
    SH = pickle.load(open(W/'shadow.pkl', 'rb')); part = sys.argv[1]; t0 = time.time(); rows = []
    if part == 'hybrid':
        ch = []
        for n in DR:
            sh = SH[n]; U, X, T, x0, ks, kr = drive(n); k, R3, nn = marks(U, T, sh['t'], 60); GK = np.concatenate([k, nn[:, None]], 1).astype(np.int64); sel = sh['mQ'] > 1; O, C, dst = hyb(U, X, ks, kr, sh['ix'], sh['tick'], np.ascontiguousarray(sh['pre']), np.ascontiguousarray(sh['P']), sh['mQ'], GK, np.ascontiguousarray(R3), 60, sel); full = sel & (nn >= 60)[:, None]; e0 = np.sign(sh['eps'])
            for H_ in HOR_:
                v = O[full][:, :, :H_].mean(-1).mean(0); rows.append(dict(drive=n, H=H_, N=int(full.sum()), **dict(zip(NAMES, v)), sum4=v[1:].sum()))
                c = np.abs(C[full][:, H_-1]).mean(0); ch.append(dict(drive=n, H=H_, start_dpsi=np.abs(dst[full][:, 2]).mean()*D, start_dbg_deg_per_min=np.abs(dst[full][:, 3]).mean()*D*60, via_bias=c[0], via_range=c[1], via_s=c[2]))
            print(n, round(time.time()-t0), 's', flush=True)
        for nm, r in (('a5_hybrid', rows), ('a5_channels', ch)): d = pd.DataFrame(r); d.to_csv(RES/f'{nm}.csv', index=False, float_format='%.6g'); d['route'] = d.drive.map(GRP); print(d.groupby(['H', 'route'], sort=False).mean(numeric_only=True).round(4).to_string())
    else:
        MODE = {0: 'Qhist as run', 1: 'state gain only', 2: 'P only', 3: 'psi row only', 4: 'bg row only', 5: 'x,y,br rows only'}; m = pickle.load(open(W/'m.pkl', 'rb'))
        for n in DR:
            f = value(SH[n], sched(SH[n], m['F'][n]))
            for k, lab in MODE.items(): v = value(SH[n], sched(SH[n], SH[n]['mQ']), k); rows.append(dict(drive=n, arm=lab, gain_deg=np.median(f[0]-v[0]), harm_cm=np.median(v[1]-f[1])))
        d = pd.DataFrame(rows); d.to_csv(RES/'a5_partial_drive.csv', index=False, float_format='%.6g'); d['route'] = d.drive.map(GRP); print(d.groupby(['arm', 'route'], sort=False).gain_deg.mean().unstack()[GROUPS].round(3).to_string())
        # (v) ADDED: the same multipliers moved along the drive (circular shift, >= 30 s): how large is the whole-drive gain of a schedule that has nothing to do with the place?
        rows = []
        for a in ('Qhist', 'U5'):
            for n in DR:
                f = value(SH[n], sched(SH[n], m['F'][n])); L = len(m[a][n]); g = np.random.default_rng(7); v0 = value(SH[n], sched(SH[n], m[a][n])); rows.append(dict(arm=a, drive=n, shift=0, gain_deg=np.median(f[0]-v0[0])))
                for k in g.integers(100, L-100, 60): v = value(SH[n], sched(SH[n], shift(m[a][n], int(k)))); rows.append(dict(arm=a, drive=n, shift=int(k), gain_deg=np.median(f[0]-v[0])))
        d = pd.DataFrame(rows); d.to_csv(RES/'a5_shift.csv', index=False, float_format='%.6g')
        for a, q in d.groupby('arm', sort=False):
            for n in DR: x = q[q.drive == n]; r = x[x['shift'] == 0].gain_deg.iloc[0]; s = x[x['shift'] > 0].gain_deg; print(a, n.ljust(10), 'gain %.3f' % r, '| shifted: mean %.3f sd %.3f' % (s.mean(), s.std()), 'range %.2f..%.2f' % (s.min(), s.max()), '| share of shifts below the real one %.2f' % (s < r).mean())
