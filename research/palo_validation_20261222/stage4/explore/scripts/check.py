"""관측 점검: 짝맞춤, 잔차 가정의 정의, 새 장의 통계, 영점 오차 전력."""
from explore import *
W.update(pickle.loads((E/'cache/prep.pkl').read_bytes())); W['ma'] = ma(); rows = []
for r in ROUTES:
    print(ports_ok(r)); f = W['field'][r]; q = slots(r); z = q.z.values; rs = q.s.notna().values
    a, b, c = (observe(r, 0, k, 0, True, 0) for k in 'abc'); assert b.equals(c) and not a.equals(b) and b.equals(observe(r, 0, 'b', 0, True, 0))
    x = observe(r, 0, 'b', 0, True, 45); y = observe(r, 0, 'c', 0, True, 45); p0, p45 = rawpower(r, 0), rawpower(r, 45); n = np.isfinite(b.pA_dbm) & np.isfinite(x.pA_dbm) & ~b.sat_A & ~x.sat_A; assert np.allclose((b.pA_dbm-p0[0])[n], (x.pA_dbm-p45[0])[n])      # (b): 두 각도의 잔차가 같다
    n = np.isfinite(x.pA_dbm) & np.isfinite(y.pA_dbm) & ~x.sat_A & ~y.sat_A; assert np.corrcoef((x.pA_dbm-p45[0])[n], (y.pA_dbm-p45[0])[n])[0, 1] < .9
    N = [newfield(r, i, 22.5) for i in range(20)]; sd = np.mean([[[np.sqrt(np.mean((v[p, z == k]-f['mu'][p])**2)) for k in range(3)] for p in range(2)] for v in N], 0); X = feat(q); g = np.random.default_rng(1); i, j = g.integers(0, len(q), (2, 100000)); d = np.linalg.norm(X[i]-X[j], axis=1); o = []
    for v in N: u = (v-f['mu'][:, None])/f['sd'][:, z]; o.append([np.mean(u[0, i]*u[0, j]*(np.abs(d-h) < .05))/np.mean(np.abs(d-h) < .05) for h in (.1, .3, .6)]+[np.mean(u[0]*u[1])])
    o = np.mean(o, 0); sb, sm = observe(r, 1, 'b', 0, True, 0).s.values, q.s.values
    rows.append(dict(route=r, sd_ratio=np.round(sd/f['sd'], 2).tolist(), corr_new=np.round(o[:3], 2).tolist(), corr_exp=np.round(np.exp(-np.array([.1, .3, .6])/f['L']), 2).tolist(), corr_field=np.round(f['acf'][[1, 5, 11]], 2).tolist(), rho_new=round(o[3], 2), rho=round(f['rho'], 2), corr_s_b_vs_meas=np.corrcoef(sb[rs & np.isfinite(sb)], sm[rs & np.isfinite(sb)])[0, 1]))
    for g_ in GAM: u = zpower(r, g_, .5); v = zpower(r, g_, -.5); w = rawpower(r, g_); m = np.median(np.abs((u[0]+v[0])/2-w[0])); assert m < .05, (r, g_, m)
print(pd.DataFrame(rows).to_string()); print('PASS')
