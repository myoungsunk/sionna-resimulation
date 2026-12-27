"""Stage 3 재실행. N2: s = RT(g) + (실측 - RT(0)). 같은 규칙으로 만든 sweep 을 C6 절차로 맞추면 스테이션 모델은 M4 + [Ma(g) - Ma(0)] 이고(조화식은 선형이라 정확히 같다), 2차원판은 M4 + [Mb(g) - Mb(0)] 이다. 0도에서는 둘 다 M4.
경로·seed·게이트·판정 규칙은 원본(stage3/scripts/runs.py, analyze.py) 그대로. 사용: stage3.py f2|f4|f5"""
from station import *
import time, traceback
from concurrent.futures import ProcessPoolExecutor
import runs as R3
MA = ma(); T4 = table(M4); KEYS = ('route', 'model', 'noise', 'var', 'tag', 'rot', 'zeta'); _v = {}
def smodel(m, kind, g):
    if kind == 'N1': return SM(table(MA, g)) if m == 'Ma' else SM(None, [(1, g, 0)])
    if m == 'Ma': return SM(add((1, T4), (1, table(MA, g)), (-1, table(MA, 0))))
    return SM(T4, [(1, g, 0), (-1, 0, 0)] if g else [])
def variance(m, kind, g):
    """같은 세계의 sweep 에서 다시 구한 V_s, kappa_s."""
    if (m, kind, g) in _v: return _v[m, kind, g]
    a, b = rt_at(g); s0, sg = RTS, ratio(a, b); row, sk = PK.row.values, PK.s.values
    if kind == 'N1': n = np.random.default_rng([SEED, 9]).standard_normal(len(sk))*np.sqrt(KS0*VS0[PZ[row]]); sk = sg[row]+n; sp = pd.Series(sk).groupby(row).mean().values; pred = fit(sp)[1] if m == 'Ma' else mb_sweep(g)
    else: d = sg-s0; sk = sk+d[row]; sp = PO.s_PRIMARY.values+d; pred = fit(sp)[1] if m == 'Ma' else fit(PO.s_PRIMARY.values)[1]+mb_sweep(g)-mb_sweep(0)
    V_, k, _ = refit(sp, pred, row, sk); _v[m, kind, g] = (V_, max(k, 1.)); return _v[m, kind, g]
_o = {}
def rt_s(r, g, z):
    if r not in _o: _o[r] = observations(r)[0]
    S = _o[r]
    if not z: return S[:, TAGS.index(g)], S[:, 0]
    if (r, 'z') not in _o: f = np.load(V/f'stage4/explore/cache/z_{r}.npz'); t = inputs(r)['X'][:, 0]; j = np.abs(f['t'][None]-t[:, None]).argmin(1); s = (f['PB']-f['PA'])/(f['PA']+f['PB']); s = s[j]; s[np.abs(f['t'][j]-t) > 1e-3] = np.nan; _o[r, 'z'] = (s, list(f['tags'][2:])); 
    s, tg = _o[r, 'z']; e = s[:, 0]-S[:, 0]; assert np.nanmax(np.abs(e[np.isfinite(S[:, 0])])) < 1e-9; return s[:, tg.index(g+z)+2], S[:, 0]
def one(j):
    r, m, kind, var, g, rot, z = j; t0 = time.time()
    try:
        sg, s0 = rt_s(r, g, z); X = inputs(r)['X'].copy(); X[:, 1] = stream(r, sg, s0, kind); w = inputs(r)['win']; k = (X[:, 0] >= w[0]) & (X[:, 0] <= w[1]) & np.isfinite(X[:, 1]); mod = smodel(m, kind, g); V_, ks = (None, None) if var == 'C6' else variance(m, kind, g); o = run(r, 'H2', X, mod, V_, ks, rot); d = metrics(r, o); x, y, p = truth(r, X[k, 0]); e = X[k, 1]-mod.h(x, y, p); d = d.assign(res_rms=np.sqrt(np.mean(e**2)), res_mean=e.mean())
        if rot: d = d.assign(**R3.recover(r, o))
        d['error'] = ''
    except Exception: d = pd.DataFrame(dict(seed=ekf.SEEDS, error=traceback.format_exc()[-400:]))
    for i, k in enumerate(KEYS): d.insert(i, k, j[i])
    return d.assign(run_s=time.time()-t0)
def jobs(l):
    M = ('Ma', 'Mb')
    if l == 'f2': return [(r, m, 'N2', v, g, 0, 0) for r in ROUTES for m in M for v in ('C6', 'refit') for g in TAGS]+[(r, m, 'N1', v, g, 0, 0) for r in ROUTES for m in M for v in ('C6', 'refit') for g in TAGS]
    if l == 'f4': return [(r, m, 'N2', 'C6', g, d, 0) for r in ROUTES for m in M for g in TAGS for d in R3.ROT]
    if l == 'f5': return [(r, m, 'N2', 'C6', g, 0, z) for r in ROUTES for m in M for g in (0, 22.5, 45, -22.5) for z in R3.ZETA]
def init(): mb()
if __name__ == '__main__':
    l = sys.argv[1]; J = sorted(jobs(l), key=lambda j: -dict(Loop=4, B=2, Zigzag=1)[j[0]]*(9 if j[1] == 'Mb' else 1)); t0 = time.time(); D = []
    with ProcessPoolExecutor(4, initializer=init) as ex:
        for i, d in enumerate(ex.map(one, J)):
            D.append(d)
            if i % 50 == 0: print(i, len(J), round(time.time()-t0), flush=True)
    D = pd.concat(D, ignore_index=True); D.to_csv(OUTD/f's3_{l}.csv.gz', index=False, float_format='%.10g'); e = D[D.error != '']; print(l, len(J), '오류', len(e), e.error.head(1).to_list(), 'NaN', D.nonfinite.sum(), f'{time.time()-t0:.0f}s')
    if l == 'f2': pd.DataFrame([dict(model=m, noise=n, tag=g, **{f'V{i}': v[0][i] for i in range(3)}, kappa=v[1], **{f'R{i}': v[0][i]*v[1] for i in range(3)}) for m in ('Ma', 'Mb') for n in ('N1', 'N2') for g in TAGS for v in [variance(m, n, g)]]).to_csv(OUTD/'s3_variance.csv', index=False, float_format='%.5g')
