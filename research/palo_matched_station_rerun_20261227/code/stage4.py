"""Stage 4 각도 탐색 재실행. 관측은 stage4/explore/scripts/explore.py 의 observe 그대로 만들고, 스테이션 모델만 같은 잔차 가정의 합성 sweep 에서 C6 절차로 다시 맞춘다.
 (a) RT sweep + 생성기의 편향(그 벌이 뽑은 값 포함), 깊이 평균, 상관 잔차, 누락 -> 0도 sweep 하나로 맞추고 psi+g 로 평가
 (b) RT sweep(g) + 실측 sweep 의 0도 dB 잔차(로봇 방향에 고정) -> 각도마다 따로 맞춤. 0도에서는 M4
 (c) 0도는 (b). 다른 각도는 주행과 같은 새 확률장을 sweep 자세에서 평가 -> 각도마다 따로 맞춤
Ma*: 22개 지점 조화식. Mb*: 직접파 2차원 모델 + 같은 sweep 에서 맞춘 보정 표. 사용: stage4.py run 경로 | check 경로"""
import sys, os; from pathlib import Path; sys.path.insert(0, str(Path(os.environ.get('PALO_V', '/home/user/pv/research/palo_validation_20261222'))/'stage4/explore/scripts'))
from station import *
import explore as X, pickle, time, traceback
from explore import W, observe, service, slots, field, GAM, ZETA, NS
from concurrent.futures import ProcessPoolExecutor
KEY = X.KEY; KD = 20/np.log(10); LOG0 = KD*np.arctanh(np.clip(PO.s_PRIMARY.values, -.99999, .99999)); LRT = RTA-RTB; DE = LOG0-LRT; ZR = np.digitize(np.hypot(PX-ekf.AXd, PY-ekf.AYd), gen.EDGE[1:3])
def load():
    W.update(pickle.loads((V/'stage4/explore/cache/prep.pkl').read_bytes())); W['ma'] = ma()
def biasdraw(n, c, seed, route):
    """gen.generate 가 그 벌에 뽑은 포트 편향(평균과의 차). 같은 난수 순서를 따라간다."""
    g = np.random.default_rng([seed, sum(map(ord, route)), 4]); [series(g, n, c['w'], c['tau']) for _ in range(3)]; return c['bias_sd']*g.standard_normal(2)
def pose_mean(p): w = np.stack([np.bincount(SL[k], 10**(v[k]/10), NP)/np.maximum(np.bincount(SL[k], minlength=NP), 1e-9) for v in p for k in [np.isfinite(v)]]); w[w == 0] = np.nan; return (w[0]-w[1])/(w[0]+w[1])
def sweep_gen(c, seed, extra, a=None, b=None, zone=None):
    """생성기와 같은 식의 sweep 패킷. extra: 그 벌의 포트 편향 차. 반환: 자세별 s, 패킷 s."""
    a, b = (RTA, RTB) if a is None else (a, b); z = ZR if zone is None else zone; HH = hat(depth(a, b), KN); mu = HH@c['dmean']+np.repeat(c['bias']+np.asarray(extra), NP); n = len(SL); g = np.random.default_rng([20261227, seed]); u = np.zeros((3, n))
    for i, j in zip(FIRST[:-1], FIRST[1:]):
        for k in range(3): u[k, i:j] = series(g, j-i, c['w'], c['tau'])
    v = [np.sqrt(c['rho'])*u[0]+np.sqrt(1-c['rho'])*k for k in u[1:]]
    if c['marg'] is not None: v = [marg(k, c['marg']) for k in v]
    sd = np.sum(HH*c['sd'][np.r_[z, z]], 1); p = np.stack([(a+mu[:NP]+0.)[SL]+v[0]*sd[:NP][SL], (b+mu[NP:])[SL]+v[1]*sd[NP:][SL]]); lost = (p < c['pmin']).any(0); p = np.minimum(p, c['pmax']); lost |= (g.random((2, n)) < 1/(1+np.exp(-(c['miss'][0]+c['miss'][1]*(p+100)/10)))).any(0); lost |= (g.random((2, n)) < np.array([[c['link']], [c['diag']]])).any(0); p[:, lost] = np.nan; return pose_mean(p), ratio(*p)
def fieldat(r, seed, g):
    """explore.newfield 와 같은 확률장을 sweep 자세에서 평가."""
    c = W['field'][r]; x = np.c_[PX, PY, .6*np.cos(PSI), .6*np.sin(PSI)]; n = np.random.default_rng([seed, sum(map(ord, r)), 5, GAM.index(g)]); o = []
    for _ in range(2): w = n.standard_normal((1024, 4))/np.abs(n.standard_normal((1024, 1)))/c['L']; o.append(np.sqrt(2/1024)*np.cos(x@w.T+n.uniform(0, 2*np.pi, 1024)).sum(1))
    return c['mu'][:, None]+c['sd'][:, ZR]*np.stack([o[0], c['rho']*o[0]+np.sqrt(1-c['rho']**2)*o[1]])
_c = {}
def models(r, st, resid, mc, g):
    """이름 -> (관측 모델, V_s, kappa_s)."""
    k = (r, st, resid, mc) if resid == 'a' else ('b', g) if resid == 'b' or g == 0 else (r, st, 'c', g)
    if k not in _c:
        if len(_c) > 40: _c.clear()
        if resid == 'a': c = W['coef'][r] if mc else {**W['coef'][r], 'miss': W['miss0'][r]}; sp, sk = sweep_gen(c, st, biasdraw(len(slots(r)), c, st, r)); row = SL; gb = 0
        elif resid == 'b' or g == 0: a, b = rt_at(g); sp = ratio(a+DE, b); row = PK.row.values; sk = np.tanh(np.arctanh(np.clip(PK.s.values, -.99999, .99999))+((a-b)-LRT)[row]/KD); gb = g
        else:
            f = W['field'][r]; a, b = rt_at(g); F = fieldat(r, st, g)[:, SL]; n = np.random.default_rng([20261227, st, 7, GAM.index(g)]); U = n.random(len(SL)); z = ZR[SL]
            for q in range(3): s = z == q; pool = np.flatnonzero(f['rz'] == q); F[:, s] += f['rem'][:, pool[(U[s]*len(pool)).astype(int)]]
            p = np.stack([a[SL], b[SL]])+F; sp, sk = pose_mean(p), ratio(*p); row = SL; gb = g
        base = mb_sweep(gb); Ta, pa = fit(sp); Tb, pb = fit(sp, base); _c[k] = (Ta, refit(sp, pa, row, sk)[:2], Tb, refit(sp, pb, row, sk)[:2])
    Ta, va, Tb, vb = _c[k]; gt = g if resid == 'a' else 0; return {'Ma*': (SM(table(Ta, gt)), *va), 'Mb*': (SM(table(Tb, gt), [(1, g, 0)]), *vb)}
def one(j):
    r, st, resid, sens, mc, g, z, which = j; t0 = time.time(); D = []; q = slots(r); tag = dict(zip(KEY, j)); P = []
    try:
        o = observe(r, st, resid, sens, mc, g, z); X_ = gen.xrows(o); M_ = models(r, st, resid, mc, g); x, y, p, s = q.x.values, q.y.values, q.yaw.values, o.s.values; w = inputs(r)['win']; f = np.isfinite(s)
        A_ = [('Ma', SM(table(W['ma'], g)), None, None), ('Mb', SM(None, [(1, g, 0)]), None, None)] if which == 'old' else [(n, m[0], None, None) for n, m in M_.items()]+([(n+'|refit', *m) for n, m in M_.items()] if which == 'both' else [])
        for n, m, V_, ks in A_:
            D.append(service(r, run(r, 'H2', X_, m, V_, ks)).assign(arm='H2', model=n, error='', miss=o.s.isna().mean()))
            if '|' not in n: e = s[f]-m.h(x[f], y[f], p[f]); va = M_.get(n, (0, [np.nan]*3, np.nan)); P.append(dict(**tag, model=n, res_rms=np.sqrt(np.mean(e**2)), res_mean=e.mean(), V0=va[1][0], V1=va[1][1], V2=va[1][2], kappa=va[2]))
    except Exception: D.append(pd.DataFrame(dict(fseed=ekf.SEEDS, error=traceback.format_exc()[-400:])))
    return pd.concat(D).assign(**tag, run_s=time.time()-t0), P
def jobs(r):
    J = []
    for s in range(NS): J += [(r, s, e, k, True, g, 0, 'both' if k == 0 else 'new') for k in (0, -3, 3) for e in 'abc' for g in GAM if not (e == 'c' and g == 0)]+[(r, s, 'a', 0, False, g, 0, 'new') for g in GAM]+[(r, s, 'a', 0, True, g, z, 'new') for g in GAM for z in ZETA]
    return J
def init(): load(); mb()
if __name__ == '__main__':
    r = sys.argv[2]; t0 = time.time(); J = jobs(r)
    if sys.argv[1] == 'check': J = [(*j[:7], 'old') for j in J if j[1] == 3 and j[3] == 0 and j[6] in (0, 1)]
    if sys.argv[1] == 'smoke': J = [j for j in J if j[1] == 0 and j[3] == 0 and j[4] and j[6] == 0]
    with ProcessPoolExecutor(4, initializer=init) as ex: R = list(ex.map(one, J))
    D = pd.concat([x[0] for x in R], ignore_index=True); e = D[D.error != '']; print(r, len(J), '오류', len(e), e.error.head(1).to_list(), f'{time.time()-t0:.0f}s')
    if sys.argv[1] == 'check':
        o = pd.read_csv(V/f'stage4/explore/out/seeds_{r}.csv.gz', keep_default_na=False, na_values=['']); k = [*KEY, 'model', 'fseed']; m = D.merge(o[o.arm == 'H2'], on=k, suffixes=('', '_o')); print('이전 값 대조', len(m), len(D), {c: float(np.abs(m[c]-m[c+'_o']).max()) for c in ('L', 'p95', 'out2', 'fail', 'outage')}); sys.exit()
    n = 's4_smoke_' if sys.argv[1] == 'smoke' else 's4_seeds_'; D.to_csv(OUTD/f'{n}{r}.csv.gz', index=False, float_format='%.9g'); pd.DataFrame([v for x in R for v in x[1]]).to_csv(OUTD/f'{n}{r}_model.csv', index=False, float_format='%.6g')
    if sys.argv[1] == 'smoke': print(D.groupby(['resid', 'gamma', 'model']).L.median().unstack().round(2).to_string()); print(pd.DataFrame([v for x in R for v in x[1]]).round(3).drop(columns=['route', 'set', 'sens', 'misscal', 'zeta']).to_string())
