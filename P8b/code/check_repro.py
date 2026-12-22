"""점검: PRIMARY 병합 규칙 = stations_22, P8 로더로 만든 C2 입력과 Loop 경로가 표 I을 재현하는지."""
import time, numpy as np, pandas as pd
import awpl as A
st = A.stations('PRIMARY'); ref = pd.read_csv(A.C6/'calibration/stations_22.csv', float_precision='round_trip')
print('PRIMARY merge vs stations_22 max', np.abs(st[['dx','dy','c0','a','b']].to_numpy()-ref[['dx','dy','c0','a','b']].to_numpy()).max(), 'CURRENT n', len(A.stations('CURRENT')))
for run_, ref6 in (('C2', (6.506, 5.333, 2.032)), ('Loop', (12.671, 40.35, 5.361))):
    for arm, v in zip(('H0', 'H1', 'H2'), ref6):
        t = time.time(); r = A.run('chk', run_, None, arm); print(run_, arm, 'median seed RMSE %.4f (표 I 재생 %.3f)' % (np.median(r['seed_rmse']), v), 'n', len(r['t']), '%.0fs' % (time.time()-t))
