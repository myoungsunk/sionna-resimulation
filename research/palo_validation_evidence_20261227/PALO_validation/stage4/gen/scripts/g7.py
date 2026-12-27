"""G7: signed_predictions.csv. 열은 템플릿 그대로. 여기의 pA/pB 는 과제 표기 s=(pB-pA)/(pB+pA): pA = HFSS LP+45 = 실측 B, pB = HFSS LP-45 = 실측 A."""
from g7rt import *
import s1
TG = [0., 22.5, -22.5, 45.]; DEL = [2.5, 5.]; OFF = -6.5; COL = list(pd.read_csv(V/'kit46_in/templates/signed_predictions.csv').columns)   # OFF: RT 전력과 실측 dBm 의 공통 차이(세 경로 평균, 표시용. s 에는 영향 없음)
def pose(r):
    """분석 자세: 창 안에서 실측 s 가 유한하고 RT 가 있는 시점."""
    T, d = table(r); q = slots(r); q = q[q.s.notna()]; j = np.abs(d.t_mono_s.values[None]-q.t.values[:, None]).argmin(1); k = np.abs(d.t_mono_s.values[j]-q.t.values) < 1e-3; return q[k].reset_index(drop=True), j[k]
def direct(M, x, y, psi):
    _, a, b = M.s(x, y, psi, return_q=True, chunk=2000); L = np.sqrt((x-ekf.AXd)**2+(y-ekf.AYd)**2+HZ**2); return np.stack([a, b])*(299792458/6.5e9/(4*np.pi*L))**2     # LP+45, LP-45
if __name__ == '__main__':
    M = s1.model(33); out = []; LV = None
    for r in ROUTES:
        q, j = pose(r); n = len(q); z = [np.load(f) for f in sorted((G/'cache').glob(f'g7_{r}_*.npz'))]; i = np.concatenate([a['i'] for a in z]); assert np.array_equal(i, np.arange(len(i))); T, d = table(r); assert np.array_equal(np.concatenate([a['t'] for a in z]), d.t_mono_s.values)
        P = {float(g): np.stack([np.concatenate([a[c] for a in z])[j, m] for c in 'BA']) for m, g in enumerate(GA)}; lp = r == 'Loop'; ob = np.load(V/f"stage2/post/out/{'loop' if lp else 'bz'}/obs.npz"); o0 = 0 if r != 'Zigzag' else len(ob['s'])-len(d); assert (ob['trace_file'][o0:o0+len(d)] == d.trace_file.values.astype(str)).all()
        for g in (17.5, 20, 25, 27.5, -17.5, -20, -25, -27.5): P[g] = np.stack([ob[c][o0+j, TAGS.index(g), FP] for c in ('PA', 'PB')])
        x, y, psi = q.x.values, q.y.values, q.yaw.values; dx, dy = x-ekf.AXd, y-ekf.AYd; ref = direct(M, x, y, psi); lvl = 10*np.log10(ref.sum(0)/ob['Pdir_tot'][o0+j, 0].sum(1)); print(r, n, '직접파 모델 / RT 직접파 전력비 dB 중앙값, 범위', np.median(lvl).round(3), lvl.min().round(3), lvl.max().round(3))
        if LV is None: LV = 10*np.log10(np.median(ref.sum(0)/(ob['PA'][o0+j, 0, FP]+ob['PB'][o0+j, 0, FP]))); print('직접파 mW 열에서 뺀 상수 dB (Loop 중앙값을 RT 첫 경로에 맞춤)', LV)
        for t in TG:
            for op in ('fixed_position', 'joint_rotation'):
                for mod in ('direct_ffd_bandmean', 'rt_first_path' if op == 'fixed_position' else 'rt_first_path_x_direct_joint_ratio_APPROX'):
                    S = []
                    for e in DEL:
                        p = []
                        for sg in (-1, 1):
                            a = np.deg2rad(sg*e); f = direct(M, x, y, psi+np.deg2rad(t)+a); c, s_ = np.cos(a), np.sin(a); J = direct(M, ekf.AXd+c*dx-s_*dy, ekf.AYd+s_*dx+c*dy, psi+np.deg2rad(t)+a) if op == 'joint_rotation' else f
                            p.append((J*10**(-LV/10) if mod[:2] == 'di' else P[t+sg*e]*J/f)*10**(OFF/10))
                        s = [(k[1]-k[0])/(k[1]+k[0]) for k in p]; h = 2*np.deg2rad(e); S.append(dict(e=e, p=p, ds=(s[1]-s[0])/h, d=(p[1]-p[0])/h))
                    amb = (np.sign(S[0]['ds']) != np.sign(S[1]['ds'])) | (np.abs(S[0]['ds']) < .1) | (np.abs(S[1]['ds']) < .1)
                    for v in S: out.append(pd.DataFrame(dict(scene_id='office_RT_20261221', pose_id=[f'{r}_{k}' for k in q.txn], tag_gamma_deg=t, mount_zero_deg=0., port_map='A=LP+45(meas_B);B=LP-45(meas_A)', dx_m=dx, dy_m=dy, yaw_deg=wrapd(np.rad2deg(psi)), perturbation_deg=v['e'], operation=op, pA_minus_mW=v['p'][0][0], pA_plus_mW=v['p'][1][0], pB_minus_mW=v['p'][0][1], pB_plus_mW=v['p'][1][1], ds_drad=v['ds'], dPA_mW_per_rad=v['d'][0], dPB_mW_per_rad=v['d'][1], min_abs_ds_per_rad=.1, ambiguous=amb.astype(int), model_id=mod)))
    D = pd.concat(out, ignore_index=True)[COL]; D['route'] = D.pose_id.str.split('_').str[0]; assert np.isfinite(D[['ds_drad', 'pA_minus_mW', 'pB_plus_mW']]).all().all(); D[COL].to_csv(G/'out/signed_predictions.csv', index=False, float_format='%.5g')
    k = ['route', 'tag_gamma_deg', 'operation', 'model_id']; a = D[D.perturbation_deg == 2.5].reset_index(drop=True); b = D[D.perturbation_deg == 5].reset_index(drop=True); a['flip'] = np.sign(a.ds_drad) != np.sign(b.ds_drad); a['small'] = (a.ds_drad.abs() < .1) | (b.ds_drad.abs() < .1)
    U = pd.concat([a, a.assign(route='전체')]).groupby(k).agg(n=('ambiguous', 'size'), ambiguous_pct=('ambiguous', 'mean'), sign_flip_pct=('flip', 'mean'), small_pct=('small', 'mean')).reset_index(); U.iloc[:, -3:] *= 100; U.to_csv(G/'out/g7_ambiguous.csv', index=False, float_format='%.4g'); print(U.pivot_table(index=['operation', 'model_id', 'tag_gamma_deg'], columns='route', values='ambiguous_pct').round(1).to_string())
    m = pd.read_csv(V/'stage0/src/repo/research/awpl_rotation_info_20261221/results/meas_drive_epochs.csv.gz'); print('기존 표(±0.5도급 미분) 0도 제자리·공동 부호 반대', int((m.dpsi_LoS*m.Hg_LoS < 0).sum()), '/', len(m), '| 둘 다 >0.1', int(((m.dpsi_LoS*m.Hg_LoS < 0) & (m.dpsi_LoS.abs() > .1) & (m.Hg_LoS.abs() > .1)).sum()), '/', int(((m.dpsi_LoS.abs() > .1) & (m.Hg_LoS.abs() > .1)).sum())); rows = []
    for (e, t, fam), g in D.assign(fam=D.model_id.str[:2]).groupby(['perturbation_deg', 'tag_gamma_deg', 'fam']):
        f, h = (g[g.operation == o].ds_drad.values for o in ('fixed_position', 'joint_rotation')); w = (abs(f) > .1) & (abs(h) > .1); rows.append(dict(perturbation_deg=e, tag=t, model=fam, n=len(f), opposite=int((f*h < 0).sum()), n_both_gt_0p1=int(w.sum()), opposite_both_gt_0p1=int(((f*h < 0) & w).sum())))
    O = pd.DataFrame(rows); O.to_csv(G/'out/g7_fixed_vs_joint.csv', index=False); print(O.to_string())
    e = pd.read_csv(V/'stage2/post/out/rot/q_epochs.csv.gz'); e = e[(e.proc == 'first') & (e.dup == 'dup_removed') & e.tag_deg.isin(TG)]; rows = []
    for t, g in e.groupby('tag_deg'):
        w = (g.q_true.abs() > .1) & (g.q_approx.abs() > .1); rows.append(dict(tag=t, n=len(g), approx_same_pct=100*(g.q_true*g.q_approx > 0).mean(), both_gt_0p1=int(w.sum()), approx_same_pct_gt=100*(g.q_true*g.q_approx > 0)[w].mean(), direct_same_pct=100*(g.q_true*g.q_direct > 0).mean()))
    print('Loop 473자세 ±0.5도 실제 공동 회전과 부호 일치'); R_ = pd.DataFrame(rows); R_.to_csv(G/'out/g7_joint_check.csv', index=False, float_format='%.4g'); print(R_.round(1).to_string())
