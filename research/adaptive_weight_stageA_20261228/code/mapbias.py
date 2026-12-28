"""Repeated s error taken out of the measurement model. Rules: rules_map.py. usage: mapbias.py"""
from feat import *; import eng, pickle, pandas as pd, hashlib, time; from rules_map import *; from numba import njit, prange
RES = Path(__file__).resolve().parent.parent/'results'; GX = np.arange(-3.9, 3.0001, .05); GY = np.arange(-.9, .9001, .05); GP = np.deg2rad(np.arange(0, 360, 5.)); DP = GP[1]
@njit(parallel=True, cache=True)
def kmean(q, tr, e, hx, hp, axis):
    """kernel sums of one training drive at the queries q (x, y, psi). axis 1: heading folded at 180 deg, 2: heading ignored"""
    W = np.zeros(len(q)); M = np.zeros(len(q)); c = 9*hx*hx
    for i in prange(len(q)):
        w = v = 0.
        for j in range(len(tr)):
            r = (q[i, 0]-tr[j, 0])**2+(q[i, 1]-tr[j, 1])**2
            if r > c: continue
            a = 0.
            if axis != 2: a = abs((q[i, 2]-tr[j, 2]+np.pi) % (2*np.pi)-np.pi); a = min(a, np.pi-a) if axis == 1 else a
            if a > 3*hp: continue
            k = np.exp(-.5*(r/(hx*hx)+(a/hp)**2)); w += k; v += k*e[j]
        W[i] = w; M[i] = v/w if w > 1e-12 else 0.
    return W, M
def combine(q, names, D_, hx, hp, lams, axis=0):
    A = np.zeros(len(q)); B = np.zeros(len(q))
    for g in dict.fromkeys(map(GRP, names)):
        a, b, m = 0., 0., [n for n in names if GRP(n) == g]
        for n in m: W, M = kmean(q, D_[n][0], D_[n][1], hx, np.deg2rad(hp), axis); w = W/(W+3); a = a+w; b = b+w*M
        A += a/len(m); B += b/len(m)
    return [B/(A+l) for l in lams]
def pick(names, D_, axis=0):
    gs = list(dict.fromkeys(map(GRP, names))); best = None; tab = []
    for hx in HXY:
        for hp in (HPSI if axis != 2 else (360.,)):
            err = np.zeros(len(LAMB))
            for g in gs:
                te = [n for n in names if GRP(n) == g]; tr = [n for n in names if GRP(n) != g]
                for n in te: err += np.array([((D_[n][1]-b)**2).mean() for b in combine(D_[n][0], tr, D_, hx, hp, LAMB, axis)])/len(te)/len(gs)
            for l, v in zip(LAMB, err): tab.append((np.sqrt(v), hx, hp, l))
    return min(tab)
def build(names, D_, p, axis=0):
    _, hx, hp, l = p; q = np.stack(np.meshgrid(GX, GY, GP, indexing='ij'), -1).reshape(-1, 3); return np.ascontiguousarray(combine(q, names, D_, hx, hp, (l,), axis)[0].reshape(len(GX), len(GY), len(GP)))
@njit(cache=True)
def look(T, x, y, p):
    """value and derivatives of the trilinear map; 0 outside"""
    u, v, w = (x+3.9)/.05, (y+.9)/.05, (p % (2*np.pi))/DP; i, j = int(np.floor(u)), int(np.floor(v))
    if i < 0 or j < 0 or i >= T.shape[0]-1 or j >= T.shape[1]-1: return 0., 0., 0., 0.
    n = T.shape[2]; k = int(np.floor(w)); a, b, c = u-i, v-j, w-k; k = k % n; l = (k+1) % n; r = np.zeros(4)
    for di in range(2):
        for dj in range(2):
            for dk in range(2):
                t = T[i+di, j+dj, l if dk else k]; A, B, C = (a if di else 1-a), (b if dj else 1-b), (c if dk else 1-c); r[0] += A*B*C*t; r[1] += (1. if di else -1.)*B*C*t/.05; r[2] += A*(1. if dj else -1.)*C*t/.05; r[3] += A*B*(1. if dk else -1.)*t/DP
    return r[0], r[1], r[2], r[3]
lookv = lambda T, q: np.array([look(T, *a)[0] for a in q])
@njit(cache=True)
def polb(s, P, z, k, T, der):
    dx, dy = s[0]-AX, s[1]-AY; i, w = seg(np.hypot(dx, dy), VK); R = (VS[i]*(1-w)+VS[i+1]*w)*k; inr = dx > lo and dx < hi; i, w = seg(min(max(dx, lo), hi), KN); c = TB[0, i]*(1-w)+TB[0, i+1]*w; a = TB[1, i]*(1-w)+TB[1, i+1]*w; b = TB[2, i]*(1-w)+TB[2, i+1]*w
    C, S = np.cos(2*s[2]), np.sin(2*s[2]); m, mx, my, mp = look(T, dx, dy, s[2])
    if not der: mx = my = mp = 0.
    h = np.array([(SL[0, i]+SL[1, i]*C+SL[2, i]*S if inr else 0.)+mx, my, 2*(b*C-a*S)+mp, 0., 0.]); return upd(s, P, h, z-(c+a*C+b*S+m), R, 1., GATE, 0)
@njit(parallel=True, cache=True)
def fullb(U, X, KS, KR, x0, P0, T, der):
    n, N, S = len(U), len(X), len(x0); HI = np.empty((n, 3, S)); rej = np.zeros(S)
    for q in prange(S):
        s = np.zeros(5); s[:3] = x0[q]; P = P0.copy(); xi = 0; HI[0, :, q] = s[:3]
        for k in range(1, n):
            dt = U[k, 0]-U[k-1, 0]; prop(s, P, dt, U[k, 1], .5*(U[k, 2]+U[k-1, 2])*dt)
            while xi < N and X[xi, 0] <= U[k, 0]:
                if np.isfinite(X[xi, 2]): rng(s, P, X[xi, 2], KR[xi])
                if np.isfinite(X[xi, 1]): o = polb(s, P, X[xi, 1], KS[xi], T, der); rej[q] += not o[3]
                xi += 1
            HI[k, :, q] = s[:3]
    return HI, rej/max(np.isfinite(X[:, 1]).sum(), 1)
def runb(n, T, der=True, Xs=None):
    U, X, Tr, x0, ks, kr = drive(n); X = X if Xs is None else Xs; HI, rj = fullb(U, X, ks, kr, x0, P0, T, der); g = grid(U, Tr, HI); return g[0], g[1], rj.mean()
def station(q):
    xc = np.clip(q[:, 0], lo, hi); c, a, b = (np.interp(xc, KN, TB[j]) for j in range(3)); C, S = np.cos(2*q[:, 2]), np.sin(2*q[:, 2]); return c+a*C+b*S, 2*(b*C-a*S)
if __name__ == '__main__':
    t0 = time.time(); SH = pickle.load(open(W/'shadow.pkl', 'rb')); D_ = {n: (np.ascontiguousarray(np.stack([SH[n]['ref'][:, 0]-AX, SH[n]['ref'][:, 1]-AY, SH[n]['ref'][:, 2]], 1)), np.ascontiguousarray(SH[n]['e'])) for n in DR}; assert max(np.abs(SH[n]['X'][SH[n]['ix'], 1]-station(D_[n][0])[0]-D_[n][1]).max() for n in DR) < 1e-10
    Z0 = np.zeros((len(GX), len(GY), len(GP))); F_ = {n: runb(n, Z0) for n in DR}; print('zero map against F, max', max(np.abs(F_[n][0]-value(SH[n], sched(SH[n], np.ones(SH[n]['mQ'].shape)))[0]).max() for n in DR)); rows, br, par, TT = [], [], [], {}
    add = lambda arm, n, v: rows.append(dict(arm=arm, drive=n, head=np.median(v[0]), gain_deg=np.median(F_[n][0]-v[0]), harm_cm=np.median(v[1]-F_[n][1]), rejected=v[2]))
    for lab, ax in (('MAP', 0), ('MAP place only', 2), ('MAP axis', 1)):
        for g in GROUPS:
            tr = [n for n in DR if GRP(n) != g]; p = pick(tr, D_, ax); T = build(tr, D_, p, ax); par.append(dict(map=lab, left_out=g, inner_rmse=p[0], h_xy=p[1], h_psi=p[2], lam=p[3], sha256=hashlib.sha256(T.tobytes()).hexdigest()[:16]))
            for n in [q for q in DR if GRP(q) == g]: TT[lab, n] = T; add(lab, n, runb(n, T))
        print(lab, round(time.time()-t0), 's', flush=True)
    p = pick(DR, D_); TA = build(DR, D_, p); par.append(dict(map='own drive too', left_out='none', inner_rmse=p[0], h_xy=p[1], h_psi=p[2], lam=p[3])); g_ = np.random.default_rng(11); mv = [(int(g_.integers(16, len(GX)-16)), int(g_.integers(6, len(GP)-6))) for _ in range(MOVES)]
    for n in DR:
        sh, (q, e) = SH[n], D_[n]; T = TT['MAP', n]; add('F', n, F_[n]); add('MAP value only', n, runb(n, T, False)); add('MAP own drive too', n, runb(n, TA)); b = lookv(T, q); X = sh['X'].copy(); X[sh['ix'], 1] -= b; add('MAP true pose', n, runb(n, Z0, True, X))
        for a in ALPHA: X = sh['X'].copy(); X[sh['ix'], 1] -= a*e; add(f'REMOVE {a}', n, runb(n, Z0, True, X))
        for i, (a, c) in enumerate(mv): add(f'MAP moved {i}', n, runb(n, np.ascontiguousarray(np.roll(T, (a, c), (0, 2)))))
        H_ = station(q)[1]; V = np.interp(np.hypot(q[:, 0], q[:, 1]), VK, VS); wi = ((sh['t']-sh['t'][0])//WIN).astype(int); pull = lambda r: np.array([D*(H_*r/V)[wi == k].sum()/(H_*H_/V)[wi == k].sum() for k in range(wi.max()+1) if (wi == k).sum() >= 50]); S_ = lambda r: np.sqrt((r**2).mean())
        lag = lambda r, L: np.corrcoef(np.interp(sh['t']+L, sh['t'], r)[sh['t'] < sh['t'][-1]-L], r[sh['t'] < sh['t'][-1]-L])[0, 1]
        for lab, r in (('before', e), ('MAP', e-b), ('MAP own drive too', e-lookv(TA, q))): x = pull(r); dg = np.abs((np.rad2deg(q[:, 2])) % 90-45) < 22.5; br.append(dict(residual=lab, drive=n, rmse=S_(r), rmse_diagonal=S_(r[dg]), rmse_other=S_(r[~dg]), bias=r.mean(), pull_deg=S_(x), pull_mean=x.mean(), corr_3s=lag(r, 3), corr_15s=lag(r, 15), covered=(b != 0).mean(), map_rms=S_(b)))
        print(n, round(time.time()-t0), 's', flush=True)
    d = pd.DataFrame(rows); d.to_csv(RES/'map_drive.csv', index=False, float_format='%.6g'); pd.DataFrame(par).to_csv(RES/'map_parameters.csv', index=False, float_format='%.6g'); q = pd.DataFrame(br); q.to_csv(RES/'map_residual.csv', index=False, float_format='%.6g'); print(pd.DataFrame(par).to_string()); d['route'] = d.drive.map(GRP); u = d.groupby(['arm', 'route'], sort=False)[['gain_deg', 'harm_cm', 'head']].mean(); t = u.gain_deg.unstack()[GROUPS]; h = u.harm_cm.unstack()[GROUPS]; t['mean'], t['median'], t['better'], t['harm_med'], t['head'] = t.mean(1), t[GROUPS].median(1), (t[GROUPS] > 0).sum(1), h.median(1), u['head'].unstack()[GROUPS].mean(1); t['passes'] = (t['median'] >= CRIT['gain_median_deg']) & (t.better >= CRIT['groups_better']) & (t.harm_med <= CRIT['harm_median_cm']); t.to_csv(RES/'MAP_VERDICT.csv', float_format='%.4g'); m = t.index.str.startswith('MAP moved'); print(t[~m].round(3).to_string()); print('moved maps: group mean', np.sort(t[m]['mean'].to_numpy()).round(2), 'median', np.sort(t[m]['median'].to_numpy()).round(2)); q['route'] = q.drive.map(GRP); print(q.groupby(['residual', 'route'], sort=False).mean(numeric_only=True).round(3).to_string()); print(q.groupby(['residual', 'route'], sort=False).mean(numeric_only=True).groupby('residual', sort=False).mean().round(3).to_string())
