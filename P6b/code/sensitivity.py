"""P6b 3단계: GT 헤딩에 고정 오프셋 D를 더했을 때 P5, P6 수치의 변화. 저장소 루트에서: python -B sensitivity.py <결과폴더> (drive_yaw.py 뒤에 실행)
새 헤딩 = 기존 헤딩 + D. s_L6은 그대로이고 L3 예측만 바뀐다. L5는 다시 추적하지 않고 L3의 변화만 더해 근사한다(L5-L3 RMS 0.032).
잔차를 최소로 하는 D는 편파로 GT를 맞춘 순환 추정이다. GT가 틀렸다는 증거로 쓰지 않는다."""
import itertools, math, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, '.')
from meas_ffd_forward import load_forward, RT_ANCHOR
out = Path(sys.argv[1]); B = Path('research/pol_heading_causal_20261221'); K = Path('artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git'); rng = np.random.default_rng(20261221)
fw = load_forward('deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip', 'deliverables/AWPL_3ZONE_GITHUB_20261210/payload', bank41=(), bank257=(K/'LP_plus45_bank.npz', K/'LP_minus45_bank.npz')); q = lambda x, y, deg: fw.bank.q_map(np.column_stack((x, y, np.radians(deg))).astype(float), RT_ANCHOR)
d = pd.read_csv(B/'P5/results/poses.csv', float_precision='round_trip'); cur = pd.read_csv(B/'P5/results/l3_curves.csv', index_col=0); G = cur.index.to_numpy(float); COMP = ('b', 'eta', 'psi0', 'u'); w180 = lambda a: (np.asarray(a)+180) % 360-180
am = {s: np.quantile(abs(np.diff(np.r_[c, c.iloc[0]]))/.25, .99) for s, c in cur.items()}
def nearest(c, v, psi):
    e = c-v; f = np.r_[e[1:], e[0]]; i = np.flatnonzero((e == 0) | (e*f < 0)); z = w180(G[i]+.25*e[i]/(e[i]-f[i])-psi); z = z[abs(z) <= 90]
    if len(z): return z[np.argmin(abs(z))]
    w = w180(G-psi); k = abs(w) <= 90; return w[k][np.argmin(abs(c-v)[k])]
def shares(psi, R, T):
    """P5 analysis.py와 같은 공동 적합과 Shapley 몫(제곱평균 단위)."""
    p = 2*np.radians(psi); X = np.c_[np.ones_like(p), np.cos(p), np.sin(p)]; S = np.c_[R, T]; c = np.linalg.lstsq(X, S, rcond=None)[0]; u = S-X@c; pr = [(k[0], np.hypot(k[1], k[2]), np.degrees(np.arctan2(k[2], k[1]))/2) for k in c.T]; f = lambda b, e, a: b+e*np.cos(2*np.radians(psi-a))
    v = {k: np.mean((f(*[pr[1 if COMP[i] in k else 0][i] for i in range(3)])+u[:, 1 if 'u' in k else 0]-R)**2) for n in range(5) for k in itertools.combinations(COMP, n)}
    o = {c: sum(math.factorial(n)*math.factorial(3-n)/24*(v[tuple(x for x in COMP if x in k or x == c)]-v[k]) for n in range(4) for k in itertools.combinations([x for x in COMP if x != c], n)) for c in COMP}; o['mse'] = v[COMP]; o['dpsi0'] = (pr[1][2]-pr[0][2]+90) % 180-90; return o
def static(D, detail=False):
    e = d.copy(); D = np.broadcast_to(D, len(e)); e['psi'] = e.psi_deg+D; e['L3'] = q(e.x_m, e.y_m, e.psi); e['L5'] = e.L3+e.s_L5-e.s_L3; h = .5; e['rel'] = np.abs(q(e.x_m, e.y_m, e.psi+h)-q(e.x_m, e.y_m, e.psi-h))/(2*h)/e.station.map(am); e['eps'] = [nearest(cur[r.station].to_numpy(), r.s_L6, r.psi) for r in e.itertuples()]
    F = []
    for (st, bl), z in e.groupby(['station', 'physical_block']):
        z = z.sort_values('psi_deg')
        for sg in ('L3', 'L5'): F.append(dict(station=st, block=bl, stage=sg, **shares(z.psi.to_numpy(), z[sg].to_numpy(), z.s_L6.to_numpy())))
    BL = pd.DataFrame(F).groupby(['stage', 'block'])[list(COMP)+['mse', 'dpsi0']].mean(); r = {}
    for sg in ('L3', 'L5'): x = BL.loc[sg]; r[f'rmse_{sg}'] = np.sqrt(x.mse.mean()); r.update({f'share_{c}_{sg}': x[c].mean()/x.mse.mean() for c in COMP}); r[f'dpsi0_med_{sg}'] = x.dpsi0.median()
    hi = e[e.rel >= .7]; r.update(high_n=len(hi), high_abs_med=hi.eps.abs().median(), high_signed_med=hi.eps.median(), high_frac_gt5=(hi.eps.abs() > 5).mean(), all_abs_med=e.eps.abs().median(), all_signed_med=e.eps.median()); g = list(hi.groupby('physical_block').eps); v = [np.median(np.abs(np.concatenate([g[i][1].to_numpy() for i in rng.integers(0, len(g), len(g))]))) for _ in range(1000)]; r['high_abs_lo'], r['high_abs_hi'] = np.quantile(v, [.025, .975]); return (r, e) if detail else r
MT = pd.read_csv(out/'drive_yaw_definitions.csv').set_index('run'); mount = MT.mount_deg.mean(); W = []
for D in [*range(-4, 5), -1.8, -mount]: W.append(dict(offset_deg=D, **static(D))); print({k: round(float(v), 3) for k, v in W[-1].items()}, flush=True)
W = pd.DataFrame(W).sort_values('offset_deg'); W.to_csv(out/'static_offset_sensitivity.csv', index=False); z0 = W[W.offset_deg == 0].iloc[0]; ref = pd.read_csv(B/'P5/results/contribution.csv'); assert abs(z0.rmse_L5-ref[(ref.stage == 'L5_L6') & (ref.subset == 'all') & (ref.measure == 'rmse')].value.item()) < 1e-9 and abs(z0.high_abs_med-5.4984) < .01
# 주행
R = pd.read_csv(B/'P6/results/residuals.csv', low_memory=False); g = []; DG = np.round(np.arange(-45, 45.01, .5), 2)
for run, z in R.groupby('run'):
    f = lambda D: z.s6.to_numpy()-q(z.x, z.y, np.degrees(z.yaw)+D)
    for D in [*range(-4, 5), MT.body_minus_truth_deg[run]]: e = f(D); g.append(dict(run=run, offset_deg=D, kind='grid' if float(D).is_integer() else 'body', bias=e.mean(), rmse=np.sqrt(np.mean(e**2)), rmse_near=np.sqrt(np.mean(e[z.r < 2]**2)), rmse_far=np.sqrt(np.mean(e[z.r >= 2]**2))))
    v = [np.mean(f(D)**2) for D in DG]; i = int(np.argmin(v)); b0 = np.mean(f(0)**2); g.append(dict(run=run, offset_deg=DG[i], kind='fit', bias=f(DG[i]).mean(), rmse=np.sqrt(v[i]), max_explained=1-v[i]/b0))
    print(run, 'body', round(MT.body_minus_truth_deg[run], 2), 'fit', DG[i], round(1-v[i]/b0, 3), flush=True)
pd.DataFrame(g).to_csv(out/'drive_offset_sensitivity.csv', index=False)
# station별 잔차 최소 D (순환). 구간은 psi 순서 4점 묶음 재표집
S = []; DG = np.round(np.arange(-40, 40.01, .5), 2)
for st, z in d.sort_values('psi_deg').groupby('station'):
    c = cur[st].to_numpy(); Pm = np.array([np.interp(w180(z.psi_deg+D), np.r_[G, 180], np.r_[c, c[0]]) for D in DG]); E = (z.s_L6.to_numpy()-Pm)**2; v = E.mean(1); i = int(v.argmin()); n = len(z); b = [DG[E[:, ((rng.integers(0, n, n//4+1)[:, None]+np.arange(4)).ravel()[:n]) % n].mean(1).argmin()] for _ in range(1000)]; z0 = v[np.flatnonzero(DG == 0)[0]]
    S.append(dict(station=st, block=z.physical_block.iloc[0], dx_m=z.dx_m.iloc[0], r_m=z.r_m.iloc[0], n=n, fit_deg=DG[i], lo=np.quantile(b, .025), hi=np.quantile(b, .975), mse0=z0, mse_mount=np.interp(-mount, DG, v), mse_fit=v[i], max_explained=1-v[i]/z0))
S = pd.DataFrame(S).sort_values('dx_m'); S.to_csv(out/'station_fit_offset.csv', index=False); bl = S.groupby('block').mean(numeric_only=True); print(S.round(3).to_string()); print('station Delta 중앙값/SD', S.fit_deg.median(), S.fit_deg.std(), 'r<2', S[S.r_m < 2].fit_deg.agg(['median', 'std']).tolist(), '블록 몫: 장착각', 1-bl.mse_mount.mean()/bl.mse0.mean(), 'station별 맞춤', 1-bl.mse_fit.mean()/bl.mse0.mean())
