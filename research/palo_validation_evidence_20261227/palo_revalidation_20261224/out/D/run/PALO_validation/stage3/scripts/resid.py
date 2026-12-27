"""N2 잔차 e = s_실측 - s_RT(0도) 와 N1 잡음의 크기, 시간 상관. 모델별 0도 잔차가 선호하는 헤딩 회전(가중 최소제곱)도 적는다."""
from common import *
MA = ma(); D = __import__('fast').Fast(); rows = []
for r in ROUTES:
    S, _, c = observations(r); X = inputs(r)['X']; k = np.flatnonzero(c.in_window & np.isfinite(X[:, 1]) & np.isfinite(S[:, 0])); x, y, p = (v[k] for v in truth(r, X[:, 0])); R = COV['kappa_s']*ekf.vt(x, y, np.array(COV['V_s'])); m = X[k, 1]
    f = lambda v: (v.mean(), np.sqrt(np.mean(v**2)), np.corrcoef(v[1:], v[:-1])[0, 1]); e = m-S[k, 0]; rows.append((r, 'N2 e', len(k), *f(e), np.nan)); rows.append((r, 'N1', len(k), *f(noise(r)[k]), np.nan)); rows.append((r, 'sqrt(R) RMS', len(k), 0, np.sqrt(R.mean()), np.nan, np.nan))
    for n, q in (('M0', station(M4, 0)), ('Ma', station(MA, 0)), ('Mb', D.model(0))):
        for o, s in (('실측', m), ('RT', S[k, 0])): h, hx, hy, hp = q(x, y, p); v = s-h; rows.append((r, f'{o}-{n}', len(k), *f(v), np.rad2deg(np.sum(hp*v/R)/np.sum(hp**2/R))))
    for t in TAGS[1:]:
        for n, q in (('Ma', station(MA, t)), ('Mb', D.model(t))): h, hx, hy, hp = q(x, y, p); v = S[k, TAGS.index(t)]+e-h; rows.append((r, f'N2 {t:+g}-{n}', len(k), *f(v), np.rad2deg(np.sum(hp*v/R)/np.sum(hp**2/R))))
T = pd.DataFrame(rows, columns=['route', 'what', 'n', 'mean', 'rms', 'lag1', 'psi_pull_deg']); T.to_csv(OUT/'residual_stats.csv', index=False, float_format='%.5g'); print(T.pivot(index='what', columns='route', values=['mean', 'rms', 'lag1', 'psi_pull_deg']).round(3).to_string())
