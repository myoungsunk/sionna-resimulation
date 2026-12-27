"""Stage 5 재실행: 앵커마다 그 앵커의 포트 편향(합성 관측이 뽑은 값)과 잔차를 넣은 합성 sweep 으로 보정한 편파 모델을 H2, H3 에 쓴다. H1, R, T 는 편파를 쓰지 않아 이전 값을 그대로 쓴다.
모델: 앵커별 직접파(Mb) + 22개 지점 보정 표. 합성 관측·배치·seed·앵커 선택·채점은 stage5/est/scripts/est.py, run.py 그대로. 필터는 est.ekf_multi 의 k=1(H 계열) 을 numba 로 옮긴 것.
사용: stage5.py check | sweep 변형 | final 변형   (변형: old, C6, refit, kfull)"""
import sys, os; from pathlib import Path; sys.path[:0] = [str(Path(os.environ.get('PALO_V', '/home/user/pv/research/palo_validation_20261222'))/p) for p in ('stage4/explore/scripts', 'stage5/est/scripts')]
from stage4 import *; import est as E5, itertools, functools
from est import OFF, AN, METH, DWELL, score, S5
from kern import _obs, _ip, _up
from scipy.spatial import cKDTree
db = gen.db
SUB = [c for n in range(1, 5) for c in itertools.combinations(range(8), n)]; nm = lambda c: '+'.join(AN[a] for a in c)

@njit(cache=True)
def _upn(St, P, Hr, nu, R, gate):
    n = len(St); PH = P@Hr; S = R+Hr@PH
    if not (nu*nu/S <= gate): return
    K = PH/S; A = np.eye(n)-np.outer(K, Hr); St += K*nu; P[:, :] = A@P@A.T+np.outer(K, K)*R
@njit(cache=True)
def _hr(St, off, a, PR, GRID, VR):
    AX, AY, H, b0, b1 = PR; dx = St[0]-off[a, 0]-AX; dy = St[1]-off[a, 1]-AY; r2 = dx*dx+dy*dy; L2 = r2+H*H; L = np.sqrt(L2); J = 1/L+2*b1*H*H/(L2*L2); Hr = np.zeros(len(St)); Hr[0] = dx*J; Hr[1] = dy*J; Hr[4+a] = 1.; return L+b0+b1*r2/L2+St[4+a], Hr, _ip(np.sqrt(r2), GRID, VR), np.sqrt(r2)
@njit(cache=True)
def _multi(ut, ud, uw, st0, tt, even, RG, SP, off, T, DC, RS, pol, oracle, txyz, GRID, VR, Ep, Em, D, G, w, PR, gate, DW):
    S = len(st0); N = len(off); ns = 4+N; M = len(tt); out = np.zeros((M, S, 3)); var = np.zeros((M, S)); sw = np.zeros(S); V_ = np.empty((20, len(w))); ARW = np.deg2rad(.08); BG = np.deg2rad(.0003)**2; RB = .01**2/100; WT = np.array([1/.09, 1/.09, 1/np.deg2rad(5)**2]); done = 0
    def pm_(St, a):
        h, hx, hy, hp = _obs(St[0]-off[a, 0], St[1]-off[a, 1], St[2], T[a], DC[a], Ep, Em, D, G, w, PR, True, V_); Hr = np.zeros(ns); Hr[0] = hx; Hr[1] = hy; Hr[2] = hp; return h, Hr, _ip(np.hypot(St[0]-off[a, 0]-PR[0], St[1]-off[a, 1]-PR[1]), GRID, RS[a])
    def link(St, P, i, a):
        if np.isfinite(RG[i, a]): h, Hr, R, _ = _hr(St, off, a, PR, GRID, VR); _upn(St, P, Hr, RG[i, a]-h, R, gate)
        if pol and np.isfinite(SP[i, a]): h, Hr, R = pm_(St, a); _upn(St, P, Hr, SP[i, a]-h, R, gate)
    for q in range(S):
        St = np.zeros(ns); St[:3] = st0[q]; P = np.zeros((ns, ns)); P[0, 0] = P[1, 1] = .01; P[2, 2] = np.deg2rad(3.)**2; P[3, 3] = np.deg2rad(.03)**2
        for j in range(4, ns): P[j, j] = .1**2
        act = 0; num = np.zeros(N); den = np.zeros(N); last = tt[0]; xi = 0
        for n in range(1, len(ut)):
            dt = ut[n]-ut[n-1]; ds = ud[n]; dpm = .5*(uw[n]+uw[n-1])*dt; dpe = dpm-St[3]*dt; pm = St[2]+dpe/2; c = np.cos(pm); s = np.sin(pm); St[0] += ds*c; St[1] += ds*s; St[2] += dpe
            F = np.eye(ns); F[0, 2] = -ds*s; F[1, 2] = ds*c; F[2, 3] = -dt; qs = (.01*ds)**2+1e-8; P = F@P@F.T; P[0, 0] += qs*c*c+1e-8; P[1, 1] += qs*s*s+1e-8; P[0, 1] += qs*c*s; P[1, 0] += qs*c*s; P[2, 2] += ARW**2*dt+(.01*dpm)**2; P[3, 3] += BG*dt
            for j in range(4, ns): P[j, j] += RB*dt
            while xi < M and tt[xi] <= ut[n]:
                i = xi; xi += 1
                if oracle:
                    best = np.inf; bS = St; bP = P
                    for a in range(N):
                        u = St.copy(); v = P.copy(); link(u, v, i, a); e = np.rad2deg((u[2]-txyz[2, i]+np.pi) % (2*np.pi)-np.pi); er = ((u[0]-txyz[0, i])**2+(u[1]-txyz[1, i])**2)/.09+(e/5)**2
                        if er < best: best = er; bS = u; bP = v
                    St = bS; P = bP
                else:
                    if N > 1 and i % DW == 0:
                        best = -np.inf; b = 0
                        for a in range(N):
                            h, Hr, R, _ = _hr(St, off, a, PR, GRID, VR); PH = P@Hr; Sn = Hr@PH+R; g = np.sum(PH[:3]**2*WT)/Sn
                            if pol: Pq = P-np.outer(PH, PH)/Sn; h, Hr, R = pm_(St, a); PH = Pq@Hr; Sn = Hr@PH+R; g += np.sum(PH[:3]**2*WT)/Sn
                            g *= (1+num[a])/(1+den[a])
                            if g > best: best = g; b = a
                        sw[q] += (b != act) and i > 0; act = b
                    link(St, P, i, act)
                    if N > 1 and (even[i] or pol):
                        f = np.exp(-(tt[i]-last)/30); num *= f; den *= f; last = tt[i]; num[act] += np.isfinite(RG[i, act] if even[i] else SP[i, act]); den[act] += 1
                out[i, q] = St[:3]; var[i, q] = P[2, 2]
        done = xi
    return out[:done], var[:done], sw

P5 = pd.read_csv(S5.parent/'rt/ALL_POSES.csv'); _px, _py, _pw = P5.x_map_m.values-2.0476936631970295, P5.y_map_m.values-.00571432716697462, np.deg2rad(P5.yaw_deg.values)
DM = lambda t: np.c_[np.ones(len(t)), np.cos(2*t), np.sin(2*t)]
@functools.lru_cache(None)
def rt_sweep(a):
    """앵커 a 의 sweep 자세 895개에서 RT 첫 경로 (A dB, B dB), 0도 태그. 앵커별 sweep 의 RT 는 없다. 주행 자세 8,831곳 x 태그 2각의 RT 에서 직접파와의 차를 지점 둘레(x sd 0.08, y sd 0.1 m)의 조화식으로 맞추고, 남은 차는 가장 가까운 주행 자세의 값을 더한다."""
    f = np.load(S5/f'cache/pw_{AN[a]}.npz'); A_, B_ = db(f['LPm']), db(f['LPp']); s = ratio(A_, B_); tot = 10*np.log10(f['LPm']+f['LPp']); e = np.concatenate([s[:, k]-SM(None, [(1, g, 0)]).h(_px, _py, _pw, OFF[a]) for k, g in ((0, 0), (1, 22.5))]); x, y, t = np.r_[_px, _px], np.r_[_py, _py], np.r_[_pw, _pw+np.deg2rad(22.5)]; ok = np.isfinite(e); x, y, t, e, tt = x[ok], y[ok], t[ok], e[ok], np.r_[tot[:, 0], tot[:, 1]][ok]
    def corr(X0, Y0, th):
        w = np.exp(-.5*(((x-X0)/.08)**2+((y-Y0)/.1)**2)); k = w > 1e-3
        if k.sum() < 5: return np.zeros(len(th))
        A = DM(t[k])*np.sqrt(w[k])[:, None]; return DM(th)@np.linalg.solve(A.T@A+.5*np.eye(3), A.T@(e[k]*np.sqrt(w[k])))
    h = np.zeros(NP)
    for i in IDX: h[i] = corr(PX[i].mean(), PY[i].mean(), PSI[i])
    F = lambda X_, Y_, T_: np.c_[X_, Y_, .3*np.cos(T_), .3*np.sin(T_)]; j = cKDTree(F(x, y, t)).query(F(PX, PY, PSI))[1]; g = np.array([e[q]-corr(x[q], y[q], t[q:q+1])[0] for q in j]); d, i4 = cKDTree(np.c_[x, y]).query(np.c_[PX, PY], k=8); T = tt[i4].mean(1); sm = np.clip(mb_sweep(0, tuple(OFF[a]))+h+g, -1+1e-4, 1-1e-4); return T+10*np.log10((1+sm)/2), T+10*np.log10((1-sm)/2), h, g
kfull = lambda c: 1+2*c["w"]/(np.exp(1/c["tau"])-1)      # (사후) 생성기 잔차의 시간 상관 전체를 쓴 팽창. 정책 검증 재실행의 posthoc_kappa.py 와 같은 식
@functools.lru_cache(600)
def anchor_model(r, st, a, var):
    """(표 이동본, 직접파 성분 없음, R_ss 3칸)."""
    if var == 'old': return ZERO, KS0*VS0
    c = W['coef'][r]; A_, B_, *_ = rt_sweep(a); rho = np.hypot(PX-ekf.AXd-OFF[a, 0], PY-ekf.AYd-OFF[a, 1]); z = np.digitize(rho, gen.EDGE[1:3]); sp, sk = sweep_gen(c, st+1000*a, biasdraw(len(slots(r)), c, st+1000*a, r), A_, B_, z); M_, pred = fit(sp, mb_sweep(0, tuple(OFF[a]))); T = table(M_)
    if var == 'C6': return T, KS0*VS0
    f = np.isfinite(sk); sg = pd.Series(sk[f]).groupby(SL[f]).std().median(); e2 = (sp-pred)**2; V_ = np.array([np.nanmean(e2[z == q]) if (z == q).sum() > 30 else np.nan for q in range(3)]); V_ = pd.Series(V_).bfill().ffill().values+sg**2; ks = refit(sp, pred, SL, sk)[1] if var == 'refit' else kfull(c); return T, V_*ks
def solve(r, st, meth, pl, seeds, oracle, var):
    g = METH[meth][2]; tt, txn, SP, RG = E5.obs(r, st, pl, g); z = inputs(r); t0, t1 = z['win']; U = z['U']; U = U[(U[:, 0] >= t0) & (U[:, 0] <= t1)]; k = (tt >= t0) & (tt <= t1); tt, txn, SP, RG = tt[k], txn[k], SP[k], RG[k]; RG = np.where((RG > .5) & (RG < 15), RG, np.nan); a0 = U[0, 0]; x0, y0, p0 = truth(r, a0); gs = [np.random.default_rng(s) for s in seeds]
    s0 = np.zeros((len(seeds), 3)); s0[:, 0] = [x0+q.normal(0, .1) for q in gs]; s0[:, 1] = [y0+q.normal(0, .1) for q in gs]; s0[:, 2] = [p0+q.normal(0, np.deg2rad(3)) for q in gs]; o = OFF[list(pl)]; T = []; RS = []
    for a in pl:
        q, rs = anchor_model(r, st, a, var); q = q.copy(); m = ekf.Model.__new__(ekf.Model); m.dx, m.C0, m.A, m.B, m.dC0, m.dA, m.dB = q; q = table(m, g); q[0] = q[0]-OFF[a, 0]; T.append(q); RS.append(rs)
    DC = np.array([[[1., np.deg2rad(g), 1.]]]*len(pl)); out, v, sw = _multi(*(np.ascontiguousarray(U[:, i]) for i in range(3)), s0, tt, txn % 2 == 0, np.ascontiguousarray(RG), np.ascontiguousarray(SP), np.ascontiguousarray(o), np.stack(T), DC, np.stack(RS), meth != 'H1', oracle, np.stack(truth(r, tt)), GRID, VR0, *mb(), PR, ekf.GATE, DWELL)
    return dict(t=tt[:len(out)], S=out, ok=np.isfinite(out).all(2), var=v, switches=sw)
KY = ['meth', 'cond', 'pl', 'oracle', 'route', 'set']
def one5(j):
    m, pl, orc, r, st, seeds, det, var = j; tag = dict(zip(KY, (m, '-', nm(pl), orc, r, st))); t0 = time.time()
    try:
        o = solve(r, st, m, pl, seeds, orc, var); q = score(r, o, seeds, det); cel = gr = None
        if det:
            q, dp, dh, age = q; T, *_, cx, cy, hq = E5.grid(r); ok = (age <= 1) & (dp <= .3) & (dh <= 5); cel = pd.DataFrame(dict(cx=cx, cy=cy, hq=hq, n=ok.shape[1], ok=ok.sum(1))).groupby(['cx', 'cy', 'hq'], as_index=False).sum().assign(**tag)
            if st == 0: gr = pd.DataFrame(dict(i=np.arange(len(T)), dp=dp[:, 0], dh=dh[:, 0], age=age[:, 0])).assign(**tag)
        return q.assign(error='', run_s=time.time()-t0, **tag), cel, gr
    except Exception: return pd.DataFrame([dict(error=traceback.format_exc()[-500:], **tag)]), None, None
def go(J):
    J = sorted(J, key=lambda j: (j[3], j[4])); t0 = time.time(); A = []
    with ProcessPoolExecutor(4, initializer=init) as ex:
        for i, d in enumerate(ex.map(one5, J, chunksize=4)):
            A.append(d)
            if i % 500 == 0: print(i, len(J), round(time.time()-t0), flush=True)
    R = [pd.concat([v for v in x if v is not None], ignore_index=True) if any(v is not None for v in x) else None for x in zip(*A)]; bad = R[0][R[0].error != '']; print('작업', len(J), '오류', len(bad), bad.error.head(1).to_list(), f'{time.time()-t0:.0f}s', flush=True); return R
if __name__ == '__main__':
    s5, s20 = tuple(ekf.SEEDS[:5]), tuple(ekf.SEEDS)
    if sys.argv[1] == 'check':
        for a in range(8): *_, h, g = rt_sweep(a); print(AN[a], '보정 표 RMS', np.sqrt((h**2).mean()).round(3), '남은 차 RMS', np.sqrt((g**2).mean()).round(3)); 
        A_, B_, *_ = rt_sweep(0); print('C0 검사: 보간한 sweep s 대 진짜 sweep s RMS', np.sqrt(np.mean((ratio(A_, B_)-RTS)**2)).round(4))
        o = pd.read_csv(S5/'out/sweep_seeds.csv.gz'); J = [(m, p, False, r, 1, s5, False, 'old') for m in ('H1', 'H2', 'H3') for p in ((0,), (4,), (3, 6), (0, 3, 4, 6), (2, 5, 7)) for r in ROUTES]; D = go(J)[0]; m = D.merge(o, on=[*KY, 'fseed'], suffixes=('', '_o')); C_ = [c for c in D if c+'_o' in m and c not in ('run_s', 'error', 'switches')]; print('훑기 대조', len(m), len(D), max(float(np.nanmax(np.abs(m[c]-m[c+'_o']))) for c in C_))
        o = pd.read_csv(S5/'out/final_seeds.csv.gz'); u = o[o.meth.isin(['H2', 'H3']) & o.oracle].drop_duplicates(['meth', 'pl']).groupby('meth').head(2); J = [(q.meth, tuple(AN.index(a) for a in q.pl.split('+')), True, r, 2, s20, False, 'old') for q in u.itertuples() for r in ('B', 'Zigzag')]; D = go(J)[0]; m = D.merge(o, on=[*KY, 'fseed'], suffixes=('', '_o')); print('참값 선택 대조', len(m), len(D), max(float(np.nanmax(np.abs(m[c]-m[c+'_o']))) for c in C_)); sys.exit()
    var = sys.argv[2]; f = OUTD/f's5_{sys.argv[1]}_{var}.csv.gz'
    if sys.argv[1] == 'sweep': go([(m, p, False, r, s, s5, False, var) for p in SUB for r in ROUTES for s in range(3) for m in ('H2', 'H3')])[0].to_csv(f, index=False, float_format='%.7g')
    else:
        d = pd.read_csv(OUTD/f's5_sweep_{var}.csv.gz'); assert d.error.isna().all(); q = d.groupby(['meth', 'cond', 'pl', 'route'])['f_0.3_5'].mean().groupby(['meth', 'cond', 'pl']).mean().reset_index(name='f'); q['N'] = q.pl.str.count(r'\+')+1; q = q.sort_values(['meth', 'cond', 'N', 'f', 'pl']).groupby(['meth', 'cond', 'N']).head(3); q.to_csv(OUTD/f's5_finalists_{var}.csv', index=False)
        D, Ce, Gr = go([(m, tuple(AN.index(a) for a in p.split('+')), o, r, s, s20, True, var) for m, p in zip(q.meth, q.pl) for o in ((False, True) if '+' in p and var == 'refit' else (False,)) for r in ROUTES for s in range(10)]); D.to_csv(f, index=False, float_format='%.7g'); Ce.groupby(KY[:5]+['cx', 'cy', 'hq'], as_index=False)[['n', 'ok']].sum().to_csv(OUTD/f's5_cells_{var}.csv.gz', index=False); Gr.to_csv(OUTD/f's5_grid_{var}.csv.gz', index=False, float_format='%.5g')
