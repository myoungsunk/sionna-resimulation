"""사후: (a) 필터 모델 M4 기준 s 잔차와 헤딩 당김, 실측 대 합성 (b) 실측-RT dB 잔차가 다른 주행의 같은 자세에서 되풀이되는가. 판정에 쓰지 않는다."""
from evalg import *
D_ = G/'cache/sets'; rows = []; f4 = station(M4, 0)
def pull(q, s, model=f4):
    h, hx, _, hp = model(q.x.values, q.y.values, q.yaw.values); R = COV['kappa_s']*ekf.vt(q.x.values, q.y.values, np.array(COV['V_s'])); v = s-h; k = np.isfinite(v); v, hp, R, t = v[k], hp[k], R[k], q.t.values[k]
    b = ((t-t[0])//60).astype(int); w = np.array([np.sum((hp*v/R)[b == i])/np.sum((hp**2/R)[b == i]) for i in np.unique(b) if (b == i).sum() > 50]); return np.sqrt(np.mean(v**2)), np.rad2deg(np.sum(hp*v/R)/np.sum(hp**2/R)), np.rad2deg(np.sqrt(np.mean(w**2)))
for h, _ in SPLIT:
    q = slots(h); a, b, _, _ = power(h, 0); m = 10**((a-b)/10); s0 = (m-1)/(m+1); syn = np.array([pull(q, pd.read_csv(f).s.values) for f in sorted(D_.glob(h+'_*'))])
    for n, v in (('실측 s', pull(q, q.s.values)), ('RT s, 잡음 없음', pull(q, s0)), ('합성 s (20벌 중앙값)', np.median(np.abs(syn), 0))): rows.append(dict(route=h, what=n, rms_to_M4=v[0], pull_all_deg=v[1], pull_60s_rms_deg=v[2]))
T = pd.DataFrame(rows); T.to_csv(G/'out/posthoc_model_mismatch.csv', index=False, float_format='%.4g'); print(T.round(3).to_string()); rows = []; E = {}
for r in ROUTES:
    q = meas(r); a, b, _, _ = power(r, 0); E[r] = q.assign(eA=q.P_A-a, eB=q.P_B-b, es=q.s-(lambda m: (m-1)/(m+1))(10**((a-b)/10)))[lambda d: d.s.notna()]
from scipy.spatial import cKDTree
def feat(q): return np.c_[q.x, q.y, np.cos(q.yaw)*.6, np.sin(q.yaw)*.6]      # 5도 = 약 5 cm
for r1 in ROUTES:
    for r2 in ROUTES:
        a, b = E[r1], E[r2]
        if r1 == r2:   # 같은 주행의 다른 바퀴: 60 s 넘게 떨어진 짝만
            tr = cKDTree(feat(b)); d, j = tr.query(feat(a), k=80); far = np.abs(b.t.values[j]-a.t.values[:, None]) > 60; i = np.argmax(far, 1); u = far.any(1); d, j = d[np.arange(len(a)), i], j[np.arange(len(a)), i]; d = np.where(u, d, 9)
        else: d, j = cKDTree(feat(b)).query(feat(a))
        k = d < .07
        if k.sum() > 100:
            c = lambda n: np.corrcoef(a[n].values[k], b[n].values[j[k]])[0, 1]; rows.append(dict(route=r1, other=r2, pairs=int(k.sum()), corr_eA=c('eA'), corr_eB=c('eB'), corr_s_resid=c('es')))
T = pd.DataFrame(rows); T.to_csv(G/'out/posthoc_pose_repeat.csv', index=False, float_format='%.4g'); print(T.round(2).to_string())
