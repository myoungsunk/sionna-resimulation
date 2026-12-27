"""Stage 3 판정: 원본 analyze.py 의 summ/compare/overall 을 그대로 쓴다. 이전 N1 결과 + 새 N2."""
from kern import *; import analyze as A
O = OUTD; n = pd.read_csv(O/'s3_f2.csv.gz'); assert n.error.isna().all() and (n.nonfinite == 0).all() and len(n) == 312*20; n['arm'] = 'H2'; old = pd.read_csv(OUT/'seeds_f2.csv'); old = old[old.arm.eq('H2') & old.model.isin(['Ma', 'Mb'])]
k = n[(n.noise == 'N1') & (n['var'] == 'C6')].merge(old[old.noise == 'N1'], on=['route', 'model', 'tag', 'seed'], suffixes=('', '_o')); print('N1 재현 최대차', len(k), np.abs(k.L-k.L_o).max())
R = []; Sx = []
for src, d in (('old', old), ('new|C6', n[n['var'] == 'C6']), ('new|refit', n[n['var'] == 'refit'])): S = A.summ(d); c = A.compare(d, S); c.insert(0, 'src', src); R.append(c); S.insert(0, 'src', src); Sx.append(S)
R = pd.concat(R); S = pd.concat(Sx); R.to_csv(O/'s3_verdict_by_route.csv', index=False, float_format='%.6g'); S.to_csv(O/'s3_summary.csv', index=False, float_format='%.6g')
ov = R.groupby(['src', 'tag', 'model', 'noise'], sort=False).verdict.agg(A.overall).unstack(['model', 'noise']); ov.to_csv(O/'s3_verdict_overall.csv'); print(ov.to_string())
def allv(q, ks): return ['유지 권고' if (v == '유지 권고').all() else '손실 경로 있음(전부)' if (v == '경로 의존').all() else '갈림' for v in (q[ks].values[i] for i in range(len(q)))]
for s in ('old', 'new|C6', 'new|refit'): q = ov.loc[s]; print(s, '네 조합 모두 유지 권고:', [t for t in q.index if (q.loc[t] == '유지 권고').all()])
print(S[S.tag == 0].pivot_table(index=['src', 'model', 'noise'], columns='route', values='L').round(2).to_string()); R['c'] = R.apply(lambda x: f'{x.L3:.2f} {x.D:+.2f}{ {"개선": "↑", "손실": "↓", "구별 안 됨": "·"}.get(x.verdict, "△")}', axis=1)
print(R[R.noise == 'N2'].pivot(index='tag', columns=['src', 'model', 'route'], values='c').loc[TAGS[1:]].T.to_string()); print(R[R.src.str.startswith('new|refit') & (R.noise == 'N1')].pivot(index='tag', columns=['model', 'route'], values='c').loc[TAGS[1:]].T.to_string())
print(n[n.noise == 'N2'].groupby(['model', 'tag', 'route']).res_rms.first().unstack('route').round(3).to_string()); print(pd.read_csv(O/'s3_variance.csv').round(3).to_string())
