"""사후 분석(결과를 본 뒤 추가). 표시와 주 표는 바꾸지 않는다."""
import pandas as pd, numpy as np, json
from pathlib import Path
V = Path(__file__).resolve().parents[3]; O = V/'stage5/est/out'; S = pd.read_csv(O/'sweep_by_placement.csv'); SR = pd.read_csv(O/'sweep_by_route.csv'); F = pd.read_csv(O/'final_by_placement.csv'); f = 'f_0.3_5'
P = S[S.cond.isin(['-', 'i'])].pivot(index=['N', 'pl'], columns='meth', values=f); print('1. 같은 배치에서 실패율 차의 중앙값과 이긴 배치 수(훑기)')
for a, b in (('H2', 'H1'), ('H3', 'H1'), ('H3', 'H2'), ('R2', 'H1'), ('R3', 'H1'), ('R2', 'H2'), ('R2', 'H3')):
    d = (P[a]-P[b]).dropna(); print(f'{a}-{b}', {n: (round(v.median(), 3), f'{(v < 0).sum()}/{len(v)}') for n, v in d.groupby('N')})
print('같은 배치 헤딩 RMSE 차 중앙'); L = S[S.cond.isin(['-', 'i'])].pivot(index=['N', 'pl'], columns='meth', values='L')
for a, b in (('H2', 'H1'), ('H3', 'H1')): print(f'{a}-{b}', (L[a]-L[b]).groupby('N').median().round(2).to_dict())
print('2. 단일 앵커(훑기) 실패율, 경로별'); print(SR[(SR.N == 1)].pivot(index='pl', columns=['meth', 'route'], values=f).round(2).to_string()); print('단일 앵커 헤딩 RMSE'); print(SR[(SR.N == 1)].pivot(index='pl', columns=['meth', 'route'], values='L').round(1).to_string())
R = pd.read_csv(V/'stage4/explore/out/arms_per_set.csv'); print('실측 입력, C0 한 대'); print(R[R.resid == 'real'][['route', 'arm', 'model', 'L', 'fail']].round(3).to_string())
print('3. C4 를 뺀 배치만의 최저 실패율(훑기) / 전체'); Q = S.assign(c4=S.pl.str.contains('C4')); print(pd.concat([Q[~Q.c4].groupby(['meth', 'cond', 'N'])[f].min().rename('C4 없음'), Q.groupby(['meth', 'cond', 'N'])[f].min().rename('전체')], axis=1).round(3).to_string())
nm = [f'f_{p}_{h}' for p in (.2, .3, .5) for h in (3, 5, 10)]; X = Q[~Q.c4]; print('C4 없는 배치의 최소 N(훑기)'); print(pd.DataFrame({c: X[X[c] <= .05].groupby(['meth', 'cond']).N.min() for c in nm}).to_string())
print('4. 훑기 1등의 재실행 변화(낙관 정도)'); a = pd.read_csv(O/'finalists.csv').merge(F[~F.oracle], on=['meth', 'cond', 'pl', 'N']); a['d'] = a[f]-a.f; print(a.groupby('meth').d.agg(['median', 'min', 'max']).round(3).to_string())
print('5. 5% 경계 근처(재실행 0.04-0.06)'); m = F[~F.oracle].melt(id_vars=['meth', 'cond', 'N', 'pl'], value_vars=nm); print(m[m.value.between(.04, .06)].round(4).to_string())
D = pd.read_csv(O/'final_seeds.csv.gz'); w = D[(~D.oracle)].groupby(['meth', 'cond', 'pl', 'route', 'set'])[nm].mean().groupby(['meth', 'cond', 'pl', 'set']).mean(); print('   벌 사이 표준오차', (w.std()/np.sqrt(10)).round(4).to_dict() if False else ''); se = (w.groupby(['meth', 'cond', 'pl']).std()/np.sqrt(10)).reset_index(); print(m[m.value.between(.04, .06)].merge(se.melt(id_vars=['meth', 'cond', 'pl'], value_vars=nm, value_name='se'), on=['meth', 'cond', 'pl', 'variable']).round(4).to_string())
print('6. certify FAIL 층'); B = pd.read_csv(O/'best.csv')
for k in ('pose', 'position'):
    q = pd.read_csv(O/f'certify_{k}/result/strata_audit.csv'); q = q[q.status == 'FAIL'].merge(B[['layout', 'meth', 'cond', 'N', 'pl']], on='layout'); o = pd.read_csv(O/f'certify_{k}/outcomes.csv').rename(columns=dict(max_position_m='p', max_heading_deg='h', max_age_s='a')); o = o.merge(q[['layout', 'cell', 'heading', 'meth', 'cond']], on=['layout', 'cell', 'heading']); o['bad_pos'] = o.p > .3; o['bad_head'] = o.h > 5; o['bad_age'] = o.a > 1; print(k, 'K tail', json.loads((O/f'certify_{k}/result/audit.json').read_text())['minimum_n_zero_failures']); print(o.groupby(['meth', 'cond', 'layout'])[['bad_pos', 'bad_head', 'bad_age']].mean().round(2).join(q.groupby(['meth', 'cond', 'layout']).agg(strata=('k', 'size'), k=('k', 'sum'), n=('n', 'sum'))).to_string())
