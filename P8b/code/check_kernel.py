"""C6 커널 H0, H1(P8 거리 흉내), R1(P1 흉내)과 P8 B0, B1, P1 대조(같은 구간, 같은 m). 거래 행 단위 헤딩 오차."""
import sys, numpy as np
import awpl as A
R1 = dict(obs='L3', svar='stepP1', rvar='P8', sdata='CURRENT', win='p8')
runs = sys.argv[1:] or ['A1_R19B']
for r in runs:
    for arm, p8 in (('H0', 'B0'), ('H1', 'B1'), ('H2', 'P1')):
        z = A.run('k', r, 2.3, arm, **R1); q = np.load(A.cm.D/f'P8/runs/main/2.3/{r}__{p8}.npz')
        same_t = len(z['t']) == len(q['t']) and np.allclose(z['t'], q['t'])
        d = np.abs(z['h']-q['head'].astype(float)).max() if same_t else np.nan
        f = lambda h: np.sqrt((h.astype(float)**2).mean())
        print(r, arm, p8, 'rows', len(z['t']), len(q['t']), 'same_t', same_t, 'max|dh| %.2e' % d, 'pooled RMSE C6 %.3f P8 %.3f' % (f(z['h']), f(q['head'])), flush=True)
