"""서버 결과를 로컬에서 몇 개 다시 계산해 비교한다."""
from run import *; X.init(); d = pd.read_csv(S5/'out/final_seeds.csv.gz'); m = 0
for t in (('H3', '-', (2, 3, 5), False, 'Zigzag', 3), ('H2', '-', (3, 6), True, 'Zigzag', 1), ('R3', 'i', (1, 3, 4, 6), False, 'Loop', 0), ('R4', 'ii', (4, 5, 6, 7), False, 'B', 7), ('T3', 'ii', (1, 2, 4, 5), False, 'B', 2), ('H1', '-', (1, 2, 4), True, 'Zigzag', 4)):
    a, *_ = one(t+(ekf.SEEDS, True)); q = d[(d.meth == t[0]) & (d.cond == t[1]) & (d.pl == nm(t[2])) & (d.oracle == t[3]) & (d.route == t[4]) & (d.set == t[5])]; print(t, len(q), end=' ')
    if not len(q): print('최종 후보 아님'); continue
    c = [k for k in a if k[:2] in ('f_', 'o_') or k in ('p95', 'L')]; e = np.nanmax(np.abs(a[c].values.astype(float)-q[c].values)); print('최대차', e); m = max(m, e)
print('PASS' if m < 1e-3 else 'FAIL', m)
