"""독립 점검: (1) Mb 를 numpy 원 구현으로 Zigzag 한 주행 전체 재실행해 CSV 와 대조 (2) 판정 표를 seeds_f2.csv 에서 다른 코드로 재계산 (3) 저장된 시점별 오차에서 L 재계산."""
import csv, statistics as st, random
from collections import defaultdict
from common import *
bad = 0; D = pd.read_csv(OUT/'seeds_f2.csv')
if 'fast' not in sys.argv:
    S = observations('Zigzag')[0]; o = run('Zigzag', 'H2', stream('Zigzag', S[:, 8], S[:, 0], 'N2'), Direct().model(-20)); q = D[D.route.eq('Zigzag') & D.model.eq('Mb') & D.noise.eq('N2') & D.tag.eq(-20)].L.values; e = np.abs(o['rmse']-q).max(); bad += e > 1e-7; print('Mb numpy 전체 주행 vs CSV, L 최대차', e)
G = defaultdict(dict); Q = defaultdict(list); Z = defaultdict(list)
for r in csv.DictReader(open(OUT/'seeds_f2.csv', encoding='utf-8')):
    k = (r['route'], r['model'], r['noise'], float(r['tag']))
    if r['arm'] == 'H2' and r['model'] != 'M0': G[k][r['seed']] = float(r['L']); Q[k].append(float(r['pos_p95'])); Z[k].append(float(r['out2sig']))
R = pd.read_csv(OUT/'verdict_by_route.csv').set_index(['route', 'model', 'noise', 'tag']); rnd = random.Random(7); diff = 0; vals = defaultdict(list)
for k, h in G.items():
    if k[3] == 0: continue
    z = k[:3]+(0.,); d = [G[z][s]-h[s] for s in h]; assert len(d) == 20; b = sorted(st.median(rnd.choices(d, k=20)) for _ in range(4000)); lo, hi = b[100], b[3899]; Dg = st.median(G[z].values())-st.median(h.values())
    v = ('개선' if st.median(Q[k]) <= 1.1*st.median(Q[z]) and 100*(st.mean(Z[k])-st.mean(Z[z])) <= 5 else '구별 안 됨(보조 악화)') if Dg >= .5 and lo > 0 else '손실' if Dg <= -.5 and hi < 0 else '구별 안 됨'
    diff += v != R.loc[k].verdict; assert abs(Dg-R.loc[k].D) < 1e-5; vals[k[3], k[1], k[2]].append(v)
O = pd.read_csv(OUT/'verdict_overall.csv', header=[0, 1], index_col=0); d2 = sum(('경로 의존' if '손실' in v else '유지 권고' if '개선' in v else '근거 없음') != O.loc[k[0], (k[1], k[2])] for k, v in vals.items())
print('경로별 판정', len(G)-12, '개 중 불일치', diff, '| 종합', len(vals), '개 중 불일치', d2); m = 0
for f in CACHE.glob('e_*_H2_M[ab]_*.npz'):
    _, r, _, a, n, t = f.stem.split('_'); o = np.load(f); m = max(m, np.abs(np.sqrt((o['h'].astype(float)**2).mean(0))-D[D.route.eq(r) & D.arm.eq('H2') & D.model.eq(a) & D.noise.eq(n) & D.tag.eq(float(t))].L.values).max())
print('저장 오차에서 L 재계산 최대차', m); bad += diff+d2+(m > 1e-5); print('실패', bad); sys.exit(int(bad))
