"""레인 E 실행. explore.py prep(계수와 잔차장) / smoke / run 일꾼수 경로. 세부는 ../PRERUN_CHOICES_KO.md. gen.py 와 common.py 는 고치지 않는다."""
import sys, json, pickle, time, traceback
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'gen/scripts'))
import gen, common as C
from gen import *
from scipy.spatial import cKDTree
E = V/'stage4/explore'; GAM = [0, 22.5, -22.5, 45]; ZETA = [-2, -1, -.5, .5, 1, 2]; REF = dict(Loop=5.36, Zigzag=2.03, B=3.79); NS = 10; rawpower = gen.power; W = {}
HELD = dict(Loop=('B', 'Zigzag'), Zigzag=('Loop', 'B'), B=('Loop', 'Zigzag'))
feat = lambda q: np.c_[q.x, q.y, .6*np.cos(q.yaw), .6*np.sin(q.yaw)]; sfun = lambda a, b: np.tanh(np.log(10)/20*(a-b))

def ports_ok(r):
    """실측 로그의 A = 수식의 P_B(HFSS LP-45). 하나라도 어긋나면 멈춘다."""
    q = slots(r); a, b, _, fill = rawpower(r, 0); lp = r == 'Loop'; z = np.load(V/f"stage2/post/out/{'loop' if lp else 'bz'}/obs.npz"); k = q.s.notna().values & ~fill
    pb, pa = (db(z[n][:, TAGS.index(0), FP]) for n in ('PB', 'PA')); assert np.isin(a[k], pb).all() and np.isin(b[k], pa).all(), (r, '생성기 A/B 가 RT PB/PA 가 아니다')
    m = meas(r); assert np.nanmax(np.abs(sfun(m.P_A, m.P_B)-q.s)) < 1e-4; c = np.corrcoef(q.s[k], sfun(a, b)[k])[0, 1]; w = np.corrcoef(q.s[k], sfun(b, a)[k])[0, 1]; assert c > .5 and w < -.5, (r, c, w)
    out = dict(route=r, corr_meas=c, corr_swapped=w)
    for g in GAM:
        a, b, _, _ = rawpower(r, g); h = station(W['ma'], g)(q.x.values, q.y.values, q.yaw.values)[0]; v = np.corrcoef(h[k], sfun(a, b)[k])[0, 1]; assert v > .5, (r, g, v); out[f'corr_Ma_{g:g}'] = v
    return out

def field(r):
    """0도 실측 잔차 -> 자세 고정 잔차장 F (2, 슬롯), 나머지 표본, 새 장의 통계."""
    q = meas(r); a, b, _, _ = rawpower(r, 0); e = np.stack([q.P_A-a, q.P_B-b]); ok = np.isfinite(e).all(0); f = feat(q); d, i = cKDTree(f[ok]).query(f, k=40); w = np.exp(-(d**2-d[:, :1]**2)/(2*.05**2)); w /= w.sum(1, keepdims=True)
    F = (e[:, ok][:, i]*w).sum(-1); rem = (e-F)[:, ok]; z = q.z.values; mu = F.mean(1); sd = np.array([[np.sqrt(np.mean((F[p, z == k]-mu[p])**2)) for k in range(3)] for p in range(2)]); u = (F-mu[:, None])/sd[:, z]; rho = np.corrcoef(u)[0, 1]
    g = np.random.default_rng(0); i, j = g.integers(0, len(q), (2, 400000)); D = np.linalg.norm(f[i]-f[j], axis=1); B_ = np.linspace(0, 1.5, 31); n = np.digitize(D, B_)-1; mid = (B_[1:]+B_[:-1])/2; y = np.array([np.mean([(u[p, i]*u[p, j])[n == k].mean() for p in range(2)]) for k in range(30)]); L = curve_fit(lambda x, l: np.exp(-x/l), mid, y, .2, bounds=(.01, 10))[0][0]
    return dict(F=F, rem=rem, rz=z[ok], mu=mu, sd=sd, rho=rho, L=L, acf=y, var_share=1-rem.var(1)/e[:, ok].var(1), rem_sd=rem.std(1))
def newfield(r, seed, g):
    """같은 공간 통계의 새 표본. 상관 exp(-d/L) 의 스펙트럼은 자유도 1 다변량 t."""
    c = W['field'][r]; q = slots(r); x = feat(q); n = np.random.default_rng([seed, sum(map(ord, r)), 5, GAM.index(g)]); o = []
    for _ in range(2): w = n.standard_normal((1024, 4))/np.abs(n.standard_normal((1024, 1)))/c['L']; o.append(np.sqrt(2/1024)*np.cos(x@w.T+n.uniform(0, 2*np.pi, 1024)).sum(1))
    return c['mu'][:, None]+c['sd'][:, q.z.values]*np.stack([o[0], c['rho']*o[0]+np.sqrt(1-c['rho']**2)*o[1]])

def zpower(r, g, z):
    f = np.load(E/f'cache/z_{r}.npz'); k = int(np.flatnonzero(f['tags'][2:] == g+z)[0])+2; q = slots(r); j = np.abs(f['t'][None]-q.t.values[:, None]).argmin(1); return db(f['PB'][j, k]), db(f['PA'][j, k]), f['tap'][j, k] == 0, np.abs(f['t'][j]-q.t.values) > 1e-3
def observe(r, seed, resid, sens, misscal, g, z=0):
    """관측 한 벌. resid 는 a/b/c."""
    c = W['coef'][r] if misscal else {**W['coef'][r], 'miss': W['miss0'][r]}; p = zpower(r, g, z) if z else rawpower(r, g)
    if resid != 'a':
        f = W['field'][r]; zone = slots(r).z.values; n = np.random.default_rng([seed, sum(map(ord, r)), 6]); F = (f['F'] if resid == 'b' or g == 0 else newfield(r, seed, g)).copy(); U = n.random(len(zone))
        for k in range(3): s = zone == k; pool = np.flatnonzero(f['rz'] == k); F[:, s] += f['rem'][:, pool[(U[s]*len(pool)).astype(int)]]
        p = (p[0]+F[0], p[1]+F[1], *p[2:]); c = {**c, 'sd': 0*c['sd'], 'dmean': 0*c['dmean'], 'bias': 0*c['bias'], 'bias_sd': 0*c['bias_sd']}
    gen.power = lambda *_: p
    try: return gen.generate(r, g, seed, c, dict(sens=float(sens), cap='train'))
    finally: gen.power = rawpower

def service(r, o):
    """seed 별 지표. 격자 1 s, 가장 최근 출력을 격자 시각의 참값과 비교한다."""
    t, e = o['t'], o['h']; x, y, _ = truth(r, t); pe = np.hypot(o['St'][:, :, 0]-x[:, None], o['St'][:, :, 1]-y[:, None]); u = np.abs(e)/np.rad2deg(np.sqrt(o['P'])); w = inputs(r)['win']; T = np.arange(w[0], w[1]+1e-9, 1.); i = np.searchsorted(t, T, 'right')-1; X, Y, H = truth(r, T); S = o['St'][np.maximum(i, 0)]
    dp = np.hypot(S[..., 0]-X[:, None], S[..., 1]-Y[:, None]); dh = np.abs(wrapd(np.rad2deg(S[..., 2]-H[:, None]))); old = (i < 0) | (T-t[np.maximum(i, 0)] > 1); bad = old[:, None] | ~np.isfinite(dp+dh) | (dp > .3) | (dh > 5); run_ = best = np.zeros(bad.shape[1])
    for b in bad: run_ = (run_+1)*b; best = np.maximum(best, run_)
    return pd.DataFrame(dict(fseed=ekf.SEEDS, L=np.sqrt((e**2).mean(0)), p95=np.percentile(pe, 95, axis=0), out2=(u > 2).mean(0), fail=bad.mean(0), fail_pos=(dp > .3).mean(0), fail_head=(dh > 5).mean(0), fail_age=old.mean(), outage=best, n_grid=len(T), mirror=o['mirror'], nonfinite=(~np.isfinite(e)).sum(0)))
def init():
    W.update(pickle.loads((E/'cache/prep.pkl').read_bytes())); W['ma'] = ma(); W['mb'] = __import__('fast').Fast()
KEY = ('route', 'set', 'resid', 'sens', 'misscal', 'gamma', 'zeta')
def one(j):
    r, st, resid, sens, mc, g, z = j; t0 = time.time(); D = []; q = slots(r); base = inputs(r); tag = dict(zip(KEY, j))
    try:
        if resid == 'real': arms = [('H0', 'H0', None), ('H1', '-', None), ('H2', 'M4', station(M4, 0)), ('H2', 'Ma', station(W['ma'], 0)), ('H2', 'Mb', W['mb'].model(0))]; mis = np.nan
        else:
            o = observe(r, st, resid, sens, mc, g, z); mis = o.s.isna().mean(); C._inp[r] = {**base, 'X': xrows(o), 'txn': o.txn.values}; arms = [('H1', '-', None), ('H2', 'Ma', station(W['ma'], g)), ('H2', 'Mb', W['mb'].model(g))]
        for a, m, f in arms: D.append(service(r, run(r, a, None, f)).assign(arm=a, model=m, error='', miss=mis))
    except Exception: D.append(pd.DataFrame(dict(fseed=ekf.SEEDS, error=traceback.format_exc()[-400:])))
    finally: C._inp[r] = base
    return pd.concat(D).assign(**tag, run_s=time.time()-t0)
def jobs():
    J = [(r, 0, 'real', 0, True, 0, 0) for r in ROUTES]
    for r in ROUTES:
        for s in range(NS):
            J += [(r, s, e, k, True, g, 0) for e in 'abc' for k in (-3, 0, 3) for g in GAM if not (e == 'c' and g == 0)]+[(r, s, 'a', 0, False, g, 0) for g in GAM]+[(r, s, 'a', 0, True, g, z) for g in GAM for z in ZETA]
    return sorted(J, key=lambda j: -dict(Loop=4, B=2, Zigzag=1)[j[0]])
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor
    if sys.argv[1] == 'prep':
        P_ = json.loads((G/'out/picked_levels.json').read_text()); W.update(ma=ma()); c0 = {r: fit(HELD[r], P_[r]['P'], P_[r]['R']) for r in ROUTES}; W.update(coef={r: calibrate_miss(c0[r]) for r in ROUTES}, miss0={r: c0[r]['miss'] for r in ROUTES}, field={r: field(r) for r in ROUTES}); (E/'cache/prep.pkl').write_bytes(pickle.dumps({k: W[k] for k in ('coef', 'miss0', 'field')}))
        T = pd.DataFrame([ports_ok(r) for r in ROUTES]); T.to_csv(E/'out/port_check.csv', index=False, float_format='%.5g'); print(T.round(3).to_string())
        T = pd.DataFrame([dict(route=r, miss_shift=W['coef'][r]['miss_shift'], L_m=f['L'], rho=f['rho'], share_A=f['var_share'][0], share_B=f['var_share'][1], rem_A=f['rem_sd'][0], rem_B=f['rem_sd'][1], **{f'mu_{p}': f['mu'][i] for i, p in enumerate('AB')}, **{f'sd_{p}{k}': f['sd'][i, k] for i, p in enumerate('AB') for k in range(3)}) for r, f in W['field'].items()]); T.to_csv(E/'out/residual_field.csv', index=False, float_format='%.5g'); print(T.round(3).to_string()); sys.exit()
    J = jobs(); t0 = time.time(); D = []
    if sys.argv[1] == 'smoke': J = [j for j in J if j[0] == 'Zigzag' and (j[2] == 'real' or (j[1] == 0 and j[3] == 0 and j[5] in (0, 22.5) and j[6] == 0))]
    else: J = [j for j in J if j[0] == sys.argv[3]]
    with ProcessPoolExecutor(int(sys.argv[2]), initializer=init) as ex:
        for i, d in enumerate(ex.map(one, J)):
            D.append(d)
            if i % 100 == 0: print(i, len(J), round(time.time()-t0), flush=True)
    D = pd.concat(D, ignore_index=True); f = E/(f'out/seeds_{sys.argv[3]}.csv.gz' if sys.argv[1] == 'run' else 'cache/smoke.csv'); D.to_csv(f, index=False, float_format='%.9g'); bad = D[D.error != '']; print('작업', len(J), '행', len(D), '오류 행', len(bad), 'NaN', D.get('nonfinite', pd.Series([0])).sum(), f'{time.time()-t0:.0f}s'); print(bad.error.head(2).to_list()); sys.exit(len(bad) > 0)
