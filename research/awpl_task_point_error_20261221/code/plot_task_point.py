"""Figures from results/ (run_task_point.py first). Usage: python -B code/plot_task_point.py
Colours and line styles follow ../awpl_heading_rmse_vs_axes_20261221 (H0 grey dashed = DR baseline, H1 blue, H2 red)."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent.parent
R = HERE / 'results'; FIG = HERE / 'figures'; FIG.mkdir(exist_ok=True)
S = pd.read_csv(R / 'task_point_summary.csv'); Bn = pd.read_csv(R / 'task_point_binned.csv')
ARMS = [('H0', 'H0 DR', '#6b6b6b', '--', 'o'), ('H1', 'H1 DR + range', '#257de0', '-', 's'),
        ('H2', 'H2 DR + range + dual-LP', '#d6402a', '-', '^')]
ROUTES = [('Loop', 'Loop (R30 b_loop3), paper'), ('Zigzag', 'Zigzag (C2), paper'), ('B', 'B (R13 b_loop3), supplementary')]
NOTE = 'Virtual task point p_robot + R(psi)[L, 0]^T on existing drives; not a forklift experiment.'
plt.rcParams.update({'font.size': 8, 'font.family': 'serif', 'axes.spines.top': False, 'axes.spines.right': False})

# 1) task point RMSE vs L, with the body (L = 0) level and the heading lever term
fig, axs = plt.subplots(1, 3, figsize=(10, 3.4), constrained_layout=True)
for j, (route, title) in enumerate(ROUTES):
    ax = axs[j]
    for arm, lab, c, ls, mk in ARMS:
        g = S[(S.route == route) & (S.arm == arm)]
        ax.fill_between(g.L_m, g.rmse_m_q25, g.rmse_m_q75, color=c, alpha=0.15, lw=0)
        ax.plot(g.L_m, g.rmse_m_med, color=c, ls=ls, marker=mk, ms=4, lw=1.6, label=f'{lab}: task point RMSE')
        ax.plot(g.L_m, g.lever_rms_m_med, color=c, ls=':', marker=mk, ms=3, mfc='white', lw=1.0,
                label=f'{lab}: heading term L|u(psi_hat) - u(psi)|')
    ax.set_xticks([0, 0.5, 1, 2, 3]); ax.set_xlabel('Lever arm L (m)'); ax.set_title(title, fontsize=9)
    ax.grid(True, color='#e5e5e5', lw=0.6); ax.set_ylim(0, None)
axs[0].set_ylabel('Error (m), median of 20 seeds, IQR band')
h, l = axs[0].get_legend_handles_labels()
fig.legend(h, l, loc='outside lower center', ncol=3, frameon=False, fontsize=7)
fig.suptitle('Task point position RMSE vs lever arm L. Solid/dashed: total; dotted, open markers: heading (lever) term alone. '
             'At L = 0 the total is the body position RMSE.\n' + NOTE, fontsize=8)
fig.savefig(FIG / 'task_point_rmse_vs_L.png', dpi=200); fig.savefig(FIG / 'task_point_rmse_vs_L.pdf'); plt.close(fig)

# 2) MSE decomposition at L = 1 and 3 m: body^2 + lever^2 + 2 e_p . e_L (seed medians of each term)
fig, axs = plt.subplots(1, 3, figsize=(10, 3.2), constrained_layout=True)
parts = [('body', 'body |e_p|^2', '#9aa7b8'), ('lever', 'heading |e_L|^2', '#d8a23a'), ('cross', 'cross 2 e_p . e_L', '#7c5aa6')]
for j, (route, title) in enumerate(ROUTES):
    ax = axs[j]; xt, xl = [], []
    for i, L in enumerate([1.0, 3.0]):
        for k, (arm, lab, *_ ) in enumerate(ARMS):
            g = S[(S.route == route) & (S.arm == arm) & (S.L_m == L)].iloc[0]
            v = dict(body=g.body_rms_m_med ** 2, lever=g.lever_rms_m_med ** 2, cross=g.cross_ms_m2_med)
            x = i * 3.6 + k; bottom = 0.0; tot = sum(v.values())
            for name, plab, c in parts:
                ax.bar(x, 100 * v[name] / tot, 0.8, bottom=bottom, color=c, edgecolor='white', lw=1, label=plab if (i == 0 and k == 0) else None)
                bottom += 100 * v[name] / tot
            ax.text(x, 101, f'{g.rmse_m_med:.2f} m', ha='center', va='bottom', fontsize=6.5)
            xt.append(x); xl.append(f'{arm}\nL={L:g}')
    ax.set_xticks(xt); ax.set_xticklabels(xl, fontsize=7); ax.set_title(title, fontsize=9); ax.set_ylim(0, 110); ax.grid(True, axis='y', color='#e5e5e5', lw=0.6)
axs[0].set_ylabel('Share of task point MSE (%)')
h, l = axs[0].get_legend_handles_labels(); fig.legend(h, l, loc='outside lower center', ncol=3, frameon=False)
fig.suptitle('MSE split of the task point error. Shares from the seed medians of each term; label above each bar: seed-median task point RMSE.\n' + NOTE, fontsize=8)
fig.savefig(FIG / 'task_point_mse_split.png', dpi=200); fig.savefig(FIG / 'task_point_mse_split.pdf'); plt.close(fig)

# 3) binned task point RMSE along distance and time, rows L = 0, 1, 3 m
for axis, xlab in (('distance_m', 'Distance travelled since start (m), 1 m bins'), ('elapsed_s', 'Elapsed time since start (s), 60 s bins')):
    Ls = [0.0, 1.0, 3.0]
    fig, axs = plt.subplots(len(Ls), 3, figsize=(10, 8), constrained_layout=True)
    for i, L in enumerate(Ls):
        for j, (route, title) in enumerate(ROUTES):
            ax = axs[i, j]
            for arm, lab, c, ls, mk in ARMS:
                g = Bn[(Bn.route == route) & (Bn.axis == axis) & (Bn.arm == arm) & (Bn.L_m == L)]
                ax.fill_between(g.bin_mid, g.rmse_q25, g.rmse_q75, color=c, alpha=0.15, lw=0)
                ax.plot(g.bin_mid, g.rmse_med, color=c, ls=ls, marker=mk, ms=3, lw=1.4, label=lab)
            ax.set_yscale('log'); ax.set_ylim(0.02, 6)
            ax.set_yticks([0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5]); ax.set_yticklabels(['0.02', '0.05', '0.1', '0.2', '0.5', '1', '2', '5'])
            ax.grid(True, color='#e5e5e5', lw=0.6)
            if i == 0: ax.set_title(title, fontsize=9)
            if j == 0: ax.set_ylabel(f'L = {L:g} m\ntask point RMSE in bin (m)')
            if i == len(Ls) - 1: ax.set_xlabel(xlab)
    h, l = axs[0, 0].get_legend_handles_labels(); fig.legend(h, l, loc='outside lower center', ncol=3, frameon=False)
    fig.suptitle('Task point RMSE per bin: median of 20 seeds (line), IQR (band). ' + NOTE, fontsize=8)
    fig.savefig(FIG / f'task_point_rmse_vs_{axis}.png', dpi=200); fig.savefig(FIG / f'task_point_rmse_vs_{axis}.pdf'); plt.close(fig)
print('ok')
