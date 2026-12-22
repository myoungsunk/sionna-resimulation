"""P6b 1단계: 주행 8개의 yaw 정의 대조와 LiDAR 장착각(편파 미사용). 저장소 루트에서: python -B drive_yaw.py <결과폴더>
차체는 옆으로 갈 수 없으므로 직진 중 진행 방향 = 차체 헤딩이다. 스캔 yaw(map-ICP) - 진행 방향 = LiDAR 장착각."""
import os, sys
from pathlib import Path
import numpy as np, pandas as pd
I = Path('meas_ffd_ekf_results/phase1_inputs').resolve(); os.environ.update(BC2_ROOT=str(I/'bc2'), WORK=str(I/'reference_precompute')); sys.path.insert(0, str(I/'analysis'))
from truth import truth
S = Path('meas_ffd_ekf_results/phase2_short_cache'); RT = Path('artifacts/F6_MEASTRAJ_RT_GITHUB_20261213/data/F6_RF_PACKAGE_MEASTRAJ_20261212'); out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
RUNS = ['B', 'C2', 'A1_R19B', 'A2_R19B', 'A2_R20', 'C2S_R20', 'S1_R18', 'S2_R18']; d = np.degrees; wr = lambda a: (np.asarray(a)+180) % 360-180
R6 = pd.read_csv('research/pol_heading_causal_20261221/P6/results/residuals.csv', low_memory=False); rng = np.random.default_rng(20261221); defs, seg = [], []
def body_steps(x, y, yaw, h):
    """h 간격 변위를 중간 yaw의 스캔 좌표로 돌린 전진/옆 성분."""
    dx, dy, m = x[h:]-x[:-h], y[h:]-y[:-h], (yaw[h:]+yaw[:-h])/2; return np.cos(m)*dx+np.sin(m)*dy, -np.sin(m)*dx+np.cos(m)*dy
_t = np.linspace(0, 1, 200); _yaw = .3*np.sin(3*_t); _x, _y = np.cumsum(np.cos(_yaw))*.01, np.cumsum(np.sin(_yaw))*.01; _f, _l = body_steps(_x, _y, _yaw+np.radians(1.8), 1); assert abs(-d(np.arctan2(_l.sum(), _f.sum()))-1.8) < .05
for run in RUNS:
    if run in ('B', 'C2'):
        T, _ = truth(run); M = pd.read_pickle(Path(os.environ['WORK'])/f'mapicp_{run}.pkl').dropna(subset=['mx']).sort_values('t'); T['map_yaw'] = np.unwrap(M.myaw)
    else: T = pd.read_csv(S/run/'truth.csv')
    T = T.sort_values('t').reset_index(drop=True); ty, my = np.unwrap(T.yaw), np.unwrap(T.map_yaw); g = R6[R6.run == run]; o = d(ty-my)
    row = dict(run=run, n_gt=len(T), P6_minus_truth_max_deg=np.abs(wr(d(g.yaw-np.interp(g.t, T.t, ty)))).max(), truth_minus_map_mean=wr(o).mean(), truth_minus_map_sd=o.std(), map_yaw_first3s=wr(d(np.median(my[T.t < T.t[0]+3]))))
    if run in ('B', 'C2'):
        z = g.merge(pd.read_csv(RT/run/'RF_MEASUREMENTS.csv')[['txn', 'yaw_deg']], on='txn'); a = wr(z.yaw_deg-d(z.yaw)); row.update(yaw_deg_minus_P6_mean=a.mean(), yaw_deg_minus_P6_absmax=np.abs(a).max())
    # 약 3 s(30 스캔) 변위 가운데 5 cm 이상 움직이고 회전이 2도보다 작은 것만 쓴다. 전진/후진은 부호로 처리
    h = 30
    f, l = body_steps(T.x.to_numpy(), T.y.to_numpy(), my, h); tm = (T.t.to_numpy()[h:]+T.t.to_numpy()[:-h])/2; dt = T.t.to_numpy()[h:]-T.t.to_numpy()[:-h]
    dy = d(my[h:]-my[:-h]); ok = (dt < 5) & (np.hypot(f, l) > .05) & (np.abs(dy) < 2); k = []; last = -h
    for i in np.flatnonzero(ok):
        if i-last >= h: k.append(i); last = i   # 겹치지 않는 구간
    for i in k: seg.append(dict(run=run, t=tm[i], x=T.x[i+h//2], y=T.y[i+h//2], map_yaw_deg=wr(d(my[i+h//2])), fwd_m=f[i], lat_m=l[i], mount_deg=-wr(2*d(np.arctan2(l[i], f[i])))/2, dyaw=dy[i])); 
    q = pd.DataFrame([s for s in seg if s['run'] == run]); F, Lq = q.fwd_m.to_numpy(), q.lat_m.to_numpy(); sg = np.sign(F); mt = lambda i: -d(np.arctan2((Lq*sg)[i].sum(), (F*sg)[i].sum())); n = len(q); b = [mt(rng.integers(0, n, n)) for _ in range(2000)]
    row.update(n_seg=n, path_m=np.abs(F).sum(), mount_deg=mt(np.arange(n)), mount_lo=np.quantile(b, .025), mount_hi=np.quantile(b, .975), n_backward=int((F < 0).sum())); defs.append(row); print(row, flush=True)
D = pd.DataFrame(defs); q = pd.DataFrame(seg); q['quad'] = (np.round(q.map_yaw_deg/90)*90 % 360).astype(int); q.to_csv(out/'mount_segments.csv', index=False)
D['body_minus_truth_deg'] = -D.truth_minus_map_mean-D.mount_deg; D.to_csv(out/'drive_yaw_definitions.csv', index=False)
def pool(z): s = np.sign(z.fwd_m); return -d(np.arctan2((z.lat_m*s).sum(), (z.fwd_m*s).sum()))
u = {r: z for r, z in q.groupby('run')}; bs = [pool(pd.concat([u[r].iloc[rng.integers(0, len(u[r]), len(u[r]))] for r in rng.choice(RUNS, 8)])) for _ in range(2000)]
pd.DataFrame([dict(mount_pooled_deg=pool(q), lo=np.quantile(bs, .025), hi=np.quantile(bs, .975), run_mean=D.mount_deg.mean(), run_sd=D.mount_deg.std(), n_seg=len(q), nominal_deg=d(.0314))]).to_csv(out/'mount_summary.csv', index=False); print('구간', np.quantile(bs, [.025, .975]))
print(D.round(3).to_string()); print('전체', pool(q), 'run 평균', D.mount_deg.mean(), D.mount_deg.std()); print(q.groupby(['quad', np.sign(q.fwd_m)]).apply(lambda z: pd.Series(dict(n=len(z), m=pool(z))), include_groups=False)); print(q[q.quad == 0].groupby(pd.cut(q.x, np.arange(-.5, 7, .75)), observed=True).apply(lambda z: pd.Series(dict(n=len(z), m=pool(z), yaw=z.map_yaw_deg.median())), include_groups=False))
