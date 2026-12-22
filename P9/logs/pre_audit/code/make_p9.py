"""P9: 저장된 결과의 재집계와 그림. 연구 폴더 루트에서 `python -B P9/code/make_p9.py`.
새 필터·RT 실행 없음. 읽기: P2, P4, P5, P6, P6b, P8, P8b 산출물. 쓰기: P9/ 아래만."""
import hashlib, json, sys, textwrap
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm, TwoSlopeNorm

D = Path(__file__).resolve().parents[2]; O = D/'P9'; R = O/'results'; F = O/'figures'
R.mkdir(exist_ok=True); F.mkdir(exist_ok=True)
NB = 4000; W = 30.; rng = np.random.default_rng(20261222)
AX_RT = 5.3564; AX_MEAS = 5.3586; AY_MEAS = 0.0156; AX_P8 = 3.31090634   # P8 common.ANCHOR[0] (필터 좌표)
RUNS = ('B', 'C2', 'A1_R19B', 'A2_R19B', 'A2_R20', 'C2S_R20', 'S1_R18', 'S2_R18'); BAD = ('A2_R19B', 'C2S_R20', 'S2_R18')
LAB = {r: r+(' ⚠' if r in BAD else '') for r in RUNS}
USED, FIGIN, NUM = {}, {}, []
def rd(p):
    p = D/p; USED[str(p.relative_to(D)).replace('\\', '/')] = None; return p
def csv(p, **k): return pd.read_csv(rd(p), **k)
def num(key, val, src, sel, audit=''): NUM.append(dict(key=key, value=val, file=src, selector=sel, audit=audit)); return val
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def note(fig, txt): fig.supxlabel('\n'.join(textwrap.wrap(txt, 230)), fontsize=7, color='0.3', ha='center')   # constrained layout이 자리를 잡는다
plt.rcParams.update({'font.size': 8, 'axes.grid': True, 'grid.color': '0.9', 'axes.spines.top': False, 'axes.spines.right': False})

# ---------------- 1. 헤딩 정보량 지도 (RQ1) ----------------
G = np.load(rd('P2/runs/grid_l3.npz')); r_, ph, ps = G['r_m'], G['phi_deg'], G['psi_deg']
spsi, sx, sy = G['s_psi'], G['s_x'], G['s_y']
RR, PH = np.meshgrid(r_, np.radians(ph), indexing='ij'); X = AX_RT+RR*np.cos(PH); Y = RR*np.sin(PH)
corr = (np.abs(Y) <= .6) & (X >= 2.) & (X <= 9.3); w = np.where(RR > 0, RR, .0125)   # P2 규약: r=0은 반경 5 cm 원판
def sig_eff(sp): return np.degrees(np.sqrt(.09**2+sp**2*(sx**2+sy**2))/np.abs(spsi))
RF = csv('P2/runs/requirement_fractions.csv').query("model=='L3' and sigma_s==0.09")
info = []
for sp in (0., .1, .5):
    S = sig_eff(sp); ww = np.broadcast_to((w*corr)[..., None], S.shape)
    for th in (3, 5, 10):
        f = (ww*(S < th)).sum()/ww.sum(); ref = RF.query('region=="corridor" and sigma_p_m==@sp')[f'area_frac_{th}deg'].item()
        assert abs(f-ref) < 1e-3, (sp, th, f, ref)   # 지도가 P2 감사로 확인된 값을 다시 낸다
        info.append(dict(sigma_p_m=sp, thr_deg=th, corridor_area_frac=f, p2_csv=ref))
        num(f'rq1_corr_lt{th}_sp{int(sp*100)}', round(ref, 4), 'P2/runs/requirement_fractions.csv', f'L3, sigma_s 0.09, corridor, sigma_p {sp}, area_frac_{th}deg', 'P6b_AUDIT §P2 재확인')
pd.DataFrame(info).to_csv(R/'rq1_corridor_fractions.csv', index=False)
num('rq1_L1_continuous_lt5', 0.655, 'audit/P6b_AUDIT.md', 'P2 수정 재확인, 새 지적', 'P6b_AUDIT')
fig, ax = plt.subplots(3, 4, figsize=(13, 9.2), sharex=True, sharey=True, constrained_layout=True)
cl = lambda a: np.concatenate([a, a[:, :1]], 1)
Xc, Yc = cl(X), cl(Y)
for i, sp in enumerate((0., .1, .5)):
    S = sig_eff(sp)
    for j, psi in enumerate((0, 45, 90)):
        k = int(np.where(ps == psi)[0][0]); C = cl(S[..., k]); a = ax[i, j]
        m = a.pcolormesh(Xc, Yc, np.clip(C, 1, 30), norm=LogNorm(1, 30), cmap='Blues_r', shading='gouraud', rasterized=True)
        a.contour(Xc, Yc, C, [3, 5, 10], colors=['k', '0.35', '0.65'], linewidths=.7)
        a.set_title(f'sigma_p {int(sp*100)} cm, heading psi = {psi} deg', fontsize=8)
    fr = cl((S < 5).mean(-1)); a = ax[i, 3]
    m2 = a.pcolormesh(Xc, Yc, fr, vmin=0, vmax=1, cmap='Greens', shading='gouraud', rasterized=True)
    a.set_title(f'sigma_p {int(sp*100)} cm: share of headings < 5 deg', fontsize=8)
for a in ax.flat:
    a.add_patch(plt.Rectangle((2, -.6), 7.3, 1.2, fill=False, ec='C3', lw=1)); a.add_patch(plt.Circle((AX_RT, 0), 3.3, fill=False, ec='C1', ls='--', lw=1))
    a.plot(AX_RT, 0, 'k^', ms=5); a.set_aspect('equal'); a.set_xlim(.3, 10.4); a.set_ylim(-5.1, 5.1)
for a in ax[-1]: a.set_xlabel('x map (m)')
for a in ax[:, 0]: a.set_ylabel('y map (m)')
fig.colorbar(m, ax=ax[:, :3], shrink=.6, label='sigma_psi,eff (deg, log)\ncontours 3 (black), 5, 10 deg')
fig.colorbar(m2, ax=ax[:, 3], shrink=.6, label='share of headings')
note(fig, 'L3 (FFD, line of sight), RT anchor (5.3564, 0), h = 1.568 m fixed (r and incidence angle move together). sigma_s = 0.09 noise only, model bias not included; '
     'sigma_s constant is supported only by medians inside r = 3.3 m (orange circle). Red box = corridor (|y| <= 0.6 m, x 2.0-9.3 m). '
     'Position gradient from tap-averaged s; raw L3 s jumps every ~0.15 m path difference. Grid 0.1 m x 5 deg x 5 deg, 51 x 72 x 72.')
fig.savefig(F/'fig1_info_map.png', dpi=150); plt.close(fig); FIGIN['fig1_info_map.png'] = ['P2/runs/grid_l3.npz', 'P2/runs/requirement_fractions.csv']

# ---------------- 2a. RT 기준 왜곡 ----------------
PD = csv('P4/runs/pose_distortion.csv.gz'); CE = PD[PD.set == 'CENTER'].reset_index(drop=True)
SP = csv('P4/runs/station_poses.csv'); assert len(SP) == len(CE) and np.allclose(SP[['x_m', 'y_m', 'yaw_deg']], CE[['x_m', 'y_m', 'yaw_deg']])
CE['ds_full'] = CE.s_L5-CE.s_L4; CE['ds_nodup'] = SP.s_nodup.to_numpy()-CE.s_L4; CE['dup'] = (SP.s_full-SP.s_nodup).abs().to_numpy() > 1e-4; CE['dx'] = CE.x_m-AX_RT
# dup은 표시용: 중복 경로가 s를 1e-4 넘게 바꾼 pose. 위치 수는 감사 값(14 / 1996)을 쓴다
TP = csv('P4/runs/traj_poses.csv.gz'); TP['ds_full'] = TP.s_full-TP.s_direct; TP['ds_nodup'] = TP.s_nodup-TP.s_direct; TP['dup'] = (TP.s_full-TP.s_nodup).abs() > 1e-4; TP['dx'] = TP.x_map_m-AX_MEAS
rms = lambda v: float(np.sqrt(np.mean(np.square(v))))
i899 = SP.in899.to_numpy()
rt = dict(center1106_full=rms(CE.ds_full), center899_full=rms(CE.ds_full[i899]), center899_nodup=rms(CE.ds_nodup[i899]), traj_full=rms(TP.ds_full), traj_nodup=rms(TP.ds_nodup),
          A1_full=rms(TP.query("run=='A1_R19B'").ds_full), A1_nodup=rms(TP.query("run=='A1_R19B'").ds_nodup), center_dup_pos=int(CE[CE.dup].groupby(['x_m', 'y_m']).ngroups), traj_dup_frac=float(TP.dup.mean()))
for k, ref in dict(center899_full=.0320, center899_nodup=.0315, center1106_full=.0407, traj_full=.0442, traj_nodup=.0326, A1_full=.110, A1_nodup=.062).items():
    assert abs(rt[k]-ref) < 6e-4 if ref < .05 else abs(rt[k]-ref) < 2e-3, (k, rt[k], ref)
    num(f'rq2_rt_rms_{k}', round(rt[k], 4), 'P4/runs/pose_distortion.csv.gz, station_poses.csv, traj_poses.csv.gz', k, 'P4_AUDIT 확인된 것')
num('rq2_rt_dup_positions_center_traj', '14 / 1996', 'audit/P4_AUDIT.md', '중복 위치 수(중앙선/궤적), 패널 left_00, left_06', 'P4_AUDIT')
q = PD.query("set=='CENTER' and used"); num('rq2_rt_head_err_med_899', 0.31, 'audit/P4_AUDIT.md', '899 pose, |a_psi|>=1 (59%)', 'P4_AUDIT')
num('rq2_rt_head_err_p95_899', 2.4, 'audit/P4_AUDIT.md', '899 pose', 'P4_AUDIT')
bins = np.arange(-3.5, 4.01, .25); TP['b'] = pd.cut(TP.dx, bins); rb = TP.groupby('b', observed=True).agg(n=('ds_full', 'size'), full=('ds_full', rms), nodup=('ds_nodup', rms), dupf=('dup', 'mean')).reset_index()
rb['dx_mid'] = [b.mid for b in rb.b]; rb.drop(columns='b').to_csv(R/'rq2_rt_traj_by_dx.csv', index=False)
fig, ax = plt.subplots(1, 3, figsize=(14, 4.4), constrained_layout=True, gridspec_kw=dict(width_ratios=[1, 1.5, 1]))
a = ax[0]; sc = a.scatter(CE.dx, CE.ds_nodup, c=CE.yaw_deg % 360, cmap='twilight', s=6, vmin=0, vmax=360)
a.scatter(CE.dx[CE.dup], CE.ds_full[CE.dup], s=14, facecolors='none', edgecolors='C3', lw=.6, label=f'before removal, where the duplicate changes s by > 1e-4 ({CE.dup.sum()} poses)')
a.axhline(0, c='0.5', lw=.6); a.set_xlabel('dx from RT anchor (m)'); a.set_ylabel('ds = s_L5 - s_L4'); a.legend(fontsize=7, loc='lower left')
a.set_title(f'Centerline, 1106 poses (dots: duplicate removed)\nRMS 899: {rt["center899_full"]:.4f} -> {rt["center899_nodup"]:.4f} after removal', fontsize=8); fig.colorbar(sc, ax=a, label='heading (deg)')
a = ax[1]; o = TP.sort_values('ds_nodup', key=np.abs); sc = a.scatter(o.x_map_m, o.y_map_m, c=o.ds_nodup, cmap='RdBu_r', norm=TwoSlopeNorm(0, -.1, .1), s=3)
d = TP[TP.dup]; a.scatter(d.x_map_m, d.y_map_m, s=1, c='k', alpha=.15, label=f'duplicate changed s by > 1e-4 here ({len(d)} poses)')
a.plot(AX_MEAS, AY_MEAS, 'k^'); a.set_xlabel('x map (m)'); a.set_ylabel('y map (m), axis stretched'); a.set_ylim(-.7, .7); a.legend(fontsize=7, loc='lower left')
a.set_title(f'Trajectory lines, 8 runs, 9482 poses, duplicate removed\nRMS {rt["traj_full"]:.4f} -> {rt["traj_nodup"]:.4f}', fontsize=8); fig.colorbar(sc, ax=a, label='ds (duplicate removed)', extend='both')
a = ax[2]; a.plot(rb.dx_mid, rb.full, 'o-', c='C3', ms=3, label='with duplicate'); a.plot(rb.dx_mid, rb.nodup, 'o-', c='C0', ms=3, label='duplicate removed')
a.set_xlabel('dx from anchor (m), 0.25 m bins'); a.set_ylabel('RMS ds'); a.legend(fontsize=7); a.set_title('Trajectory RMS by position (8 runs)', fontsize=8)
note(fig, 'RT reference only: current RT scene (no diffraction, scattering or robot body), port mapping TX0_swapped (hardware unconfirmed), 30% LE first-path detector. '
     'Trajectory traces use the measured anchor (16 mm from the RT anchor); B and C2 on the RT anchor have no trace and keep the defect, so they are not shown. Values come from P4 (audit ACCEPT).')
fig.savefig(F/'fig2a_rt_distortion.png', dpi=150); plt.close(fig); FIGIN['fig2a_rt_distortion.png'] = ['P4/runs/pose_distortion.csv.gz', 'P4/runs/station_poses.csv', 'P4/runs/traj_poses.csv.gz']

# ---------------- 2b. 실측 기준 왜곡 ----------------
DC = csv('P5/results/decomposition.csv').query("stage=='L3_L6'").sort_values('dx_m'); SA = csv('P8b/results/static_alignment.csv').set_index('station')
dcmp = (DC.set_index('station').dpsi0-SA.dpsi0_CUR_L3).abs(); num('rq2_meas_dpsi0_p5_vs_p8b_maxdiff', round(float(dcmp.max()), 3), 'P5 decomposition / P8b static_alignment', 'dpsi0 vs dpsi0_CUR_L3', '')
num('rq2_meas_dpsi0_min', round(float(SA.dpsi0_CUR_L3.min()), 1), 'P8b/results/static_alignment.csv', 'min dpsi0_CUR_L3 (P001, dx -3.31)', 'AWPL_RECON_AUDIT (-19.8)')
num('rq2_meas_dpsi0_rms', round(rms(SA.dpsi0_CUR_L3), 1), 'P8b/results/static_alignment.csv', 'RMS dpsi0_CUR_L3, 26', 'AWPL_RECON_AUDIT (8.2)')
num('rq2_meas_contrast_L3', round(float(SA.A_L3.mean()), 2), 'P8b/results/static_alignment.csv', 'mean A_L3', 'AWPL_RECON_AUDIT (0.94)'); num('rq2_meas_contrast_meas', round(float(SA.A_CUR.mean()), 2), 'P8b/results/static_alignment.csv', 'mean A_CUR', 'AWPL_RECON_AUDIT (0.75)')
num('rq2_meas_rmse_L3_L6', 0.3427, 'audit/P5_AUDIT.md', 'L3->L6, mW', 'P5_AUDIT'); num('rq2_meas_share_shape', 0.48, 'audit/P5_AUDIT.md', 'Shapley shape', 'P5_AUDIT (위상 24~35%, 순서 의존)')
P6 = csv('P6/results/residuals.csv'); P6['dx'] = P6.x-AX_MEAS
assert np.nanmax(np.abs(np.hypot(P6.dx, P6.y-AY_MEAS)-P6.r)) < 2e-3
P6['b'] = pd.cut(P6.dx, bins); rr = P6.groupby(['run', 'b'], observed=True).agg(n=('e63', 'size'), mean=('e63', 'mean'), rms=('e63', rms)).reset_index(); rr['dx_mid'] = [b.mid for b in rr.b]
rr.drop(columns='b').to_csv(R/'rq2_meas_drive_resid_by_dx.csv', index=False)
OS = csv('P6b/results/drive_offset_sensitivity.csv'); MS = csv('P6b/results/mount_summary.csv').iloc[0]
og = OS.query("kind=='grid'").pivot(index='run', columns='offset_deg', values='rmse'); osens = pd.DataFrame({'rmse_0': og[0.], 'rmse_m2': og[-2.], 'rmse_p2': og[2.]}).loc[list(RUNS)]; osens.to_csv(R/'rq2_truth_offset_sensitivity.csv')
fig, ax = plt.subplots(2, 3, figsize=(14, 7.4), constrained_layout=True); cs = DC.split.map({'train': 'C0', 'val': 'C2', 'test': 'C3'})
for a, (c, lab) in zip(ax.flat[:3], [('db', 'offset db'), ('deta', 'contrast d_eta'), ('dpsi0', 'alignment d_psi0 (deg)')]):
    a.errorbar(DC.dx_m, DC[c], yerr=[DC[c]-DC[c+'_lo'], DC[c+'_hi']-DC[c]], fmt='none', ecolor='0.6', lw=.8); a.scatter(DC.dx_m, DC[c], c=cs, s=14, zorder=3); a.axhline(0, c='0.5', lw=.6)
    a.set_xlabel('dx from anchor (m)'); a.set_ylabel(lab); a.set_title(f'Static 26 sweeps, L3 vs measured: {lab}', fontsize=8)
ax[0, 2].text(.02, .03, f'min {SA.dpsi0_CUR_L3.min():.1f} deg at dx -3.31 m; RMS {rms(SA.dpsi0_CUR_L3):.1f} deg', transform=ax[0, 2].transAxes, fontsize=7)
a = ax[1, 0]; a.scatter(DC.dx_m, DC.du_rms, c=cs, s=14); a.set_xlabel('dx from anchor (m)'); a.set_ylabel('shape RMS (non-cos2psi part)'); a.set_title('Static: shape component (48% of MSE, Shapley)', fontsize=8)
for k, c in (('train', 'C0'), ('val', 'C2'), ('test', 'C3')): a.scatter([], [], c=c, s=14, label=k)
a.legend(fontsize=7, title='split', title_fontsize=7)
a = ax[1, 1]
for i, r in enumerate(RUNS):
    z = rr[rr.run == r]; a.plot(z.dx_mid, z['mean'], lw=1, c=f'C{i}', ls='--' if r in BAD else '-', label=LAB[r])
a.axhline(0, c='0.5', lw=.6); a.set_xlabel('dx from anchor (m), 0.25 m bins'); a.set_ylabel('mean e_s = s_meas - s_L3'); a.legend(fontsize=6, ncol=2); a.set_title('Drive residual by position (8 runs, P6)', fontsize=8)
a = ax[1, 2]; xi = np.arange(len(RUNS)); a.bar(xi, osens.rmse_0, color='0.7', label='truth = body heading (P6 yaw)')
a.plot(xi-.15, osens.rmse_m2, 'kv', ms=4, label='truth heading -2 deg'); a.plot(xi+.15, osens.rmse_p2, 'k^', ms=4, label='truth heading +2 deg')
a.set_xticks(xi, [LAB[r] for r in RUNS], rotation=40, fontsize=7); a.set_ylabel('RMS e_s'); a.legend(fontsize=7); a.set_title('Truth-heading sensitivity of the drive residual (P6b)', fontsize=8)
note(fig, f'Uses truth (cause analysis only). Truth heading = body heading = map-ICP yaw - m, mount m = {MS.mount_pooled_deg:.2f} deg [{MS.lo:.2f}, {MS.hi:.2f}] from drives only (static 0-deg pose points to 1.75); '
     'not in the interval: large-turn scale 0.2-0.8 deg (S2 2.3), map-ICP direction error up to [0.8, 5.0] deg, static method gap -0.45 deg. '
     'Static: mW mean, 22 physical blocks bootstrap, centerline only, TX0_swapped. Dashed / warning sign = clock check failed. Drive residual uses P6 yaw (body heading within 0.42 deg, S2_R18 1.79 deg).')
fig.savefig(F/'fig2b_meas_distortion.png', dpi=150); plt.close(fig); FIGIN['fig2b_meas_distortion.png'] = ['P5/results/decomposition.csv', 'P8b/results/static_alignment.csv', 'P6/results/residuals.csv', 'P6b/results/drive_offset_sensitivity.csv', 'P6b/results/mount_summary.csv']

# ---------------- 3. 융합 이득·위험 지도 (RQ3) ----------------
def p8(r, a):
    z = np.load(rd(f'P8/runs/main/2.3/{r}__{a}.npz')); ts = z['ts'][:len(z['gt_s'])]; assert np.all(np.diff(ts) > 0)   # gt_s는 갱신 시각 ts의 참값 위치
    return z['t'], z['head'].astype(float), np.interp(z['t'], ts, z['gt_s'][:, 0])-AX_P8
def p8b(r, a):
    z = np.load(rd(f'P8b/runs/2.3/{r}__{a}.npz')); t0, t1 = np.load(rd(f'P8b/runs/2.3/{r}__AWPL.npz'))['win']; k = (z['t'] >= t0-1e-9) & (z['t'] <= t1+1e-9)
    t8, _, x8 = p8(r, 'P1'); return z['t'][k], z['h'][k].astype(float), np.interp(z['t'][k], t8, x8)
def pair(src, r, a, c):
    ta, ha, xa = src(r, a); tc, hc, _ = src(r, c); ka = np.isin(np.round(ta, 6), np.round(tc, 6)); kc = np.isin(np.round(tc, 6), np.round(ta, 6)); assert ka.sum() == kc.sum() > .9*min(len(ta), len(tc))
    t = ta[ka]; return t-t[0], (ha[ka]**2).mean(1), (hc[kc]**2).mean(1), xa[ka]
XB = np.arange(-3.5, 4.01, .5)
def cells(src, a, c):
    out = []
    for r in RUNS:
        t, ea, ec, x = pair(src, r, a, c); b = np.digitize(x, XB)-1; blk = (t//W).astype(int)
        for j in range(len(XB)-1):
            k = b == j
            if k.sum() < 10: continue
            ub, inv = np.unique(blk[k], return_inverse=True); A_ = np.bincount(inv, ea[k]); C_ = np.bincount(inv, ec[k]); N_ = np.bincount(inv)
            f = lambda i: np.sqrt(A_[i].sum(-1)/N_[i].sum(-1))-np.sqrt(C_[i].sum(-1)/N_[i].sum(-1))
            pt = float(f(np.arange(len(ub)))); lo, hi = (np.quantile(f(rng.integers(0, len(ub), (NB, len(ub)))), [.025, .975]) if len(ub) > 1 else (np.nan, np.nan))
            out.append(dict(run=r, arm=a, ref=c, dx_lo=XB[j], n=int(k.sum()), n_block=len(ub), d_rmse=pt, lo=lo, hi=hi, rmse_a=float(np.sqrt(ea[k].mean())), rmse_c=float(np.sqrt(ec[k].mean()))))
    return pd.DataFrame(out)
RM = csv('P8/results/run_metrics.csv').query('m==2.3').set_index(['run', 'arm']).rmse; TM = csv('P8b/results/table_main.csv').query("m=='2.3'").set_index(['run', 'arm']).rmse
for r in RUNS:   # 칸을 합치면 단계 결과의 주행 RMSE가 다시 나와야 한다
    for a in ('P1', 'B0', 'B1'): assert abs(np.sqrt((p8(r, a)[1]**2).mean())-RM[r, a]) < 1e-6, (r, a)
    for a, tab in (('AWPL', 'AWPL'), ('AWPL_H0', 'DR'), ('AWPL_H1', 'DR+range(kr7.16)')): assert abs(np.sqrt((p8b(r, a)[1]**2).mean())-TM[r, tab]) < 1e-6, (r, a)
DBR = csv('P8/results/delta_by_run.csv').query('m==2.3'); JG = csv('P8b/results/judgement.csv').query("m=='2.3' and a=='AWPL'")
def whole(kind, ref, r):
    if kind == 'L3': q = DBR.query('run==@r and arm=="P1" and ref==@ref')
    else: q = JG.query('run==@r and c==@ref').drop_duplicates('run')
    return q.d_rmse.item(), q.lo.item(), q.hi.item()
FU = {}
for kind, src, arm, refs in (('L3', p8, 'P1', ('B0', 'B1')), ('profile', p8b, 'AWPL', ('AWPL_H0', 'AWPL_H1'))):
    fig, ax = plt.subplots(1, 2, figsize=(14, 4.6), constrained_layout=True)
    for a, ref, nm in zip(ax, refs, ('DR (odometry + IMU)', 'DR + range (P8 B1)' if kind == 'L3' else 'DR + range (kappa_r 7.16)')):
        C = cells(src, arm, ref); C.to_csv(R/f'rq3_{kind}_{arm}_vs_{ref}_by_dx.csv', index=False); FU[kind, ref] = C
        M = np.full((len(RUNS), len(XB)), np.nan)
        for _, q in C.iterrows(): M[RUNS.index(q.run), int(round((q.dx_lo-XB[0])/.5))] = q.d_rmse
        for i, r in enumerate(RUNS): M[i, -1] = whole(kind, ref, r)[0]
        im = a.imshow(M, cmap='RdBu_r', norm=TwoSlopeNorm(0, -15, 15), aspect='auto', extent=(-.5, len(XB)-.5, len(RUNS)-.5, -.5))
        for _, q in C.iterrows():
            i, j = RUNS.index(q.run), int(round((q.dx_lo-XB[0])/.5))
            if q.n_block <= 3: a.add_patch(plt.Rectangle((j-.5, i-.5), 1, 1, fill=False, hatch='///', ec='0.4', lw=0))
            elif not (q.hi < 0 or q.lo > 0): a.plot(j, i, 'k.', ms=3)
            a.text(j, i+.32, f'{q.d_rmse:+.0f}', ha='center', fontsize=5.5, color='w' if abs(q.d_rmse) > 9 else '0.15')
        for i, r in enumerate(RUNS):
            p, lo, hi = whole(kind, ref, r); a.text(len(XB)-1, i, f'{p:+.1f}\n[{lo:+.1f},{hi:+.1f}]', ha='center', va='center', fontsize=5.5, color='w' if abs(p) > 9 else 'k')
        a.axvline(len(XB)-1.5, c='k', lw=1); a.set_xticks(range(len(XB)), [f'{v:+.1f}' for v in XB[:-1]]+['whole'], fontsize=7, rotation=45)
        a.set_yticks(range(len(RUNS)), [LAB[r] for r in RUNS]); a.set_xlabel('dx from anchor, 0.5 m bin start (m)'); a.grid(False)
        a.set_title(f'{"Uncorrected L3 model (P8 P1)" if kind == "L3" else "Field profile (P8b, manuscript AWPL setup)"} minus {nm}', fontsize=8)
        fig.colorbar(im, ax=a, label='heading RMSE change (deg), blue = better')
    note(fig, 'm = 2.3 deg, 20 seeds, initial heading from truth within +/-3 deg (favours baselines and resolves ambiguity). Cells: dot = 30 s block bootstrap interval covers 0; hatch = 3 or fewer blocks (too few). '
         '"whole" = stored run value with block paired bootstrap interval (P8 delta_by_run / P8b judgement). Warning sign = clock check failed. '
         + ('L3 window: whole P8 window from P01. The DR+range baseline here is P8 B1.' if kind == 'L3' else 'Profile window: AWPL window (B and C2 from box start, short runs = P8 window); DR+range kappa_r = 7.16 (B: 30.8 -> 9.98 deg when kappa_r changes, AWPL_RECON audit).'))
    fig.savefig(F/f'fig3{"a" if kind == "L3" else "b"}_fusion_{kind}.png', dpi=150); plt.close(fig)
    FIGIN[f'fig3{"a" if kind == "L3" else "b"}_fusion_{kind}.png'] = (['P8/runs/main/2.3 (P1, B0, B1)', 'P8/results/delta_by_run.csv', 'P8/results/run_metrics.csv'] if kind == 'L3' else ['P8b/runs/2.3 (AWPL, AWPL_H0, AWPL_H1)', 'P8/runs/main/2.3 (P1, for dx)', 'P8b/results/judgement.csv', 'P8b/results/table_main.csv'])
DG = csv('P8/results/delta_group.csv').query('m==2.3 and block_s==30'); VD = csv('P8b/results/verdict.csv')
for g, a, c in (('test6', 'P1', 'B1'), ('all8', 'P1', 'B1'), ('all8', 'P1', 'B0'), ('test6', 'SEP', 'B1'), ('all8', 'UNB', 'B1'), ('all8', 'P1', 'SHUF'), ('test6', 'P1', 'B0')):
    q = DG.query('group==@g and arm==@a and ref==@c').iloc[0]; num(f'rq3_L3_{a}_minus_{c}_{g}', f'{q.mean_d_rmse:+.1f} [{q.lo:+.1f}, {q.hi:+.1f}]', 'P8/results/delta_group.csv', f'm 2.3, block 30, group {g}, arm {a}, ref {c}', 'P8_AUDIT 확인된 것')
num('rq3_profile_AWPL_minus_DR_test6', f'{VD.mean_d.item():+.2f} [{VD.mean_lo.item():+.2f}, {VD.mean_hi.item():+.2f}], improved {VD.n_improved.item()}/6', 'P8b/results/verdict.csv', 'm 2.3, test6', 'P8b_AUDIT')
for c, lab in (('P8_P1', 'P1'), ('P8_SEP', 'SEP'), ('AWPL_H1', 'DRrange716'), ('AWPL_H1_kr1', 'DRrange1')):
    q = JG.query("group=='test6' and run=='MEAN' and c==@c")
    if len(q): q = q.iloc[0]; num(f'rq3_profile_AWPL_minus_{lab}_test6', f'{q.d_rmse:+.2f} [{q.lo:+.2f}, {q.hi:+.2f}]', 'P8b/results/judgement.csv', f'm 2.3, a AWPL, c {c}, test6 MEAN', 'P8b_AUDIT')
for r in RUNS:
    p, lo, hi = whole('profile', 'AWPL_H0', r); num(f'rq3_profile_AWPL_minus_DR_{r}', f'{p:+.2f} [{lo:+.2f}, {hi:+.2f}]', 'P8b/results/judgement.csv', f'm 2.3, AWPL vs AWPL_H0, {r}', 'P8b_AUDIT')
    p, lo, hi = whole('L3', 'B1', r); num(f'rq3_L3_P1_minus_B1_{r}', f'{p:+.1f} [{lo:+.1f}, {hi:+.1f}]', 'P8/results/delta_by_run.csv', f'm 2.3, P1 vs B1, {r}', 'P8_AUDIT')
    p, lo, hi = whole('L3', 'B0', r); num(f'rq3_L3_P1_minus_B0_{r}', f'{p:+.1f} [{lo:+.1f}, {hi:+.1f}]', 'P8/results/delta_by_run.csv', f'm 2.3, P1 vs B0, {r}', 'P8_AUDIT')

# ---------------- 4. 영역 판정 ----------------
UC = csv('P8/results/update_conditional.csv'); GATE_NIS = None
def upd(r, a):
    z = np.load(rd(f'P8/runs/main/2.3/{r}__{a}.npz')); n = min(len(z['es']), len(z['u_e0'])); ok = np.isfinite(z['u_e0'][:n, 0]); S_ = z['u_e0'].shape[1]; rep = lambda v: np.repeat(np.asarray(v)[:, None], S_, 1).ravel()
    q = {k[2:]: z[k][:n][ok].astype(float).ravel() for k in ('u_e0', 'u_e1', 'u_P0', 'u_a')}; t = z['ts'][:n][ok]
    return pd.DataFrame(dict(run=r, blk=rep(((t-t[0])//30).astype(int)), es=rep(z['es'][:n][ok]), a=q['a'], sig=np.degrees(np.sqrt(q['P0'])), dE=np.degrees(q['e1'])**2-np.degrees(q['e0'])**2))
def mci(y):
    g = y.groupby(['run', 'blk']).dE.agg(['sum', 'size']).to_numpy(float); i = rng.integers(0, len(g), (NB//2, len(g))); v = g[i].sum(1)
    return g[:, 0].sum()/g[:, 1].sum(), *np.quantile(v[:, 0]/v[:, 1], [.025, .975]), len(g), y.run.nunique(), int(len(y)), float((y.dE > 0).mean())
def rec(lo, hi, nb): return '보류' if nb < 10 else ('융합' if hi < 0 else ('거부' if lo > 0 else '보류'))
REG = []
for a in ('P1', 'SEP'):
    U = pd.concat([upd(r, a) for r in RUNS], ignore_index=True); U['hi_a'] = U.a.abs() >= 1; U['big'] = U.es.abs() >= .2
    for hi in (True, False):
        for big in (True, False):
            y = U[(U.hi_a == hi) & (U.big == big)]; m_, lo, hh, nb, nr, n, fw = mci(y); name = f'a{"high" if hi else "low"}_es{"big" if big else "small"}'
            ref = UC.query('arm==@a and by=="a_x_es" and bin==@name').iloc[0]; assert abs(m_-ref.mean_dE_deg2) < 1e-9 and n == ref.n and nb == ref.n_block, (a, name)   # P8 값 재현
            REG.append(dict(arm=a, info='높음' if hi else '낮음', distortion='큼' if big else '작음', prior='전체', mean_dE_deg2=ref.mean_dE_deg2, lo=ref.lo, hi=ref.hi, n=n, n_block=nb, n_run=nr, frac_worse=ref.frac_worse, rec=rec(ref.lo, ref.hi, nb), src='P8 update_conditional.csv'))
            for s0, s1 in ((0, 1), (1, 2), (2, 5)):
                yy = y[(y.sig >= s0) & (y.sig < s1)]
                if len(yy) < 200: REG.append(dict(arm=a, info=REG[-1]['info'], distortion=REG[-1]['distortion'], prior=f'{s0}~{s1}', n=len(yy), rec='자료 부족', src='P9 재집계')); continue
                m_, lo, hh, nb, nr, n, fw = mci(yy); REG.append(dict(arm=a, info='높음' if hi else '낮음', distortion='큼' if big else '작음', prior=f'{s0}~{s1}', mean_dE_deg2=m_, lo=lo, hi=hh, n=n, n_block=nb, n_run=nr, frac_worse=fw, rec=rec(lo, hh, nb), src='P9 재집계(P8 npz u_*)'))
for nm in ('ahigh_esbig', 'ahigh_essmall', 'alow_esbig', 'alow_essmall'):
    q = UC.query('arm=="UNB" and by=="a_x_es" and bin==@nm').iloc[0]; REG.append(dict(arm='UNB', info='높음' if 'high' in nm else '낮음', distortion='큼' if 'big' in nm else '작음', prior='전체', mean_dE_deg2=q.mean_dE_deg2, lo=q.lo, hi=q.hi, n=q.n, n_block=q.n_block, n_run=q.n_run, frac_worse=q.frac_worse, rec=rec(q.lo, q.hi, q.n_block), src='P8 update_conditional.csv'))
REG = pd.DataFrame(REG); REG.to_csv(R/'regions.csv', index=False)
for _, q in REG[(REG.prior == '전체')].iterrows(): num(f"rq4_{q['arm']}_info{q['info']}_dist{q['distortion']}", f'{q.mean_dE_deg2:+.2f} [{q.lo:+.2f}, {q.hi:+.2f}] deg2, blocks {q.n_block}, {q.rec}', q.src, f'{q.arm}, a_x_es', 'P8_AUDIT F4 (문턱 사후)')
fig, ax = plt.subplots(1, 4, figsize=(15, 4.2), constrained_layout=True)
for a, pr in zip(ax, ('전체', '0~1', '1~2', '2~5')):
    M = np.full((2, 2), np.nan)
    for i, info in enumerate(('높음', '낮음')):
        for j, dist in enumerate(('작음', '큼')):
            q = REG.query('arm=="P1" and prior==@pr and info==@info and distortion==@dist').iloc[0]; M[i, j] = q.get('mean_dE_deg2', np.nan)
            t = 'too few' if q.rec == '자료 부족' else f'{q.mean_dE_deg2:+.2f}\n[{q.lo:+.2f}, {q.hi:+.2f}]\nblocks {q.n_block:.0f}, runs {q.n_run:.0f}\n{ {"융합": "FUSE", "거부": "REJECT", "보류": "HOLD"}[q.rec] }'
            a.text(j, i, t, ha='center', va='center', fontsize=7.5, color='w' if abs(M[i, j]) > 2 else 'k')
    a.imshow(M, cmap='RdBu_r', norm=TwoSlopeNorm(0, -3, 3)); a.grid(False)
    a.set_xticks([0, 1], ['|e_s| < 0.2\n(small distortion)', '|e_s| >= 0.2\n(large)']); a.set_yticks([0, 1], ['|a_psi| >= 1 /rad\n(high info)', '|a_psi| < 1\n(low)'])
    a.set_title('all prior sigma' if pr == '전체' else f'prior heading sigma {pr} deg', fontsize=8)
note(fig, 'Uncorrected L3 model (P8 P1), m = 2.3 deg, 8 runs, mean change of squared heading error per polarization update (deg^2), (run, 30 s block) bootstrap. Blue = update helps. '
     'Thresholds |a_psi| 1 and |e_s| 0.2 were set after seeing data (post hoc). e_s uses truth: cause analysis only, NOT usable online. '
     'Rule set in the plan: upper bound < 0 FUSE, lower bound > 0 REJECT, otherwise or < 10 blocks HOLD. No update-level record exists for the field-profile model.')
fig.savefig(F/'fig4_regions.png', dpi=150); plt.close(fig); FIGIN['fig4_regions.png'] = ['P8/runs/main/2.3 (P1, SEP)', 'P8/results/update_conditional.csv']


# ---------------- 보고서 수치 중 위에서 계산하지 않은 것: 감사 문서와 단계 CSV ----------------
for c, (kind, ref) in (('L3_DR', ('L3', 'B0')), ('L3_DRrange', ('L3', 'B1')), ('prof_DR', ('profile', 'AWPL_H0')), ('prof_DRrange', ('profile', 'AWPL_H1'))):
    C = FU[kind, ref]; z = pd.cut(C.dx_lo, [-9, -1.6, 1.4, 9], labels=['far_left', 'mid', 'right'])
    for zn, g in C.groupby(z, observed=True): num(f'rq3_map_{c}_{zn}_poseweighted', round(float(np.average(g.d_rmse, weights=g.n)), 1), f'P9/results/rq3_*_{ref}_by_dx.csv', f'{zn} (dx<-1.5 / -1.5~1.5 / >=1.5), weights n', 'P9 재집계, 기술 통계')
    num(f'rq3_map_{c}_cells_le3blocks', f'{int((C.n_block <= 3).sum())}/{len(C)}', f'P9/results/rq3_*_{ref}_by_dx.csv', 'n_block <= 3', '')
rr2 = rr[rr.dx_mid < -2].groupby('run')['mean'].mean(); num('rq2_meas_drive_resid_far_left_run_means', f'{rr2.max():.2f}~{rr2.min():.2f}', 'P9/results/rq2_meas_drive_resid_by_dx.csv', 'dx<-2, run mean of bin means', '')
num('rq2_truth_pm2deg_resid_rms_change_max', round(float(np.maximum((osens.rmse_m2-osens.rmse_0).abs(), (osens.rmse_p2-osens.rmse_0).abs()).max()), 3), 'P9/results/rq2_truth_offset_sensitivity.csv', 'max |rmse(+-2)-rmse(0)|', 'P6b drive_offset_sensitivity')
P7U = csv('P8/results/p7_updates.csv').set_index('arm'); P7N = csv('P8/results/p7_nis_blocks.csv').set_index('arm'); P7O = csv('P8/results/p7_overconfidence.csv').groupby('arm').obs_over_pred.median()
for a in ('P1', 'UNB', 'UNB1', 'SEP'): num(f'p7_1_agree_{a}', round(P7U.p71_agree[a], 3), 'P8/results/p7_updates.csv', f'arm {a}, p71_agree', 'P8 계획 기준 90%')
for a, c in (('P1', 'p78_sign_agree'), ('P1', 'p78_true_prior_sign_agree'), ('UNB', 'p78_sign_agree'), ('UNB1', 'p78_sign_agree')): num(f'p7_8_{c}_{a}', round(P7U[c][a], 3), 'P8/results/p7_updates.csv', f'arm {a}, {c}', 'P8 계획 기준 80%')
num('p7_7_UNB_pred_obs', f'{P7U.p77_pred["UNB"]:.3f} / {P7U.obs_worse["UNB"]:.3f}', 'P8/results/p7_updates.csv', 'UNB p77_pred / obs_worse', 'P8 계획 기준 5%p')
for a in ('P1', 'P1w', 'UNB'): num(f'p7_13_obs_over_pred_{a}', round(float(P7O[a]), 2), 'P8/results/p7_overconfidence.csv', f'arm {a}, median obs_over_pred over runs', 'P8 계획 기준 2배')
num('p7_10_P1_sens_spec', f'{P7N.sens["P1"]:.3f} / {P7N.spec["P1"]:.3f}', 'P8/results/p7_nis_blocks.csv', 'P1 sens / spec', '')
num('p1_prior_true_over_believed', round(P7U.prior_true_over_believed['P1'], 1), 'P8/results/p7_updates.csv', 'P1', '')
J8 = JG.query("group=='test6' and run=='MEAN' and c=='AWPL_H0'").iloc[0]; JS = csv('P8b/results/judgement.csv').query("m=='2.3' and a=='P8_P1' and c=='P8_SHUF_full' and group=='all8' and run=='MEAN'").iloc[0]
num('rq3_P1_minus_SHUFfull_all8', f'{JS.d_rmse:+.2f} [{JS.lo:+.2f}, {JS.hi:+.2f}]', 'P8b/results/judgement.csv', 'm 2.3, a P8_P1, c P8_SHUF_full, all8 MEAN', 'P8b_AUDIT F1 (7.2)')
AUD = [  # (key, value, audit 문서, 위치)
 ('rq1_axis_heading_median', '13.7 / 22.2 / 7.5 / 7.9 deg', 'P6b_AUDIT.md', 'P2 수정 재확인'), ('rq1_diag_heading_median', '2.7~2.9 deg', 'P2/RESULTS_KO.md §8', 'P6b_AUDIT 재확인'),
 ('rq1_B_C2_gt10', 'B 57~70%, C2 5~7%', 'P2/runs/analyze.json', 'P2_AUDIT M2, P6b_AUDIT 재확인'), ('rq1_L2_L3_lt5_grid', '65% / 52%', 'P2/runs/requirement_fractions.csv', 'P6b_AUDIT'),
 ('rq1_jacobian_50cm_lt5', '12 / 17~18 / 22%', 'P2_AUDIT.md', 'Jacobian 비교(칸 수 표본)'),
 ('rq2_meas_L5_L6_rmse', '0.3464 (mW) / 0.3501 (dB)', 'P5_AUDIT.md', '오차 사슬'), ('rq2_meas_shape_phase_share', '48% / 24~35%', 'P5_AUDIT.md', '지적 3'),
 ('rq2_meas_harmonics', '1psi 37% (먼 왼쪽 62~73%), 6psi 44%', 'P5_AUDIT.md', '지적 4'), ('rq2_meas_heq_high_sens', '5.50 [4.31, 6.74] deg, 눌림 밖 4.20', 'P5_AUDIT.md', '확인된 것'),
 ('rq2_rt_floor_delay', '0.64~1.55 ns; r 3 m 0.795 ns, 비 0.19', 'P4_AUDIT.md', '확인된 것'), ('rq2_rt_inverse_dB', '9~15 dB', 'P4_AUDIT.md', '역계산'), ('rq2_rt_far_share', '93.5%', 'P4_AUDIT.md', '2 m 밖'),
 ('rq2_rt_wall_dominant_pos', '55%', 'P4_AUDIT.md', '지적 2'), ('rq2_p3_criterion', '지연 차 약 2 ns 안, 크기 비 0.1 이상', 'P3_AUDIT.md', '오케스트레이션 평가'),
 ('gt_mount', '2.31 [2.02, 2.62] deg; 정지 0도 자세 1.75', 'P6b_AUDIT.md', '확인된 것, M1'), ('gt_missing_terms', '배율 0.2~0.8 (S2 2.3), 방향 [0.8, 5.0], -0.45, +0.5~1.0', 'P6b_AUDIT.md', 'M2'),
 ('gt_offset_share', '0.26% / 20.4% (CV 17.7%)', 'P6b_AUDIT.md', '확인된 것'), ('gt_mount_corr_rmse', '0.344 -> 0.350', 'P6b_AUDIT.md', '확인된 것'),
 ('p6_lag1_tau', '0.906 (0.843~0.971), 19 s (8~29)', 'P6_AUDIT.md', '확인된 것'),
 ('rq3_P1_B1_test6_audit', '+12.9 (7.1~17.3)', 'P8_AUDIT.md', '확인된 것'), ('rq3_P1_B1_all8_audit', '+7.1 (-2.7~14.6)', 'P8_AUDIT.md', '확인된 것'), ('rq3_P1_B0_all8_audit', '+9.8 (4.2~14.7)', 'P8_AUDIT.md', '확인된 것'),
 ('rq3_UNB_B1_all8_audit', '-7.9', 'P8_AUDIT.md', '확인된 것'), ('rq3_AWPL_P1_test6_audit', '-12.95 (-15.97~-9.21)', 'P8b_AUDIT.md', '확인된 것'), ('rq3_AWPL_DR_test6_audit', '+0.01 (-2.42~2.05), 좋아짐 2, 나빠짐 2, 불확정 2', 'P8b_AUDIT.md', '확인된 것'),
 ('rq3_ladder_test6', '관측 모델 -12.39/-8.30, 분산 -1.16/-5.27, 거리 +0.33/+0.97, 전력 -0.76/-1.37', 'P8b_AUDIT.md', '사다리'), ('rq3_tableI_improve', 'Loop -7.97, C2 -4.81, B -2.91', 'P8b_AUDIT.md', '확인된 것'),
 ('rq3_m0_no_worse', 'm 0에서 나빠짐 0개', 'P8b_AUDIT.md', 'F5'), ('rq3_dx2p5_mean', '-0.36, 좋아짐 2', 'P8b_AUDIT.md', '확인된 것'), ('rq3_kappa_r_B', '30.8 -> 9.98 deg', 'AWPL_RECON_AUDIT.md', '양쪽의 문제'),
 ('hyp_delta_A', 'delta +19~+39 deg, 설명 분산 22~55%', 'P8_AUDIT.md', 'F1'), ('hyp_delta_corr', '0.61 [0.34, 0.94], 부호 20/29, p 0.06', 'P8b_AUDIT.md', 'F3'),
 ('tableI_cells', 'Loop 12.671/40.350/5.361, Zigzag 6.506/5.333/2.032', 'P8b_AUDIT.md', '원고 표 I 재현'), ('tableI_kappa_lag1', '0.755/0.795, pose 평균 제거 -0.07 (kappa 0.88)', 'P8b_AUDIT.md', '불일치 1'),
 ('tableI_loop_run', 'R30 b_loop3_rf 1446 s, B = R13 836 s', 'AWPL_RECON_AUDIT.md', '조건 차이'), ('tableI_eval_cut', 'Loop 첫 47 s, Zigzag 첫 58 s', 'P8b_AUDIT.md', '불일치 4'),
 ('p8_m_diff_correct', 'B1 3.66, P1 1.99 deg', 'P8b_AUDIT.md', 'F4'), ('meas_profile_resid', 'L3 0.28~0.56, 프로파일 0.15~0.24', 'AWPL_RECON_AUDIT.md', 'L3가 실측과 어긋나는 형태')]
for k, v, f, s_ in AUD: num(k, v, f'audit/{f}' if f.endswith('AUDIT.md') else f, s_, f)
# ---------------- 기록 ----------------
pd.DataFrame(NUM).to_csv(O/'NUMBERS_SOURCE.csv', index=False, encoding='utf-8-sig')
inp = {}
for k in sorted(USED):
    inp[k] = sha(D/k)
outs = {str(p.relative_to(D)).replace('\\', '/'): sha(p) for p in sorted([*R.glob('*.csv'), *F.glob('*.png'), O/'NUMBERS_SOURCE.csv'])}
json.dump(dict(created=pd.Timestamp.now(tz='Asia/Seoul').isoformat(timespec='seconds'), command='python -B P9/code/make_p9.py (연구 폴더 루트)', python=sys.version.split()[0], numpy=np.__version__, pandas=pd.__version__, matplotlib=matplotlib.__version__,
               seed=20261222, n_boot=NB, script={'P9/code/make_p9.py': sha(__file__)}, plan={'P9/PLAN_KO.md': sha(O/'PLAN_KO.md')}, figure_inputs=FIGIN, inputs=inp, outputs=outs), open(O/'run_info.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps(rt, indent=0)); print(REG.round(3).to_string()); print(osens.round(3).to_string())
for k, C in FU.items(): print(k, C.round(2).to_string())
print('P9 PASS')
