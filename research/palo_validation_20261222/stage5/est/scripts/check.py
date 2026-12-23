"""입력과 식 점검. 다중 앵커의 필터 성능은 여기서 보지 않는다."""
from est import *; from est import _slots, _power
X.init(); f = {a: np.load(S5/f'cache/pw_{a}.npz') for a in AN}; c = f['C0']
for r, p in (('Loop', 'loop'), ('B', 'bz'), ('Zigzag', 'bz')):
    old = _power(r, 0); new = cpower(r, 0, 0); print(r, 'C0 대 기존 trace 전력 차 dB 최대/중앙', [(round(float(np.abs(old[i]-new[i]).max()), 6), round(float(np.median(np.abs(old[i]-new[i]))), 6)) for i in (0, 1)], 's 차 중앙', np.median(np.abs(X.sfun(*old[:2])-X.sfun(*new[:2]))))
    if r == 'Loop': assert max(np.abs(old[i]-new[i]).max() for i in (0, 1)) < 1e-9; assert np.array_equal(_power(r, 22.5)[0], cpower(r, 0, 22.5)[0]) or np.abs(_power(r, 22.5)[0]-cpower(r, 0, 22.5)[0]).max() < 1e-9
o = X.observe('Loop', 0, 'a', 0, True, 0); s, g = observe('Loop', 0, 0, 0); assert np.allclose(s, o.s, rtol=0, atol=1e-12, equal_nan=True) and np.allclose(g, o.range_m, rtol=0, atol=1e-12, equal_nan=True); print('C0 합성 관측 = 레인 E (Loop, 벌 0)')
T = []
for a in range(8):
    for r in ROUTES:
        q = shift(r, a); los = f[AN[a]]['los'][f[AN[a]]['run'] == RUN[r]]; row = dict(anchor=AN[a], route=r, los=los.mean(), rho_max=q.rho.max(), exc_max=cpower(r, a, 0)[4].max())
        for g in (0, 22.5):
            pa, pb, tap0, _, _ = cpower(r, a, g); h = W['mb'].model(g)(q.x.values-OFF[a, 0], q.y.values-OFF[a, 1], q.yaw.values)[0]; e = cpower(r, a, g)[4]; k = (e == 0) & ~tap0; v = X.sfun(pa, pb); row[f'corr_{g}'] = np.corrcoef(h[k], v[k])[0, 1]; row[f'rms_{g}'] = np.sqrt(np.mean((h-v)[k]**2)); row[f'tap0_{g}'] = tap0.mean()
        z = [observe(r, 0, a, 0) for _ in (0,)][0]; ev = (q.txn % 2 == 0).values; row.update(P_med=np.median(np.maximum(*cpower(r, a, 0)[:2])), s_miss=np.isnan(z[0]).mean(), r_miss=np.isnan(z[1][ev]).mean(), r_err=np.nanmean(z[1]-q.L), r_sd=np.nanstd(z[1]-q.L)); T.append(row)
T = pd.DataFrame(T); T.to_csv(S5/'out/anchor_input_check.csv', index=False, float_format='%.5g'); print(T.round(3).to_string()); assert (T[['corr_0', 'corr_22.5']] > .5).all().all()
# 잡음 없는 거리: 위치해와 다중 거리 필터가 참값을 찾는가
r = 'Zigzag'; q = _slots(r); pl = [0, 3, 4, 6]; RG = np.stack([np.where(q.txn % 2 == 0, M4.hr(q.x-OFF[a, 0], q.y-OFF[a, 1])[0], np.nan) for a in pl], 1); d = (q.t.values, q.txn.values, 0*RG*np.nan, RG)
for both in (True, False):
    o = tri(r, d, pl, 4, both); D = score(r, o, ekf.SEEDS); print('T4 무잡음 P95 m', D.p95.max(), '간격', np.diff(o['t']).mean()); assert D.p95.max() < 1e-6
    for k in (2, 3, 4): D = score(r, ekf_multi(r, d, pl, k, None, both), ekf.SEEDS); print('R', k, '(ii)' if both else '(i)', '무잡음 P95 m', D.p95.median(), 'RMSE deg', D.L.median())
for a in range(8):
    pl = [a]; h = W['mb'].model(22.5)(q.x.values-OFF[a, 0], q.y.values-OFF[a, 1], q.yaw.values)[0]; D = score(r, ekf_multi(r, (d[0], d[1], h[:, None], np.where(q.txn % 2 == 0, M4.hr(q.x-OFF[a, 0], q.y-OFF[a, 1])[0], np.nan)[:, None]), pl, 1, W['mb'].model(22.5)), ekf.SEEDS); print(AN[a], 'H3 무잡음 P95 m', round(D.p95.median(), 3), 'RMSE deg', round(D.L.median(), 3))
print('PASS')
