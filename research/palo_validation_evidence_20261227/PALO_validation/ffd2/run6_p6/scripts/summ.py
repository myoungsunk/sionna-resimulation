"""네 조건의 RMSE·평균 잔차와 새 것 - 기존의 30초 블록 구간. -> out/summary.csv"""
from pathlib import Path
import numpy as np, pandas as pd
R = Path(__file__).resolve().parents[1]; d = pd.read_csv(R/'out/p6_four.csv'); BAD = ['A2_R19B', 'C2S_R20', 'S2_R18']; CO = ['old_orig', 'new_orig', 'old_fix', 'new_fix']; RUN = list(d.run.unique()); L = []
d['blk'] = d.run+'_'+(((d.t-d.groupby('run').t.transform('min'))//30).astype(int)).astype(str); Z = {'전체': d.dx.notna(), 'dx<-2': d.dx < -2, '-2~2': d.dx.between(-2, 2), 'dx>2': d.dx > 2}; assert sum(z.sum() for k, z in Z.items() if k != '전체') == 9525
S = {'전체 8개 주행': d.run.notna(), '동기 실패 3개 제외': ~d.run.isin(BAD), **{r: d.run == r for r in RUN}, 'B+C2': d.run.isin(['B', 'C2'])}
def boot(e, k):
    b = pd.DataFrame(e**2).assign(n=1.).groupby(k.values).sum().values; g = np.random.default_rng(20261223).integers(0, len(b), (2000, len(b))); x = b[g].sum(1); r = np.sqrt(x[:, :4]/x[:, 4:]); return [v for a, c in ((1, 0), (3, 2)) for v in np.percentile(r[:, a]-r[:, c], [2.5, 97.5])]
for model, suf in (('직접파', ''), ('직접파, 앵커 5.3586·0.0156', '_v4'), ('직접파, 다중경로와 같은 시점', ''), ('다중경로 포함', '_mp')):
    for s, m in S.items():
        if '다중경로' in model and s not in ('B', 'C2', 'B+C2'): continue
        for z, w in Z.items():
            q = d[m & w & (d.new_fix_mp.notna() if '다중경로' in model else True)]
            if not len(q): continue
            e = q.s6.values[:, None]-q[[c+suf for c in CO]].values; assert np.isfinite(e).all(); r = np.sqrt((e**2).mean(0)); b = boot(e, q.blk)
            L.append(dict(model=model, subset=s, zone=z, n=len(q), blocks=q.blk.nunique(), **{f'rmse_{c}': v for c, v in zip(CO, r)}, **{f'mean_{c}': v for c, v in zip(CO, e.mean(0))}, d_orig=r[1]-r[0], d_orig_lo=b[0], d_orig_hi=b[1], d_fix=r[3]-r[2], d_fix_lo=b[2], d_fix_hi=b[3]))
L = pd.DataFrame(L); L.to_csv(R/'out/summary.csv', index=False, float_format='%.6g'); pd.set_option('display.width', 250); print(L.drop(columns='blocks').round(3).to_string())
q = L[(L.model == '직접파')]
for s in ('전체 8개 주행', '동기 실패 3개 제외'):
    v = q[q.subset == s].set_index('zone').d_fix; k = int((v.drop('전체') < 0).sum()); print(s, v.round(4).to_dict(), '->', '바로잡은 설정에서도 새 FFD가 낫다' if v['전체'] < 0 and k >= 2 else '먼 구간에 한정된 개선' if v['전체'] < 0 and k == 1 else '낫다고 할 수 없음')
