"""레인 S: 다중 앵커 합성 관측, 필터(H1 H2 H3 R2 R3 R4), 위치해(T3 T4), 채점. 세부는 ../PRERUN_CHOICES_KO.md. ekf.py, gen.py, common.py 는 고치지 않는다."""
import sys, functools
from pathlib import Path
V = Path(__file__).resolve().parents[3]; sys.path[:0] = [str(V/'stage4/explore/scripts')]
import explore as X; from explore import gen, C, W
from gen import *
S5 = V/'stage5/est'; SITES = pd.read_csv(V/'stage5/rt/placement_log.csv').set_index('anchor_id')[['x_m', 'y_m']].astype(float); AN = list(SITES.index); OFF = SITES.values-SITES.loc['C0'].values
METH = dict(H1=(1, 0, 0), H2=(1, 1, 0), H3=(1, 1, 22.5), R2=(2, 0, 0), R3=(3, 0, 0), R4=(4, 0, 0), T3=(3, 0, 0), T4=(4, 0, 0)); PL = [.2, .3, .5]; HL = [3, 5, 10]; RUN = dict(Loop='Loop', B='B', Zigzag='C2'); DWELL = 12
model = M4; vt = ekf.vt; RSS = np.array(COV['V_s']); RRR = COV['kappa_r']*np.array(COV['V_r_m2']); _slots, _power = gen.slots, gen.power

def shift(route, a):
    """앵커 a 기준의 슬롯 표."""
    q = _slots(route).copy(); q['rho'] = np.hypot(q.x-ekf.AXd-OFF[a, 0], q.y-ekf.AYd-OFF[a, 1]); q['L'] = np.hypot(q.rho, HZ); q['z'] = np.digitize(q.rho, EDGE[1:3]); return q
@functools.lru_cache(None)
def cpower(route, a, g):
    f = np.load(S5/f'cache/pw_{AN[a]}.npz'); k = np.flatnonzero(f['run'] == RUN[route]); t = f['t'][k]; q = _slots(route); j = np.abs(t[None]-q.t.values[:, None]).argmin(1); n = list(f['tags']).index(g); gap = np.abs(t[j]-q.t.values); assert np.percentile(gap, 90) < 1e-3 and gap.max() < 2
    k = k[j]; return db(f['LPm'][k, n]), db(f['LPp'][k, n]), f['tap'][k, n] == 0, gap > 1e-3, np.where(f['los'][k], 0, f['excess'][k])      # 실측 A = LP-45
@functools.lru_cache(400)
def observe(route, st, a, g):
    """(s, 거리). 앵커마다 난수가 독립이고 C0 는 레인 E 와 같은 난수다."""
    p = cpower(route, a, g); q = shift(route, a); gen.slots, gen.power = (lambda *_: q), (lambda *_: p[:4])
    try: o = gen.generate(route, g, st+1000*a, W['coef'][route], dict(sens=0., cap='train'))
    finally: gen.slots, gen.power = _slots, _power
    return o.s.values, o.range_m.values+p[4]

def obs(route, st, pl, g):
    q = _slots(route); o = [observe(route, st, a, g) for a in pl]; return q.t.values, q.txn.values, np.stack([v[0] for v in o], 1), np.stack([v[1] for v in o], 1)

def ekf_multi(route, data, pl, k=1, pol=None, both=True, seeds=ekf.SEEDS, oracle=False):
    """원본 run_ekf5f 와 같은 전파·갱신. 앵커 a 의 관측은 좌표를 옮겨 원본 식에 넣는다. pol: 편파 모델 또는 None. both: 조건 (ii), 거리 k 개를 매 거리 슬롯에."""
    tt, txn, SP, RG = data; z = inputs(route); t0, t1 = z['win']; U = z['U']; U = U[(U[:, 0] >= t0) & (U[:, 0] <= t1)]; w = (tt >= t0) & (tt <= t1); tt, txn, SP, RG = tt[w], txn[w], SP[w], RG[w]; RG = np.where((RG > .5) & (RG < 15), RG, np.nan)
    N = len(pl); D = OFF[list(pl)]; S = len(seeds); I = np.arange(S); NS = 5+N; B = np.r_[4, np.arange(6, 5+N)].astype(int); NS = max(NS, 6); rng = [np.random.default_rng(s) for s in seeds]; tr = lambda t: truth(route, t); a = U[0, 0]; x0, y0, p0 = tr(a)
    St = np.zeros((S, NS)); St[:, 0] = x0+np.array([g.normal(0, .1) for g in rng]); St[:, 1] = y0+np.array([g.normal(0, .1) for g in rng]); St[:, 2] = p0+np.deg2rad(0.)*np.where(I % 2 == 0, 1, -1)+np.array([g.normal(0, np.deg2rad(3)) for g in rng])
    P = np.zeros((S, NS, NS)); P[:, 0, 0] = P[:, 1, 1] = .01; P[:, 2, 2] = np.deg2rad(3.)**2; P[:, 3, 3] = np.deg2rad(.03)**2; P[:, B, B] = .1**2; ARW = np.deg2rad(.08); bgrw = np.deg2rad(.0003)**2; rbrw = .01**2/100; EYE = np.tile(np.eye(NS), (S, 1, 1)); WT = np.array([1/.09, 1/.09, 1/np.deg2rad(5)**2])
    def meas_(St, a, q):
        d = D[a]; x, y = St[:, 0]-d[:, 0], St[:, 1]-d[:, 1]; Hr = np.zeros((S, NS))
        if q == 'r': hv, Hr[:, 0], Hr[:, 1] = model.hr(x, y); hv = hv+St[I, B[a]]; Hr[I, B[a]] = 1.; return hv, Hr, 1.0*vt(x, y, RRR)
        hv, Hr[:, 0], Hr[:, 1], Hr[:, 2] = pol(x, y, St[:, 2]); return hv, Hr, COV['kappa_s']*vt(x, y, RSS)
    def upd(St, P, a, q, zz):
        ok = np.isfinite(zz)
        if not ok.any(): return St, P
        hv, Hr, Rv = meas_(St, a, q); nu = np.where(ok, zz, 0)-hv; PH = np.einsum('sij,sj->si', P, Hr); Sn = np.einsum('si,si->s', Hr, PH)+Rv; ok = ok & (nu**2/Sn <= ekf.GATE); K = PH/Sn[:, None]; K[~ok] = 0; IKH = EYE-np.einsum('si,sj->sij', K, Hr)
        return St+K*nu[:, None], IKH@P@IKH.transpose(0, 2, 1)+np.einsum('si,sj->sij', K, K)*Rv[:, None, None]
    def gain(P, m):
        g = 0
        for _, Hr, Rv in m: PH = np.einsum('sij,sj->si', P, Hr); Sn = np.einsum('si,si->s', Hr, PH)+Rv; g = g+(PH[:, :3]**2@WT)/Sn; P = P-np.einsum('si,sj->sij', PH, PH)/Sn[:, None, None]
        return g, P
    qs_ = ['r']+(['s'] if pol else [])
    def select():
        M = [[meas_(St, np.full(S, j), q) for q in qs_] for j in range(N)]; p = (1+num)/(1+den); Pq = P; pick = np.zeros((S, k), int); free = np.ones((S, N), bool)
        for c in range(k):
            G_ = [gain(Pq, m) for m in M]; v = np.where(free, np.stack([g for g, _ in G_], 1)*p, -1); b = v.argmax(1); pick[:, c] = b; free[I, b] = False; Pq = np.stack([q for _, q in G_])[b, I]
        return pick
    def err(St, i): e = np.rad2deg(ekf.wrap(St[:, 2]-tp[i])); return ((St[:, 0]-tx[i])**2+(St[:, 1]-ty[i])**2)/.09+(e/5)**2
    def link(St, P, i, a):
        St, P = upd(St, P, a, 'r', RG[i, a]); return upd(St, P, a, 's', SP[i, a]) if pol else (St, P)
    act = np.tile(np.arange(k), (S, 1)); num = np.zeros((S, N)); den = np.zeros((S, N)); last = tt[0]; tx, ty, tp = tr(tt); ut, ud, uw = U.T; out = np.zeros((len(tt), S, 3)); var = np.zeros((len(tt), S)); sw = 0; xi = 0
    for n in range(1, len(U)):
        dt = ut[n]-ut[n-1]; ds = ud[n]; dpm = .5*(uw[n]+uw[n-1])*dt; dpe = dpm-St[:, 3]*dt; pm = St[:, 2]+dpe/2; c, s = np.cos(pm), np.sin(pm); St = St.copy(); St[:, 0] += ds*c; St[:, 1] += ds*s; St[:, 2] = St[:, 2]+dpe
        F = EYE.copy(); F[:, 0, 2] = -ds*s; F[:, 1, 2] = ds*c; F[:, 2, 3] = -dt; Q = np.zeros((S, NS, NS)); q = (.01*ds)**2+1e-8; Q[:, 0, 0] = q*c*c+1e-8; Q[:, 1, 1] = q*s*s+1e-8; Q[:, 0, 1] = Q[:, 1, 0] = q*c*s; Q[:, 2, 2] = ARW**2*dt+(.01*dpm)**2; Q[:, 3, 3] = bgrw*dt; Q[:, B, B] = rbrw*dt
        P = F@P@F.transpose(0, 2, 1)+Q
        while xi < len(tt) and tt[xi] <= ut[n]:
            i = xi; xi += 1; even = txn[i] % 2 == 0
            if oracle:
                free = np.ones((S, N), bool)
                for _ in range(k):
                    T_ = [link(St, P, i, np.full(S, j)) for j in range(N)]; b = np.where(free, np.stack([err(u, i) for u, _ in T_], 1), np.inf).argmin(1); free[I, b] = False; St, P = np.stack([u for u, _ in T_])[b, I], np.stack([v for _, v in T_])[b, I]
            else:
                if N > k and i % DWELL == 0: new = select(); sw += (np.sort(new, 1) != np.sort(act, 1)).any(1).sum() if i else 0; act = new
                L = [act[:, j] for j in range(k)] if both else [act[:, (txn[i]//2) % k]]
                for a in L: St, P = link(St, P, i, a)
                if N > k and (even or pol):
                    f = np.exp(-(tt[i]-last)/30); num *= f; den *= f; last = tt[i]
                    for a in L: num[I, a] += np.isfinite((RG if even else SP)[i, a]); den[I, a] += 1
            out[i] = St[:, :3]; var[i] = P[:, 2, 2]
    assert xi >= len(tt)-3, (xi, len(tt)); return dict(t=tt[:xi], S=out[:xi], ok=np.isfinite(out[:xi]).all(2), var=var[:xi], switches=sw/S)

def tri(route, data, pl, k, both, seeds=ekf.SEEDS):
    """같은 시각 거리 k 개의 2차원 가중 최소제곱. 헤딩 없음."""
    tt, txn, _, RG = data; w = inputs(route)['win']; j = (tt >= w[0]) & (tt <= w[1]) & (txn % 2 == 0); m = txn[j]//2; tt, RG = tt[j], np.where((RG[j] > .5) & (RG[j] < 15), RG[j], np.nan); e = np.ones(len(tt), bool) if both else (m-m[0]) % k == 0; tt, RG = tt[e], RG[e]; slot = (np.arange(len(tt))*(2 if both else 2*k))//DWELL
    N = len(pl); D = OFF[list(pl)]; S = len(seeds); I = np.arange(S); rng = [np.random.default_rng(s) for s in seeds]; x0, y0, _ = truth(route, w[0]); X_ = np.stack([x0+np.array([g.normal(0, .1) for g in rng]), y0+np.array([g.normal(0, .1) for g in rng])], 1); act = np.tile(np.arange(k), (S, 1)); num = np.zeros((S, N)); den = np.zeros((S, N)); last = tt[0]; out = np.full((len(tt), S, 2), np.nan); sub = np.array(list(__import__('itertools').combinations(range(N), k)))
    def jac(X_, a): x, y = X_[:, 0]-D[a, 0], X_[:, 1]-D[a, 1]; h, hx, hy = model.hr(x, y); return h, hx, hy, 1/vt(x, y, RRR)
    def normal(X_, A_):
        M = np.zeros((S, 2, 2)); L = [jac(X_, A_[:, c]) for c in range(k)]
        for _, u, v, q in L: M[:, 0, 0] += q*u*u; M[:, 0, 1] += q*u*v; M[:, 1, 1] += q*v*v
        M[:, 1, 0] = M[:, 0, 1]; M[:, [0, 1], [0, 1]] += (1e-6*(M[:, 0, 0]+M[:, 1, 1])+1e-12)[:, None]; return M, L
    for i in range(len(tt)):
        if N > k and (i == 0 or slot[i] != slot[i-1]):
            p = (1+num)/(1+den); v = np.stack([p[:, c].prod(1)/np.trace(np.linalg.inv(normal(X_, np.tile(c, (S, 1)))[0]), axis1=1, axis2=2) for c in sub], 1); act = sub[v.argmax(1)]
        zz = np.stack([RG[i, act[:, c]] for c in range(k)], 1); ok = np.isfinite(zz).all(1); Y = X_.copy()
        for _ in range(20):
            M, L = normal(Y, act); g = np.zeros((S, 2))
            for c, (h, u, v, q) in enumerate(L): r = np.where(ok, zz[:, c]-h, 0); g[:, 0] += q*u*r; g[:, 1] += q*v*r
            d = np.linalg.solve(M, g[..., None])[..., 0]; n = np.linalg.norm(d, axis=1); Y = Y+d*np.minimum(1, 1/np.maximum(n, 1e-12))[:, None]
        ok &= np.isfinite(Y).all(1) & (np.min([np.hypot(Y[:, 0]-ekf.AXd-q[0], Y[:, 1]-ekf.AYd-q[1]) for q in D], 0) < 20); X_ = np.where(ok[:, None], Y, X_); out[i][ok] = Y[ok]; f = np.exp(-(tt[i]-last)/30); num *= f; den *= f; last = tt[i]
        for c in range(k): num[I, act[:, c]] += np.isfinite(zz[:, c]); den[I, act[:, c]] += 1
    return dict(t=tt, S=out, ok=np.isfinite(out).all(2), switches=np.nan)

@functools.lru_cache(None)
def grid(route): w = inputs(route)['win']; T = np.arange(w[0], w[1]+1e-9, 1.); x, y, h = truth(route, T); q = np.round(np.rad2deg(h)/90).astype(int) % 4; return T, x, y, h, np.floor(x+2.0476936631970295).astype(int), np.floor(y+.00571432716697462).astype(int), q
def score(route, o, seeds, detail=False):
    """seed 별 표. 격자 1 s, 가장 최근 출력. detail 이면 격자별 (위치 오차, 헤딩 오차, 출력 나이)도."""
    T, x, y, h, *_ = grid(route); t, ok, S = o['t'], o['ok'], o['S']; head = S.shape[2] == 3; ns = ok.shape[1]; I = np.arange(ns); li = np.maximum.accumulate(np.where(ok, np.arange(len(t))[:, None], -1), 0); i = np.searchsorted(t, T, 'right')-1; j = np.where(i[:, None] >= 0, li[np.maximum(i, 0)], -1); none = j < 0; j = np.maximum(j, 0)
    Y = S[j, I]; dp = np.where(none, np.inf, np.hypot(Y[..., 0]-x[:, None], Y[..., 1]-y[:, None])); dh = np.where(none, np.inf, np.abs(wrapd(np.rad2deg(Y[..., 2]-h[:, None])))) if head else np.zeros_like(dp); age = np.where(none, np.inf, T[:, None]-t[j]); old = age > 1
    D = dict(fseed=seeds, n_grid=len(T), fail_age=old.mean(0), fail_pos=(dp > .3).mean(0), fail_head=(dh > 5).mean(0) if head else np.nan)
    for p in PL:
        for q in HL:
            b = old | (dp > p) | (dh > q); run_ = best = np.zeros(ns); D[f'f_{p}_{q}'] = b.mean(0)
            for v in b: run_ = (run_+1)*v; best = np.maximum(best, run_)
            D[f'o_{p}_{q}'] = best
    tx, ty, th = truth(route, t); e = np.where(ok, np.hypot(S[..., 0]-tx[:, None], S[..., 1]-ty[:, None]), np.nan); D['p95'] = np.nanpercentile(e, 95, axis=0) if ok.any(0).all() else np.nan; D['L'] = np.sqrt(np.nanmean(wrapd(np.rad2deg(S[..., 2]-th[:, None]))**2, 0)) if head else np.nan; D['no_out'] = 1-ok.mean(0); D['switches'] = o['switches']
    return (pd.DataFrame(D), dp, dh, age) if detail else pd.DataFrame(D)

def solve(route, st, meth, cond, pl, seeds, oracle=False):
    k, p, g = METH[meth]; d = obs(route, st, pl, g); return tri(route, d, pl, k, cond == 'ii', seeds) if meth[0] == 'T' else ekf_multi(route, d, pl, k, W['mb'].model(g) if p else None, cond == 'ii' or k == 1, seeds, oracle)
