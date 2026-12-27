"""F1 래퍼 검사 + 시각 대응 + 모델 점검."""
from common import *
import time
bad = 0
def chk(n, v, ok):
    global bad; bad += not ok; print(f'{n}: {v}', 'PASS' if ok else 'FAIL', flush=True)
C = []; O = {}
for r in ROUTES:
    s, sd, c = observations(r); O[r] = s, sd, c; C.append(c); u = c[c.in_window]; need = u[u.s_meas_finite]
    print(r, 'X 행', len(c), '창 안', len(u), '측정 s 유한', len(need), 'RT 대응', int(need.rt.sum()), 'RT 없음', int((~need.rt).sum()), '측정 s NaN', int((~u.s_meas_finite).sum()), '| 그 중 RT 있음', int((~u.s_meas_finite & u.rt).sum()), '| 자세차 최대 m/deg', need.dpos[need.rt].max(), need.dyaw[need.rt].abs().max(), 'dt max', need.dt[need.rt].max())
pd.concat(C).to_csv(OUT/'epoch_match.csv', index=False)
for r in ROUTES:   # 래퍼가 원본과 같은가 + 등식
    f = np.load(CACHE/f'f0_{r}_H2.npz'); a = run(r, 'H2'); chk(f'{r} 무변경 래퍼 = 원본 H2 (bit)', np.abs(a['h']-f['h']).max(), np.array_equal(a['h'], f['h']))
    s = stream(r, O[r][0][:, 0], O[r][0][:, 0], 'N2'); b = run(r, 'H2', s, station(M4, 0)); k = np.isfinite(inputs(r)['X'][:, 1]) & np.isin(inputs(r)['X'][:, 0], b['t']); print('   필터가 처리한 시점', len(b['t']), '그 중 측정 s 유한', k.sum(), 'RT 없는 갱신', int((~np.isfinite(s[k])).sum()), '| 창 안이지만 마지막 오도메트리 뒤라 처리되지 않은 시점', int(O[r][2].in_window.sum()-len(b['t'])))
    chk(f'{r} N2, 0도, M0 = F0 H2, seed별 RMSE 최대차 deg', np.abs(b['rmse']-f['rmse']).max(), np.abs(b['rmse']-f['rmse']).max() <= 1e-9 and np.isfinite(s[k]).all()); print('   시점별 최대차', np.abs(wrapd(b['h']-f['h'])).max())
q = pd.read_csv(B/'inputs/station_pose_vs_rt.csv'); m = merged(q, 's_PRIMARY'); chk('병합 규칙으로 M4 재현, 계수 최대차', d := max(np.abs(getattr(m, k)-getattr(M4, k)).max() for k in ('C0', 'A', 'B')), d < 1e-12)
MA = ma(); pd.DataFrame(dict(dx=MA.dx, c0=MA.C0, a=MA.A, b=MA.B)).to_csv(OUT/'ma_stations22.csv', index=False)
D = Direct(); Df = Direct(True)
for r in ROUTES:
    s, sd, c = O[r]; k = np.flatnonzero(c.in_window & c.s_meas_finite & c.rt)[::7]; x, y, psi = (v[k] for v in truth(r, c.t.values)); row = []
    for g, tag in enumerate(TAGS):
        h, i, _ = D.h(x, y, psi+np.deg2rad(tag)); e = h-sd[k, g]; row.append((np.sqrt(np.mean(e**2)), np.percentile(np.abs(e), 99), np.abs(e).max()))
        if g in (0, 9): h2, i2, _ = Df.h(x[:200], y[:200], psi[:200]+np.deg2rad(tag)); assert np.array_equal(i[:200], i2) and np.abs(h[:200]-h2).max() < 1e-9, '탭 범위'
    print(r, 'Mb 값 vs RT 직접파 첫 경로 (rms, p99, max) 각도별'); print(np.array2string(np.array(row), precision=2)); chk(f'{r} Mb = RT 직접파, 최대 rms', v := max(a[0] for a in row), v < 2e-3)
    x, y, psi = x[:20], y[:20], psi[:20]; f = D.model(-22.5); t0 = time.time(); [f(x, y, psi) for _ in range(20)]; print('   Mb 호출 ms', (time.time()-t0)/20*1e3)
    for nm, mod in (('Ma', lambda g: station(MA, g)), ('Mb', lambda g: D.model(g))):
        z = [np.sqrt(np.nanmean((s[k, g]-mod(t)(*(v[k] for v in truth(r, c.t.values)))[0])**2)) for g, t in enumerate(TAGS)]; print('  ', nm, 's_RT-모델 RMS', np.round(z, 3))
print('실패', bad); sys.exit(bad)
