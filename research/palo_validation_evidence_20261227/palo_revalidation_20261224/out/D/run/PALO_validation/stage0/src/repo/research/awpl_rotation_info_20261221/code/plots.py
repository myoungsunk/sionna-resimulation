"""Figures from results/. usage: python -B code/plots.py"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *

R, FIG = HERE / 'results', HERE / 'figures'; FIG.mkdir(exist_ok=True)
mpl.rcParams.update({'font.size': 8, 'axes.labelsize': 8, 'axes.titlesize': 8, 'legend.fontsize': 7, 'figure.dpi': 150,
                     'axes.grid': True, 'grid.color': '#e6e6e6', 'grid.linewidth': 0.4, 'savefig.bbox': 'tight'})
RED, BLUE, GREY, GREEN = '#C00000', '#1F4E9A', '#7F7F7F', '#2E7D32'
COL = {'Loop': RED, 'Zigzag': BLUE, 'B': GREY}


def save(fig, name):
    fig.savefig(FIG / f'{name}.png', dpi=200); fig.savefig(FIG / f'{name}.pdf'); plt.close(fig)


def fold(a):
    a = np.asarray(a) % 90.0; return np.minimum(a, 90 - a)


# 1. maps (simulation, LoS FFD)
S = pd.read_csv(R / 'sim_map_summary.csv'); E = pd.read_csv(R / 'meas_drive_epochs.csv.gz')
dxs, dys = np.sort(S.dx_m.unique()), np.sort(S.dy_m.unique())
def grid(col): return S.pivot(index='dy_m', columns='dx_m', values=col).loc[dys, dxs].values
fig, ax = plt.subplots(3, 1, figsize=(7.0, 6.2), sharex=True)
for a, col, lab, cm, vr in [(ax[0], 'sigma_delta_1upd_deg', 'σ_δ per update, heading-avg (deg)', 'viridis_r', (20, 42)),
                            (ax[1], 'info_ratio_rot_over_psi', 'I_rot / I_ψ (heading-avg)', 'RdBu_r', (0.6, 1.4)),
                            (ax[2], 'rms_s180_diff', 'rms Δs for 180° global rotation', 'magma_r', (0, 0.35))]:
    im = a.pcolormesh(dxs, dys, grid(col), cmap=cm, vmin=vr[0], vmax=vr[1], shading='nearest')
    fig.colorbar(im, ax=a, pad=0.01).set_label(lab)
    for r in ('Loop', 'Zigzag'):
        q = E[E.route == r]; a.plot(q.dx, q.dy, lw=0.3, color='k' if r == 'Loop' else 'w', alpha=0.6)
    a.plot(0, 0, 'k^', ms=5); a.set_ylabel('y − y_a (m)'); a.set_aspect('equal')
ax[0].set_title('[SIM, LoS FFD] rotation information per update (C6 R_ss); Loop black, Zigzag white')
ax[-1].set_xlabel('x − x_a (m)')
save(fig, 'sim_rotation_info_maps')

# 2. sensitivity vs heading at sample positions (simulation)
G = pd.read_csv(R / 'sim_grid_los.csv.gz')
fig, ax = plt.subplots(2, 3, figsize=(7.2, 4.4), sharey=True, gridspec_kw=dict(hspace=0.45))
for a, (dx, dy) in zip(ax.ravel(), [(0.0, 0.0), (1.0, 0.0), (3.0, 0.0), (-3.0, 0.0), (1.0, 0.4), (-2.0, -0.4)]):
    q = G[np.isclose(G.dx_m, dx) & np.isclose(G.dy_m, dy)].sort_values('psi_deg')
    a.plot(q.psi_deg, q.ds_dpsi, color=GREY, label='∂s/∂ψ (heading only)'); a.plot(q.psi_deg, q.Hs_g, color=RED, label='H_s g (global rotation)')
    a.plot(q.psi_deg, q.ds_dphi_tangential, color=BLUE, lw=0.8, ls='--', label='tangential term')
    a.axhline(0, color='k', lw=0.4); a.set_xticks(range(0, 361, 90)); a.set_title(f'dx {dx:+.1f} m, dy {dy:+.1f} m')
for a in ax[1]: a.set_xlabel('heading ψ (deg)')
for a in ax[:, 0]: a.set_ylabel('sensitivity (1/rad)')
ax[0, 0].legend(loc='lower left', fontsize=6); fig.suptitle('[SIM, LoS FFD] independent heading vs global-rotation sensitivity', y=1.0)
save(fig, 'sim_sensitivity_vs_heading')

# 3. information vs heading offset from the corridor axis
Hb = pd.read_csv(R / 'heading_bins.csv'); Hb = Hb[Hb.zone == 'all']
fig, ax = plt.subplots(1, 2, figsize=(7.0, 2.6))
mid = lambda q: (q.off_axis_lo_deg + q.off_axis_hi_deg) / 2
q = Hb[Hb.source == 'sim_LoS_grid']; ax[0].plot(mid(q), q.mean_I_rot, 'k-o', ms=3, label='SIM LoS grid (|dy|≤0.6 m)')
for r in ('Loop', 'Zigzag', 'B'):
    q = Hb[(Hb.source == 'meas_M4_drive') & (Hb.route == r)]; ax[0].plot(mid(q), q.mean_I_rot, '-o', ms=3, color=COL[r], label=f'MEAS M4 {r}')
    ax[1].bar(mid(q) + {'Loop': -2, 'Zigzag': 0, 'B': 2}[r], q.time_frac, width=2, color=COL[r], label=r)
ax[0].set_xlabel('heading offset from nearest corridor axis (deg)'); ax[0].set_ylabel('mean I_rot per update (1/rad²)'); ax[0].legend(fontsize=6)
ax[1].set_xlabel('heading offset from nearest corridor axis (deg)'); ax[1].set_ylabel('fraction of drive epochs'); ax[1].legend(fontsize=6)
save(fig, 'info_vs_heading_offset')

# 4. drives: cumulative CRLB and rotation pull in 60 s windows
W = pd.read_csv(R / 'meas_drive_windows_60s.csv')
fig, ax = plt.subplots(2, 1, figsize=(7.0, 4.8), sharex=False, gridspec_kw=dict(hspace=0.45))
for r in ('Loop', 'Zigzag', 'B'):
    q = E[E.route == r]
    ax[0].plot(q.t, np.degrees(1 / np.sqrt(np.cumsum(q.Hg_M4 ** 2 / q.R))), color=COL[r], label=f'{r} MEAS M4 (filter model)')
    ax[0].plot(q.t, np.degrees(1 / np.sqrt(np.cumsum(q.Hg_LoS ** 2 / q.R))), color=COL[r], ls=':', label=f'{r} SIM LoS')
    w = W[W.route == r]; ax[1].errorbar(w.t_start_s + 30, w.rotation_pull_M4_deg, yerr=w.sigma_delta_window_M4_deg, fmt='o', ms=3, color=COL[r], lw=0.6, label=r)
ax[0].set_yscale('log'); ax[0].set_ylabel('σ_δ from all s updates so far (deg)'); ax[0].set_xlabel('elapsed (s)'); ax[0].legend(fontsize=6, ncol=3)
ax[0].set_title('Rotation CRLB from s alone (range contributes 0: H_r g = 0)')
ax[1].axhline(0, color='k', lw=0.4); ax[1].set_ylabel('rotation pull of residuals (deg)'); ax[1].set_xlabel('window centre (s)'); ax[1].legend(fontsize=6)
ax[1].set_title('[MEAS] global rotation preferred by s − h_M4 in 60 s windows (bars: window CRLB)')
save(fig, 'drive_crlb_and_pull')

# 5. ambiguity function
A = pd.read_csv(R / 'meas_drive_ambiguity.csv')
fig, ax = plt.subplots(1, 2, figsize=(7.0, 2.6))
for r in ('Loop', 'Zigzag', 'B'):
    q = A[A.route == r]
    ax[0].plot(q.delta_deg, q.dJ_M4_meas - q.dJ_M4_meas.min(), color=COL[r], label=f'{r} MEAS M4')
    ax[0].plot(q.delta_deg, q.J_LoS_noisefree, color=COL[r], ls=':', label=f'{r} SIM LoS (noise free)')
    z = q[q.delta_deg.abs() <= 20]; ax[1].plot(z.delta_deg, z.dJ_M4_meas - z.dJ_M4_meas.min(), color=COL[r], label=r)
ax[0].set_yscale('symlog', linthresh=10); ax[0].set_xlabel('global rotation δ about the anchor (deg)'); ax[0].set_ylabel('ΔJ = Σ (s − h)²/R'); ax[0].legend(fontsize=5.5)
ax[1].set_xlabel('δ (deg)'); ax[1].set_ylabel('ΔJ (MEAS M4, min = 0)'); ax[1].set_title('zoom: minimum location'); ax[1].legend(fontsize=6)
save(fig, 'drive_ambiguity_function')

# 6. multipath: on-axis RT parameters and place bins
C = pd.read_csv(R / 'sim_frame_check_vs_rt_los.csv'); P = pd.read_csv(R / 'place_pull_bins.csv')
fig, ax = plt.subplots(1, 3, figsize=(7.2, 2.6))
ax[0].plot(C.dx_m, C.rt_los_fit_eta, 'k-', label='RT LoS'); ax[0].plot(C.dx_m, C.ffd_los_eta, 'k:', label='FFD LoS model')
ax[0].plot(C.dx_m, C.rt_fp_all_eta, color=BLUE, label='RT all paths, first path'); ax[0].plot(C.dx_m, C.rt_total_all_eta, color=GREY, label='RT all paths, total power')
ax[0].plot(C.dx_m, C.meas_eta, 'o', ms=2.5, color=RED, label='MEAS station fit'); ax[0].set_ylabel('contrast η'); ax[0].set_xlabel('d (m)'); ax[0].legend(fontsize=5.5)
ax[1].plot(C.dx_m, C.rt_los_fit_psi0_deg, 'k-'); ax[1].plot(C.dx_m, C.ffd_los_psi0_deg, 'k:'); ax[1].plot(C.dx_m, C.rt_fp_all_psi0_deg, color=BLUE)
ax[1].plot(C.dx_m, C.rt_total_all_psi0_deg, color=GREY); ax[1].plot(C.dx_m, C.meas_psi0_deg, 'o', ms=2.5, color=RED); ax[1].set_ylabel('alignment ψ0 (deg)'); ax[1].set_xlabel('d (m)')
q = P[(P.J_rot_M4 >= 50)]
for r in ('Loop', 'Zigzag', 'B'):
    z = q[q.route == r]; ax[2].errorbar(z.dx_lo_m + 0.25 + np.where(z.lane == '+y', 0.06, -0.06), z.pull_meas_deg,
                                         yerr=[z.pull_meas_deg - z.pull_meas_ci95_lo, z.pull_meas_ci95_hi - z.pull_meas_deg], fmt='o', ms=3, color=COL[r], lw=0.6, label=f'MEAS {r}')
z = q[q.pull_RTcal_deg.notna()]; ax[2].plot(z.dx_lo_m + 0.25, z.pull_RTcal_deg, 'x', color=GREEN, ms=4, label='RT station model off-axis')
ax[2].plot(z.dx_lo_m + 0.25, z.pull_RT_multipath_deg, 's', color='k', ms=2.5, label='RT multipath (first path)')
ax[2].axhline(0, color='k', lw=0.4); ax[2].set_xlabel('x − x_a bin centre (m)'); ax[2].set_ylabel('rotation pull (deg)'); ax[2].legend(fontsize=5)
ax[2].set_title('bins with J ≥ 50')
save(fig, 'multipath_and_place_pull')
print('figures written')
