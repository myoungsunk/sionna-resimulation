"""Audit: (1) F0 for Zigzag straight from the unmodified ekf.run, (2) verdicts recomputed from seeds_f2.csv."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
V = Path(sys.argv[1]); A = V/'stage0/src/repo_A/research/awpl_heading_rmse_vs_axes_20261221'
sys.dont_write_bytecode = True; sys.path.insert(0, str(A/'c6_snapshot/code')); import ekf
for a in ('H0', 'H1', 'H2'):
    p, tr, c = ekf.run('Zigzag', a); print('F0 Zigzag', a, round(p.head_rmse.median(), 4), 'seeds', len(p))
s = pd.read_csv(V/'stage3/out/seeds_f2.csv'); assert s.error.isna().all() and (s.nonfinite == 0).all()
print(s.groupby(['model', 'noise', 'arm']).size().to_string())
rng = np.random.default_rng(1); rows = []
for (r, m, n), g in s[s.model.isin(['Ma', 'Mb'])].groupby(['route', 'model', 'noise']):
    b = g[g.tag == 0].set_index('seed')
    for t, h in g[g.tag != 0].groupby('tag'):
        h = h.set_index('seed').loc[b.index]; d = (b.L-h.L).to_numpy(); D = b.L.median()-h.L.median()
        bs = np.median(d[rng.integers(0, len(d), (10000, len(d)))], 1); lo, hi = np.percentile(bs, [2.5, 97.5])
        pos = h.pos_p95.median()/b.pos_p95.median(); d2 = 100*(h.out2sig.mean()-b.out2sig.mean())
        v = '개선' if D >= .5 and lo > 0 and pos <= 1.1 and d2 <= 5 else '손실' if D <= -.5 and hi < 0 else '보조악화' if D >= .5 and lo > 0 else '-'
        rows.append((r, m, n, t, D, lo, hi, pos, d2, v))
T = pd.DataFrame(rows, columns='route model noise tag D lo hi pos d2 mine'.split())
R = pd.read_csv(V/'stage3/out/verdict_by_route.csv'); R['theirs'] = R.verdict.map(lambda x: '개선' if x == '개선' else '손실' if x == '손실' else '보조악화' if '보조' in x else '-')
M = T.merge(R, on=['route', 'model', 'noise', 'tag']); print('cells', len(M), 'verdict mismatches', (M.mine != M.theirs).sum(), 'max |D diff|', (M.D_x-M.D_y).abs().max())
print(M[M.mine != M.theirs][['route', 'model', 'noise', 'tag', 'D_x', 'lo_x', 'hi_x', 'pos', 'd2', 'mine', 'theirs']].to_string())
def overall(v): return '경로 의존' if (v == '손실').any() else '유지 권고' if (v == '개선').any() else '근거 없음'
O = T.groupby(['model', 'noise', 'tag']).mine.apply(overall).unstack(['model', 'noise']); print(O.to_string())
# stricter reading: secondary worsening counted as a loss
O2 = T.groupby(['model', 'noise', 'tag']).mine.apply(lambda v: '경로 의존' if v.isin(['손실', '보조악화']).any() or False else overall(v)).unstack(['model', 'noise'])
print('angles 유지 권고 in all four:', [t for t in O.index if (O.loc[t] == '유지 권고').all()])
print('per-route position ratio > 1.1 while not flagged as loss:'); print(T[(T.pos > 1.1) & (T.mine == '-')][['route', 'model', 'noise', 'tag', 'D', 'pos']].round(2).to_string())
