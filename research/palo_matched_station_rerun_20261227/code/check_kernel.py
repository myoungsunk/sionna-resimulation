"""커널 = 원본 ekf.run/common.run. 저장된 이전 seed 별 값(seeds_f2.csv)과도 대조한다. 사용: check_kernel.py 경로"""
from kern import *; import time
D_ = pd.read_csv(OUT/'seeds_f2.csv'); MA = ma(); bad = 0; r = sys.argv[1]; S, _, c = observations(r); X0 = inputs(r)['X']
def cmp(n, o, L): global bad; e = np.abs(o['rmse']-L).max(); bad += e > 1e-7; print(r, n, '이전 seed별 L 과 최대차', f'{e:.2e}', 'L', round(np.median(o['rmse']), 4), flush=True)
for a in ('H0', 'H1'): cmp(a, run(r, a, X0), D_[(D_.route == r) & (D_.arm == a)].L.values)
for kind in ('N1', 'N2'):
    for g in (0, 22.5, -45):
        X = X0.copy(); X[:, 1] = stream(r, S[:, TAGS.index(g)], S[:, 0], kind)
        for n, m in (('M0', SM(table(M4, g))), ('Ma', SM(table(MA, g))), ('Mb', SM(None, [(1, g, 0)]))):
            if n == 'M0' and g: continue
            t = time.time(); o = run(r, 'H2', X, m); d = D_[(D_.route == r) & (D_.model == n) & (D_.noise == kind) & (D_.tag == g)]; cmp(f'{kind} {n} {g:+g} {time.time()-t:.1f}s', o, d.L.values); q = metrics(r, o); bad += np.abs(q.nis_s.values-d.nis_s.values).max() > 1e-6 or np.abs(q.pos_p95.values-d.pos_p95.values).max() > 1e-7
print(r, '실패', bad); sys.exit(int(bad))
