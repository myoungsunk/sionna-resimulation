"""재현 검사: N=1, 기존 앵커에서 원본 필터(common.run)와 비교. 실측 입력 세 경로 x H1, H2(M4), H2(Mb)와 합성 한 벌."""
from est import *; import time
X.init(); bad = 0
def raw(r): z = inputs(r); return z['X'][:, 0], z['txn'], z['X'][:, 1:2], z['X'][:, 2:3]
for r in ('Zigzag', 'B', 'Loop'):
    for nm, arm, f in (('H1', 'H1', None), ('H2 M4', 'H2', station(M4, 0)), ('H2 Mb', 'H2', W['mb'].model(0))):
        t = time.time(); o = run(r, arm, None, f); t1 = time.time(); m = ekf_multi(r, raw(r), [0], 1, f); t2 = time.time(); n = min(len(m['t']), len(o['t'])); dh = np.abs(wrapd(np.rad2deg(m['S'][:n, :, 2]-o['St'][:n, :, 2]))).max(); dx = np.abs(m['S'][:n, :, :2]-o['St'][:n, :, :2]).max(); L = np.sqrt((wrapd(np.rad2deg(m['S'][:, :, 2]-truth(r, m['t'])[2][:, None]))**2).mean(0)); e = len(m['t']) == len(o['t']) and dh <= 1e-9 and dx <= 1e-9; bad += not e
        print(r, nm, '시점', len(m['t']), len(o['t']), 'RMSE 중앙', round(np.median(o['rmse']), 4), round(np.median(L), 4), '최대차 헤딩 deg', dh, '위치 m', dx, 'PASS' if e else 'FAIL', f'{t1-t:.0f}s {t2-t1:.0f}s', flush=True)
r = 'Zigzag'; o_ = X.observe(r, 0, 'a', 0, True, 0); d = (o_.t.values, o_.txn.values, o_.s.values[:, None], o_.range_m.values[:, None]); b0 = inputs(r); C._inp[r] = {**b0, 'X': xrows(o_), 'txn': o_.txn.values}; o = run(r, 'H2', None, W['mb'].model(0)); C._inp[r] = b0; m = ekf_multi(r, d, [0], 1, W['mb'].model(0)); q = np.abs(m['S']-o['St']).max(); print('합성 한 벌 Zigzag H2 Mb 최대차', q, 'PASS' if q <= 1e-9 else 'FAIL'); bad += q > 1e-9
print('재현 검사', 'FAIL' if bad else 'PASS'); sys.exit(bad > 0)
