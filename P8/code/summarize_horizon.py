"""P8 지평 요약. 저장소 루트에서: python -B summarize_horizon.py. 입력 results/horizon*.csv.gz, 출력 results/horizon_summary.csv. 구간은 (run, 30초 블록) 재표집 4000회(블록 합산 비율)."""
import pandas as pd, numpy as np
R = 'research/pol_heading_causal_20261221/P8/results/'
h = pd.read_csv(R+'horizon.csv.gz'); e = pd.read_csv(R+'horizon_end.csv.gz'); rng = np.random.default_rng(20261221)
def ci(df, col):
    g = df.groupby(['run', 'blk'])[col].agg(['sum', 'count']).to_numpy(); g = g[g[:, 1] > 0]; i = rng.integers(0, len(g), (4000, len(g))); v = g[i].sum(1); v = v[:, 0]/v[:, 1]; return g[:, 0].sum()/g[:, 1].sum(), *np.quantile(v, [.025, .975])
for x in (h, e): x['blk'] = ((x.t-x.groupby('run').t.transform('min'))//30).astype(int)
rows = []
for a in ('P1', 'P1w', 'UNB'):
    for c in ['dE_0', 'dE_1', 'dE_3', 'dE_5', 'dE_10']:
        x = h[h.arm == a].dropna(subset=[c]); m, l, u = ci(x, c); rows.append(dict(arm=a, h=c, n=len(x), mean=m, lo=l, hi=u, frac_worse=(x[c] > 0).mean()))
    x = e[e.arm == a]; m, l, u = ci(x, 'dE_end'); rows.append(dict(arm=a, h='end', n=len(x), mean=m, lo=l, hi=u, frac_worse=(x.dE_end > 0).mean()))
    for big in (False, True):   # es는 실측 잔차다. UNB에는 그 관측의 잔차가 아니므로 UNB 행은 해석하지 않는다
        x = h[(h.arm == a) & ((h.es.abs() >= .2) == big)]
        for c in ['dE_0', 'dE_10']:
            y = x.dropna(subset=[c]); m, l, u = ci(y, c); rows.append(dict(arm=a, h=c+(' |es|>=.2' if big else ' |es|<.2'), n=len(y), mean=m, lo=l, hi=u, frac_worse=(y[c] > 0).mean()))
    x = h[h.arm == a].dropna(subset=['dE_0', 'dE_10']); rows.append(dict(arm=a, h='persist: dE10 sign == dE0 sign', n=len(x), mean=(np.sign(x.dE_0) == np.sign(x.dE_10)).mean()))
    rows.append(dict(arm=a, h='corr(dE0,dE10)', n=len(x), mean=np.corrcoef(x.dE_0, x.dE_10)[0, 1]))
pd.DataFrame(rows).to_csv(R+'horizon_summary.csv', index=False)
