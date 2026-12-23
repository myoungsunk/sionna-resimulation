"""레인 M 결과와 대조: 직접파 유무, 초과거리, 해시 목록, 앵커 좌표, 후보 C2 와 경로 C2 의 구분."""
import json
from est import *
P = pd.read_csv(V/'stage5/rt/ALL_POSES.csv'); RT = V/'stage5/rt/out'
for i, c in enumerate(AN):
    f = np.load(S5/f'cache/pw_{c}.npz'); q = pd.read_csv(RT/f'positions_{c}.csv.gz'); assert set(q.anchor_id) == {c} and len(q) == 8830; q = q.set_index('position_idx').loc[P.position_idx]; assert (f['run'] == P.run.values).all() and np.array_equal(f['t'], P.t_mono_s.values) and (q.run.values == P.run.values).all()
    assert (q.direct.values == f['los']).all(), c; e = np.abs(q.first_minus_geom_m.values-f['excess']).max(); assert e < 2e-6, (c, e); a, b = ({l.split()[1]: l.split()[0] for l in (RT/f'{c}_{k}_SHA256SUMS').read_text().splitlines()} for k in ('LOCAL', 'SERVER')); assert a == b and len(a) == 8830
    m = json.loads((RT/f'{c}_RUN_MANIFEST.json').read_text()); assert np.allclose(m['anchor_xyz_m'][:2], SITES.loc[c], atol=1e-12) and np.isfinite(f['LPp']).all() and (f['LPp'] > 0).all() and (f['LPm'] > 0).all()
    u = P.drop_duplicates('position_idx').index; print(c, '직접파 없음 위치', int((~f['los'][u]).sum()), f'{(~f["los"][u]).mean():.3f}', '초과거리 대조 최대차', f'{e:.1e}', '가린 자세 초과거리 중앙/최대', *(np.round([np.median(f['excess'][~f['los']]), f['excess'].max()], 3) if (~f['los']).any() else ('-', '-')))
X.init(); a = AN.index('C4')
for r in ROUTES:
    q = shift(r, a); p = cpower(r, a, 0); f4 = np.load(S5/'cache/pw_C4.npz'); kk = f4['run'] == RUN[r]; n = ~f4['los'][kk][np.abs(f4['t'][kk][None]-q.t.values[:, None]).argmin(1)]; ev = (q.txn % 2 == 0).values; E_, M_ = [], []
    for s in range(10): sv, g = observe(r, s, a, 0); E_.append((g-q.L.values)); M_.append(np.isnan(sv))
    E_, M_ = np.array(E_), np.array(M_); print('C4', r, '가린 슬롯', round(n.mean(), 3), '거리오차 평균 가림/가시', np.nanmean(E_[:, n]).round(3), np.nanmean(E_[:, ~n]).round(3), 's 누락률', M_[:, n].mean().round(3), M_[:, ~n].mean().round(3), '전력 중앙 dB', np.median(np.maximum(p[0], p[1])[n]).round(1), np.median(np.maximum(p[0], p[1])[~n]).round(1)); h = W['mb'].model(0)(q.x.values-OFF[a, 0], q.y.values-OFF[a, 1], q.yaw.values)[0]; v = X.sfun(p[0], p[1]); print('   Mb 대 RT s RMS 가림/가시', np.sqrt(np.mean((h-v)[n]**2)).round(3), np.sqrt(np.mean((h-v)[~n]**2)).round(3))
print('PASS')
