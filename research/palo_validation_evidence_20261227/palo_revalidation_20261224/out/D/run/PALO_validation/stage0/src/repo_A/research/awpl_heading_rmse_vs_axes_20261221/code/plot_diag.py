"""Diagnostic figures, one per drive: rows = diagnostics, columns = H0 / H1 / H2 (same seeds, start and data).
Reads results/diag/ (run_diag.py) and results/epochs_*.csv. Usage: python -B code/plot_diag.py"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent.parent
DIAG = HERE / 'results' / 'diag'
FIG = HERE / 'figures' / 'diag'; FIG.mkdir(parents=True, exist_ok=True)
ROUTES = [('Loop', 'Loop (R30 b_loop3), paper'), ('Zigzag', 'Zigzag (C2), paper'), ('B', 'B (R13 b_loop3), supplementary')]
ARMS = [('H0', 'H0 DR'), ('H1', 'H1 DR + range'), ('H2', 'H2 DR + range + dual-LP')]
C = {'H0': '#6b6b6b', 'H1': '#257de0', 'H2': '#d6402a'}
EA, EB = '#8a5cc2', '#1f8a4c'      # e_alpha, e_beta lines (e_psi uses the arm colour)
D_NEAR = 0.5
plt.rcParams.update({'font.size': 7.5, 'font.family': 'serif', 'axes.spines.top': False, 'axes.spines.right': False})
ROWS = ['Heading error e_psi (deg)\nvs time', 'Heading error e_psi (deg)\nvs distance', 'Range residual (m)',
        'K_psi,r (deg/m)', 'K_psi,r nu_r (deg)', 'Cumulative heading\ncorrection (deg)',
        '|e_psi| and 2 sigma_psi (deg)', 'e_psi, e_alpha, e_beta (deg)']


def band(ax, x, a, color, label=None, ls='-'):
    ax.fill_between(x, np.nanpercentile(a, 25, 1), np.nanpercentile(a, 75, 1), color=color, alpha=0.18, lw=0)
    ax.plot(x, np.nanmedian(a, 1), color=color, lw=1.2, ls=ls, label=label)


def near_shade(ax, t, d):
    ax.fill_between(t, 0, 1, where=d < D_NEAR, transform=ax.get_xaxis_transform(), color='#f2c94c', alpha=0.25, lw=0,
                    label=f'near anchor (d < {D_NEAR} m)')


for route, title in ROUTES:
    E = pd.read_csv(DIAG / f'diag_epochs_{route}.csv'); t = E.elapsed_s.to_numpy(); dist = E.distance_m.to_numpy()
    d = E.anchor_dist_m.to_numpy()
    rr = pd.Series(E.range_resid_truth_m.to_numpy(), index=pd.to_timedelta(t, unit='s')).rolling('15s', min_periods=5).median().to_numpy()
    Z = {a: np.load(DIAG / f'diag_{route}_{a}.npz') for a, _ in ARMS}
    fig, axs = plt.subplots(len(ROWS), 3, figsize=(12, 22), constrained_layout=True, sharex=False)
    for j, (arm, lab) in enumerate(ARMS):
        z = Z[arm]; c = C[arm]; has_r = np.isfinite(z['K_psi_r']).any()
        ax = axs[0, j]; band(ax, t, z['e_psi'], c); ax.axhline(0, color='k', lw=0.5); ax.set_title(lab, fontsize=9)
        ax = axs[1, j]; band(ax, dist, z['e_psi'], c); ax.axhline(0, color='k', lw=0.5); ax.set_xlabel('Distance travelled (m)')
        ax = axs[2, j]
        ax.plot(t, E.range_resid_truth_m, '.', ms=1.2, color='#b0b0b0', label='z - h_r(truth), each packet')
        ax.plot(t, rr, color='k', lw=1.0, label='z - h_r(truth), 15 s median')
        ax.text(0.98, 0.95, f'mean {np.nanmean(E.range_resid_truth_m):+.2f} m', ha='right', va='top', transform=ax.transAxes, fontsize=7)
        mr = np.isfinite(z['K_psi_r']).any(1)        # epochs with a range update (A leg)
        if has_r:
            ax.plot(t[mr], np.nanmedian(z['nu_r'][mr], 1), color=c, lw=0.6, label='filter innovation nu_r (seed median)')
        ax.axhline(0, color='k', lw=0.5); ax.set_ylim(-1.0, 0.6); ax.legend(frameon=False, fontsize=6, loc='lower left')
        for i in (3, 4, 5):
            if not has_r:
                axs[i, j].text(0.5, 0.5, 'no range update in H0', ha='center', va='center', transform=axs[i, j].transAxes, color='#6b6b6b')
        if has_r:
            ax = axs[3, j]; band(ax, t[mr], z['K_psi_r'][mr], c); ax.axhline(0, color='k', lw=0.5)
            ax = axs[4, j]; band(ax, t[mr], z['dpsi_r'][mr], c)
            ax.axhline(0, color='k', lw=0.5)
            ax = axs[5, j]
            band(ax, t, np.cumsum(z['dpsi_r'], 0), c, 'sum K_psi,r nu_r (direct range)')
            ax.plot(t, np.median(z['bg_int'], 1), color=c, ls=':', lw=1.2, label='via gyro-bias state b_g (range and s)')
            if arm == 'H2':
                ax.plot(t, np.median(np.cumsum(z['dpsi_s'], 0), 1), color=c, ls='--', lw=1.0, label='sum K_psi,s nu_s (direct s)')
            ax.plot(t, np.median(Z['H0']['e_psi'], 1), color=C['H0'], ls='--', lw=0.8, label='H0 e_psi (DR error to cancel)')
            ax.axhline(0, color='k', lw=0.5); ax.legend(frameon=False, fontsize=6, loc='best')
        ax = axs[6, j]
        band(ax, t, np.abs(z['e_psi']), c, '|e_psi|'); ax.plot(t, np.median(2 * z['sig_psi'], 1), color='k', lw=1.0, ls='--', label='2 sigma_psi (filter)')
        out = np.mean(np.abs(z['e_psi']) > 2 * z['sig_psi'])
        ax.text(0.98, 0.95, f'|e| > 2 sigma: {100*out:.0f}% of seed-epochs', ha='right', va='top', transform=ax.transAxes, fontsize=7)
        ax.legend(frameon=False, fontsize=6, loc='upper left')
        ax = axs[7, j]; near_shade(ax, t, d)
        far = d >= D_NEAR
        ax.plot(t, np.median(z['e_psi'], 1), color=c, lw=1.2, label='e_psi')
        ax.plot(t, np.where(far, np.median(z['e_alpha'], 1), np.nan), color=EA, lw=1.0, label='e_alpha')
        ax.plot(t, np.where(far, np.median(z['e_beta'], 1), np.nan), color=EB, lw=1.2, label='e_beta = e_psi - e_alpha')
        ax.axhline(0, color='k', lw=0.5); ax.legend(frameon=False, fontsize=6, loc='best'); ax.set_xlabel('Elapsed time (s)')
        for i in (0, 2, 3, 4, 5, 6):
            axs[i, j].set_xlabel('Elapsed time (s)')
    for i, r in enumerate(ROWS):
        axs[i, 0].set_ylabel(r)
    # common y limits per row for comparability across arms
    for i in (0, 1, 7):
        lo = min(a.get_ylim()[0] for a in axs[i]); hi = max(a.get_ylim()[1] for a in axs[i])
        for a in axs[i]: a.set_ylim(lo, hi)
    fig.suptitle(f'{title}: seed median (line) and IQR (band) of 20 seeds; e_alpha, e_beta hidden near anchor (d < {D_NEAR} m, shaded)', fontsize=9)
    fig.savefig(FIG / f'diag_{route}.png', dpi=150); fig.savefig(FIG / f'diag_{route}.pdf')
    plt.close(fig)

# e_beta split summary figure: median |e_psi|, |e_alpha|, |e_beta| over 60 s bins, far zone
T = pd.read_csv(DIAG / 'e_beta_split_vs_time.csv')
fig, axs = plt.subplots(3, 3, figsize=(12, 7.5), constrained_layout=True)
for i, (route, title) in enumerate(ROUTES):
    for j, (arm, lab) in enumerate(ARMS):
        g = T[(T.route == route) & (T.arm == arm)]; x = 0.5 * (g.t_lo_s + g.t_hi_s); ax = axs[i, j]
        ax.plot(x, g.med_abs_e_psi, color=C[arm], marker='o', ms=3, lw=1.3, label='|e_psi|')
        ax.plot(x, g.med_abs_e_alpha, color=EA, marker='s', ms=3, lw=1.0, label='|e_alpha|')
        ax.plot(x, g.med_abs_e_beta, color=EB, marker='^', ms=3, lw=1.3, label='|e_beta|')
        ax.set_yscale('log'); ax.set_ylim(0.2, 120); ax.grid(True, color='#e5e5e5', lw=0.6)
        ax.set_yticks([0.5, 1, 2, 5, 10, 20, 50, 100]); ax.set_yticklabels(['0.5', '1', '2', '5', '10', '20', '50', '100'])
        if i == 0: ax.set_title(lab, fontsize=9)
        if j == 0: ax.set_ylabel(f'{title}\nmedian |error| (deg)')
        if i == 2: ax.set_xlabel('Elapsed time (s), 60 s bins')
        if i == 0 and j == 0: ax.legend(frameon=False, fontsize=7)
fig.suptitle(f'Global heading error split: e_beta = e_psi - e_alpha, epochs with anchor distance >= {D_NEAR} m', fontsize=9)
fig.savefig(FIG / 'e_beta_split_vs_time.png', dpi=180); fig.savefig(FIG / 'e_beta_split_vs_time.pdf')
print('ok')
