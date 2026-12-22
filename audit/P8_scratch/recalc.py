import numpy as np, pandas as pd, itertools
from pathlib import Path
D = Path('research/pol_heading_causal_20261221/P8'); RUNS = ['B','C2','A1_R19B','A2_R19B','A2_R20','C2S_R20','S1_R18','S2_R18']; TEST = RUNS[2:]; BAD = ['A2_R19B','C2S_R20','S2_R18']
ARMS = ['B0','B1','P1','P1w','P2_1.5','P3','P4','P4c','P5','SEP','UNB','UNB1','SHUF','SHUFw','JTAP','JTAPw','ORA_R','ORA_G','P1s','P1ws','SEPs','UNBs','ORA_Rs']
Z = {}
def get(m, r, a):
    if (m, r, a) not in Z: z = np.load(D/f'runs/main/{m}/{r}__{a}.npz'); Z[m, r, a] = (z['t'], z['head'].astype(float))
    return Z[m, r, a]
rm = lambda m, r, a: np.sqrt(np.mean(get(m, r, a)[1]**2))
T = pd.DataFrame({a: [rm(2.3, r, a) for r in RUNS] for a in ARMS}, index=RUNS).T; print(T.round(2).to_string())
# 저장된 run_metrics와 대조
R = pd.read_csv(D/'results/run_metrics.csv'); R['arm'] = R.arm.replace({'P2': 'P2_1.5'})
mx = max(abs(rm(m, r, a)-R[(R.m == m) & (R.run == r) & (R.arm == a)].rmse.iloc[0]) for m in (2.3, 1.8, 0.0) for r in RUNS for a in ARMS); print('run_metrics rmse max diff', mx)
# n_txn identical across arms within run/m, finite
for m in (2.3, 1.8, 0.0):
    for r in RUNS:
        n = {get(m, r, a)[1].shape for a in ARMS}; assert len(n) == 1, (m, r, n); assert all(np.isfinite(get(m, r, a)[1]).all() for a in ARMS)
        assert all(np.array_equal(get(m, r, a)[0], get(m, r, 'B0')[0]) for a in ARMS)
print('shapes/time axes consistent')
rng = np.random.default_rng(7)
def blocks(m, r, a, w): t, h = get(m, r, a); b = ((t-t[0])//w).astype(int); return np.bincount(b, (h**2).mean(1)), np.bincount(b)
def d_run(m, r, a, c, w=30, idx=None):
    sa, n = blocks(m, r, a, w); sc, _ = blocks(m, r, c, w); k = n > 0; sa, sc, n = sa[k], sc[k], n[k]
    if idx is None: return np.sqrt(sa.sum()/n.sum())-np.sqrt(sc.sum()/n.sum())
    i = rng.integers(0, len(n), (idx, len(n))); return np.sqrt(sa[i].sum(1)/n[i].sum(1))-np.sqrt(sc[i].sum(1)/n[i].sum(1))
def grp(m, a, c, runs, NB=4000, w=30):
    pt = np.array([d_run(m, r, a, c, w) for r in runs]); n = len(runs); g = np.zeros(NB); ix = rng.integers(0, n, (NB, n))
    for s in range(n):
        B = np.array([d_run(m, r, a, c, w, NB) for r in runs]); g += B[ix[:, s], np.arange(NB)]
    ro = pt[ix].mean(1)   # run만 재표집
    from scipy import stats
    tci = stats.t.interval(.95, n-1, pt.mean(), pt.std(ddof=1)/np.sqrt(n)) if n > 1 else (np.nan, np.nan)
    return pt, pt.mean(), np.quantile(g/n, [.025, .975]), np.quantile(ro, [.025, .975]), tci
G = {'all8': RUNS, 'test6': TEST, 'ok5': [r for r in RUNS if r not in BAD], 'testok3': [r for r in TEST if r not in BAD]}
DG = pd.read_csv(D/'results/delta_group.csv'); DG['arm'] = DG.arm.replace({'P2': 'P2_1.5'}); DG['ref'] = DG.ref.replace({'P2': 'P2_1.5'}); gname = {'all8': 'all8', 'test6': 'test6', 'ok5': 'clock_ok5', 'testok3': 'test_clock_ok3'}
print('\n== 차이: 내 값 mean [2단계 CI] {run만 CI} (t CI) | 문서 CSV mean lo hi | run별')
PAIRS = [(a, 'B1') for a in ('P1','P1w','P2_1.5','P3','P4','P4c','P5','SEP','UNB','SHUF','SHUFw','JTAP','ORA_R','ORA_G')]+[('B1','B0'),('P1','B0'),('SEP','B0'),('UNB','B0'),('P1s','B0'),('SEPs','B0'),('UNBs','B0'),('P1w','B0'),('P1w','UNB'),('P1','UNB1'),('P1','SHUF'),('P1w','SHUFw'),('P1','SEP'),('P1w','SEP'),('P1w','P1'),('UNB1','UNB'),('SHUF','UNB1'),('SHUFw','UNB')]
for m in (2.3, 1.8, 0.0):
    for a, c in PAIRS:
        for gn, rs in G.items():
            if m != 2.3 and gn not in ('all8', 'test6'): continue
            if m != 2.3 and (a, c) not in [('P1','B1'),('SEP','B1'),('UNB','B1'),('P1','B0'),('P1','SHUF')]: continue
            pt, mean, ci, ro, tci = grp(m, a, c, rs, 2000 if m != 2.3 else 4000); q = DG[(DG.m == m) & (DG.group == gname[gn]) & (DG.block_s == 30) & (DG.arm == a) & (DG.ref == c)]
            doc = f'{q.mean_d_rmse.iloc[0]:+.2f} {q.lo.iloc[0]:+.2f} {q.hi.iloc[0]:+.2f}' if len(q) else 'n/a'
            print(f'm{m} {a}-{c} {gn}: {mean:+.2f} [{ci[0]:+.2f},{ci[1]:+.2f}] {{{ro[0]:+.2f},{ro[1]:+.2f}}} ({tci[0]:+.2f},{tci[1]:+.2f}) | {doc} | '+' '.join(f'{v:+.1f}' for v in pt))
# B1 발산: seed별
print('\n== B1/B0/P1 seed별 RMSE 범위, m=2.3')
for r in RUNS:
    for a in ('B0', 'B1', 'P1'):
        h = get(2.3, r, a)[1]; s = np.sqrt((h**2).mean(0)); print(r, a, f'pooled {np.sqrt((h**2).mean()):.2f} seedmed {np.median(s):.2f} min {s.min():.2f} max {s.max():.2f} bias {h.mean():+.2f} max|e| {np.abs(h).max():.1f}')
# m 의존
print('\n== m 의존: 같은 seed·시각의 헤딩 오차 차이(2.3 대 1.8 / 2.3 대 0), deg')
for a in ('B0', 'B1', 'P1', 'SEP', 'UNB', 'P1s'):
    for r in RUNS:
        t, h = get(2.3, r, a); o = []
        for m2 in (1.8, 0.0):
            d = get(m2, r, a)[1]-h; ad = np.abs(d); i = np.unravel_index(ad.argmax(), ad.shape); T_ = t[-1]-t[0]; third = [np.sqrt((d[(t-t[0] >= T_*k/3) & (t-t[0] <= T_*(k+1)/3)]**2).mean()) for k in range(3)]
            o.append(f'm{m2}: max {ad.max():.2f} @t={t[i[0]]-t[0]:.0f}/{T_:.0f}s seed{i[1]} rms {np.sqrt((d**2).mean()):.2f} mean {d.mean():+.2f} 3등분rms {third[0]:.2f}/{third[1]:.2f}/{third[2]:.2f} dRMSE {rm(m2, r, a)-rm(2.3, r, a):+.2f}')
        print(a, r, ' | '.join(o))
