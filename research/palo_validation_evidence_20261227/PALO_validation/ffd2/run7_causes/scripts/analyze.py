"""주행 단위 교차검증과 판정. -> out/causes.csv, out/fits_by_fold.csv, out/per_run.csv, out/within_run.csv, out/offaxis.csv"""
from grid import *
GR = GRID; N = np.load(R/'cache/n.npy'); n = N.sum(1); lim = lambda **k: (lambda p: all(a-1e-9 <= p.get(q, 0.) <= b+1e-9 for q, (a, b) in k.items()))
OK = {'1d': lim(g=(-2, 2)), '2a': lim(N=(-999, -100)), '2b': lim(x0=(-95, -75), k=(.2, 2)), '3': lim(cm=(0, 10**(-15/20)+1e-3)), '4a': lim(az_rot=(-5, 5)), '4b': lim(tag=(-3, 3)), '4c': lim(az_rot=(-5, 5), tag=(-3, 3)), '5a': lambda p: np.hypot(p['tx'], p['ty']) <= 10, '5b': lambda p: p['face'].startswith('down'),
      '6a': lim(ax=(-.1, .1), ay=(-.1, .1), az=(-.1, .1)), '6b': lim(fwd=(-.05, .05), left=(-.05, .05), h=(-.05, .05)), '7a': lim(tau=(-.3, .3)), '7b': lim(tau=(-.3, .3), tag=(-3, 3)), '9a': lim(f0=(6.44, 6.54), bw=(100, 999)), '10': lim(a10=(-3, 3), b10=(-30, 30)), '8c': lim(alpha=(.5, 1.5))}
NAME = {'0a': '대조: 상수 더하기', '0b': '대조: 배율과 상수', '1a': '실측 정의 PRIMARY', '1b': '실측 정의 SENS', '1c': '실측 보정 없음', '1d': '포트 이득 불균형', '2a': '잡음 바닥', '2b': '전력 압축', '3': '태그 포트 결합', '4a': '앵커 연직축 회전', '4b': '태그 yaw 오프셋(=7 yaw)', '4c': '앵커 회전 + 태그 yaw', '5a': '앵커 기울기', '5b': '앵커 패치 면 방향', '6a': '앵커 위치·높이', '6b': '태그 위치·높이', '7a': '시각 지연', '7b': '시각 지연 + yaw', '8a': '다중경로, 첫 경로', '8b': '다중경로, 전체 전력', '8c': '반사 진폭 배율', '8d': '첫 샘플 규칙(우리식)', '9a': '주파수 가중(중심, 너비)', '9b': '채널 5 펄스', '10': '이탈각별 편파 이득·위상'}
fmt = lambda p: ', '.join(f'{k}={v:g}' if not isinstance(v, str) else f'{k}={v}' for k, v in p.items()) or '-'
def edge(c, p): return any(not isinstance(v, str) and k not in ('cp', 'b10') and len({q.get(k) for q in GR[c]}) > 1 and v in (min(q[k] for q in GR[c]), max(q[k] for q in GR[c])) and not (k == 'cm' and v == 0) and not (k == 'N' and v == -115) and not (k == 'bw' and v == 400) for k, v in p.items()) if c in GR else False
def cv(E, keep=None):
    """E (매개변수, 주행) 제곱오차 합. -> 전체 최적 번호, 접힘별 번호, 뺀 주행의 제곱오차 합"""
    M = np.arange(len(E)) if keep is None else np.flatnonzero(keep); T = E[M].sum(1); f = [M[(T-E[M, i]).argmin()] for i in range(8)]; return M[T.argmin()], f, E[f, range(8)]
def verdict(red, k, ok): return '유력' if red >= 10 and k >= 6 and ok else '설명력 없음' if red < 5 else '가능' if ok else '가능(값이 그럴듯하지 않음)'
if __name__ == '__main__':
    d = data(); L, PF, PR, WI, OA = [], [], [], [], []; ri = d.run.map({r: i for i, r in enumerate(RUN)}).values; rm = lambda e, k: np.sqrt(e.sum()/k.sum()); lp = data(True); print('Loop', len(lp)); bad = np.isin(RUN, BAD)
    sse = lambda e, m=None: np.bincount(ri if m is None else ri[m], np.square(e), 8)
    for ffd in ('old', 'new'):
        for fix in (0, 1):
            z = np.load(R/f'cache/sse_{ffd}_{fix}.npz'); m = Model(ffd, fix, d); H = m.H({}); off = m.off.copy(); s0 = sval(ports(m, H, {})); ca = cals(m, H); ml = Model(ffd, fix, lp); Hl = ml.H({}); sl0 = sval(ports(ml, Hl, {})); rt = np.load(R/f'cache/rt_{ffd}_{fix}.npz'); q = d[['run', 'txn']].merge(pd.DataFrame(dict(run=rt['run'], txn=rt['txn'], j=np.arange(len(rt['txn'])))), how='left', on=['run', 'txn']).j.values; w = np.isfinite(q); hr = rt['H'][q[w].astype(int)]; nr = np.bincount(ri[w], minlength=8); AL = np.arange(0, 4.01, .25)
            def rs(a, rule='p6'): return sval(tap(hr[:, 0]+a*(hr[:, 1]-hr[:, 0]), m.w, rule))
            RS = np.stack([rs(a) for a in AL], 1); tot = sval((np.abs(hr[:, 1])**2).mean(1))
            for mi, me in enumerate(MEAS[:2]):
                S = d[f's_{me}'].values; b = sse(S-s0); assert np.allclose(b, z['1d'][GR['1d'].index(dict(g=0.)), ..., mi].sum(1), rtol=1e-6); rb = rm(b, n)
                def add(c, base, e, nn, p='-', folds=(), ok=True, extra=None, lb=None, la=None):
                    r0, r1 = rm(base, nn), rm(e, nn); k = int((e < base).sum()); red = 100*(1-r1/r0); v = verdict(red, k, ok) if c[0] != '0' or c == '0' else '대조'
                    if c in ('0a', '0b'): v = '대조'
                    L.append(dict(candidate=c, name=NAME[c], ffd=ffd, setting='바로잡음' if fix else '원래', meas=me, fit=p, fit_folds=' | '.join(folds), plausible=ok, n=int(nn.sum()), rmse_before=r0, rmse_cv=r1, reduction_pct=red, runs_reduced=k, verdict=v, reduction_ex3_pct=100*(1-rm(e[~bad], nn[~bad])/rm(base[~bad], nn[~bad])), **(extra or {}), loop_before=lb, loop_after=la)); PR.extend(dict(candidate=c, ffd=ffd, setting=L[-1]['setting'], meas=me, run=r, n=nn[i], rmse_before=np.sqrt(base[i]/nn[i]), rmse_cv=np.sqrt(e[i]/nn[i])) for i, r in enumerate(RUN))
                SL = lp[f's_{me}'].values; lr = lambda s: np.sqrt(np.mean((SL-s)**2)); l0 = lr(sl0)
                for c, X in (('0a', np.ones((len(S), 1))), ('0b', np.c_[np.ones(len(S)), s0])):
                    y = S-(s0 if c == '0a' else 0); e = np.zeros(8); sol = lambda k: np.linalg.lstsq(X[k], y[k], rcond=None)[0]; fo = [sol(ri != i) for i in range(8)]; a = sol(ri >= 0)
                    for i in range(8): e[i] = np.sum((y[ri == i]-X[ri == i]@fo[i])**2)
                    add(c, b, e, n, ', '.join(f'{v:.3f}' for v in a), [], True, None, l0, lr((sl0 if c == '0a' else 0)+np.c_[np.ones(len(SL)), sl0][:, :X.shape[1]]@a))
                if mi == 0:
                    for c, x in (('1a', 'primary'), ('1b', 'sens'), ('1c', 'uncorr')): add(c, b, sse(d[f's_{x}'].values-s0), n, x, [], True, None, l0, np.sqrt(np.mean((lp[f's_{x}']-sl0)**2)))
                for c in GR:
                    E = z[c][..., mi].sum(2); a, f, e = cv(E); g = OK.get(c); ok = True if g is None else bool(all(g(GR[c][i]) for i in [a, *f])); x = dict(edge=edge(c, GR[c][a]) or any(edge(c, GR[c][i]) for i in f), rmse_insample=rm(E[a], n))
                    if g is not None: a2, f2, e2 = cv(E, np.array([bool(g(p)) for p in GR[c]])); x |= dict(fit_restricted=fmt(GR[c][a2]), rmse_cv_restricted=rm(e2, n), reduction_restricted_pct=100*(1-rm(e2, n)/rb), runs_restricted=int((e2 < b).sum()))
                    if c in CHEAP: ml.H({})
                    pl = real(ml, GR[c][a]); sl = sval(ports(ml, Hl if c in CHEAP else ml.H(pl), pl | dict(cal=ca[me]))); add(c, b, e, n, fmt(GR[c][a]), [fmt(GR[c][i]) for i in f], ok, x, l0, lr(sl))
                    if c in ('4b', '7a', '7b'):
                        for i, r in enumerate(RUN):
                            A = z[c][:, i, :, mi]; j = [A[:, 1].argmin(), A[:, 0].argmin()]; bb = z['1d'][GR['1d'].index(dict(g=0.)), i, :, mi]; WI.append(dict(candidate=c, ffd=ffd, setting='바로잡음' if fix else '원래', meas=me, run=r, clock_fail=r in BAD, fit_odd=fmt(GR[c][j[0]]), fit_even=fmt(GR[c][j[1]]), rmse_before=np.sqrt(bb.sum()/n[i]), rmse_cross=np.sqrt((A[j[0], 0]+A[j[1], 1])/n[i])))
                Sr = S[w]; br = sse(Sr-RS[:, 0], w); add('8a', br, sse(Sr-RS[:, 4], w), nr, 'α=1'); add('8b', br, sse(Sr-tot, w), nr, '-')
                E = np.stack([sse(Sr-RS[:, i], w) for i in range(len(AL))]); a, f, e = cv(E); P = [dict(alpha=float(v)) for v in AL]; g = OK['8c']; a2, f2, e2 = cv(E, np.array([g(p) for p in P])); add('8c', br, e, nr, fmt(P[a]), [fmt(P[i]) for i in f], all(g(P[i]) for i in [a, *f]), dict(edge=a in (len(AL)-1,), rmse_insample=rm(E[a], nr), fit_restricted=fmt(P[a2]), rmse_cv_restricted=rm(e2, nr), reduction_restricted_pct=100*(1-rm(e2, nr)/rm(br, nr)), runs_restricted=int((e2 < br).sum())))
                th = np.rad2deg(off)
                for lo, hi in zip((0, 10, 20, 30, 40, 50, 60), (10, 20, 30, 40, 50, 60, 90)):
                    k = (th >= lo) & (th < hi)
                    if k.sum(): e = S[k]-s0[k]; OA.append(dict(ffd=ffd, setting='바로잡음' if fix else '원래', meas=me, theta_lo=lo, theta_hi=hi, n=int(k.sum()), rmse=np.sqrt(np.mean(e**2)), mean=e.mean(), slope=np.polyfit(s0[k], S[k], 1)[0], corr=np.corrcoef(S[k], s0[k])[0, 1], fp_weak_med=np.median(np.minimum(d.fp_A, d.fp_B)[k])))
    L = pd.DataFrame(L); o = {c: i for i, c in enumerate(NAME)}; L = L.sort_values(['candidate', 'ffd', 'setting', 'meas'], key=lambda c: c.map(o) if c.name == 'candidate' else c); L.to_csv(R/'out/causes.csv', index=False, float_format='%.6g')
    for n_, x in dict(per_run=PR, within_run=WI, offaxis=OA).items(): pd.DataFrame(x).to_csv(R/f'out/{n_}.csv', index=False, float_format='%.6g')
    pd.set_option('display.width', 300, 'display.max_colwidth', 60); print(L[L.meas == 'current'][['candidate', 'ffd', 'setting', 'fit', 'plausible', 'edge', 'rmse_before', 'rmse_cv', 'reduction_pct', 'runs_reduced', 'reduction_restricted_pct', 'runs_restricted', 'loop_before', 'loop_after', 'verdict']].round(3).to_string(index=False))
    print(L[L.meas == 'primary'][['candidate', 'ffd', 'setting', 'fit', 'plausible', 'rmse_before', 'rmse_cv', 'reduction_pct', 'runs_reduced', 'reduction_restricted_pct', 'loop_before', 'loop_after', 'verdict']].round(3).to_string(index=False)); print(pd.DataFrame(OA).round(2).to_string())
