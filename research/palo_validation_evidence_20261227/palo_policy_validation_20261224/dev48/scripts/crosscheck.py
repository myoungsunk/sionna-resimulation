"""Step 1: 키트 evidence 대 step1, 공식 dev00 대 잠정 dev00. 읽기 전용 입력, out/*.csv 만 쓴다."""
from pathlib import Path
import numpy as np, pandas as pd
D = Path(__file__).resolve().parents[1]; R = D.parent; K = D/'kit'; O = D/'out'
POL = ['fixed', 'diag', 'turn', 'both', 'turn_other']
S = pd.read_csv(R/'step1/out/by_seed.csv'); S = S[(S.part == 'A') & (S.combo == 'real')]; rows = []
M = dict(head_rmse='grid_heading_rmse_deg', pos_p95='grid_position_p95_m', fail_pct='grid_bad_pct', longest_s='grid_longest_s', attempts='s_attempt', nis_reject='nis_reject', policy_excluded='removed_after_nis', accepted='s_accept')
for r in ('Loop', 'B', 'Zigzag'):
    e = pd.read_csv(K/f'evidence/{r}/by_seed.csv', float_precision='round_trip'); j = S[S.route == r].merge(e[e.policy.isin(POL)], on=['policy', 'seed'], suffixes=('', '_kit')); assert len(j) == 100
    for p, g in j.groupby('policy'): rows.append(dict(route=r, policy=p, n=len(g), **{a: (g[a]-g[b if b not in S else b+'_kit']).abs().max() for a, b in M.items()}))
C = pd.DataFrame(rows); C.to_csv(O/'crosscheck_evidence_vs_step1.csv', index=False); print(C.drop(columns=['route', 'policy']).max().to_string())
P = pd.read_csv(R/'step1/out/paired.csv'); P = P[(P.part == 'A') & (P.combo == 'real')]
for r in ('Loop', 'B', 'Zigzag'):
    e = pd.read_csv(K/f'evidence/{r}/paired.csv')
    for q in P[P.route == r].itertuples():
        b, a = q.contrast.split('-'); z = e[(e.policy == a) & (e.baseline == b)]
        if len(z): print(r, q.contrast, 'step1', round(q.d_head_med, 6), 'kit', round(z.heading_gain_deg.item(), 6), 'p95diff', f'{abs(z.p95_ratio.item()-q.p95_ratio_med):.1e}')
rows = []
for f in ('P0F', 'P45F'):
    a = np.load(D/f'work/routes/dev_r00/dev00_{f}/input.npz'); b = np.load(R/f'step3_rt_prep/plans/dev00_{f}_inputs.npz')
    for n, z in (('official', a), ('provisional', b)):
        T, U, X = z['Tr'], z['U'], z['X']; dps = np.rad2deg(np.diff(T[:, 3])/np.diff(T[:, 0])); t = X[:, 0]; w = np.rad2deg(np.interp(U[:, 0], (T[1:, 0]+T[:-1, 0])/2, np.diff(T[:, 3])/np.diff(T[:, 0]))); e = np.rad2deg(U[:, 2])-w
        yaw = np.rad2deg(T[:, 3]-T[0, 3]); m = np.flatnonzero(np.abs(yaw) > 1e-6)[0]
        rows.append(dict(route=f, plan=n, x=T[0, 1], y=T[0, 2], rho_from_anchor_x=T[0, 1]-3.3109063368029705, start_yaw_deg=np.rad2deg(T[0, 3]), first_turn='L' if yaw[m] > 0 else 'R', first_motion_s=T[m, 0], max_dps=np.abs(dps).max(), plateau_dps=np.median(np.abs(dps[np.abs(dps) > 5])), ramp_steps=int((np.abs(dps) > 1e-6).sum()-(np.abs(np.abs(dps)-np.abs(dps).max()) < 1e-6).sum()), duration_s=T[-1, 0], n_slots=len(X), first_slot_t=t[0], first_txn=int(z['txn'][0]), total_rot_deg=np.abs(np.diff(yaw)).sum(), yaw_min=yaw.min(), yaw_max=yaw.max(), gyro_err_mean_dps=e.mean(), gyro_err_std_dps=e.std(), wheel_total_m=U[:, 1].sum()))
Q = pd.DataFrame(rows).set_index(['route', 'plan']).T; Q.to_csv(O/'crosscheck_dev00_official_vs_provisional.csv'); print(Q.to_string())
for f in ('P0F', 'P45F'):
    a = np.load(D/f'work/routes/dev_r00/dev00_{f}/input.npz')['Tr']; b = np.load(R/f'step3_rt_prep/plans/dev00_{f}_inputs.npz')['Tr']; t = np.arange(0, 106, .05); g = [np.rad2deg(np.interp(t, z[:, 0], z[:, 3]-z[0, 3])) for z in (a, b)]; print(f, 'max |relative yaw diff|', np.abs(g[0]-g[1]).max(), 'mirrored', np.abs(g[0]+g[1]).max())
