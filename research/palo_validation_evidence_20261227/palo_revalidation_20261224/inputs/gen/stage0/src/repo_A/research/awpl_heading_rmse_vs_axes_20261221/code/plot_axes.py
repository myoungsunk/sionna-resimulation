"""Figures from results/binned_heading_rmse.csv. Usage: python -B code/plot_axes.py"""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent.parent
B = pd.read_csv(HERE / 'results' / 'binned_heading_rmse.csv')
FIG = HERE / 'figures'; FIG.mkdir(exist_ok=True)
ARMS = [('H0', 'H0 DR', '#6b6b6b', '--', 'o'), ('H1', 'H1 DR + range', '#257de0', '-', 's'),
        ('H2', 'H2 DR + range + dual-LP', '#d6402a', '-', '^')]
AXES = [('distance_m', 'Distance travelled since start (m)'), ('elapsed_s', 'Elapsed time since start (s)'),
        ('rotation_deg', 'Cumulative |rotation| since start (deg)'), ('anchor_dist_m', 'Horizontal distance to anchor (m)')]
ROUTES = [('Loop', 'Loop (R30 b_loop3), paper'), ('Zigzag', 'Zigzag (C2), paper'), ('B', 'B (R13 b_loop3), supplementary')]
plt.rcParams.update({'font.size': 8, 'font.family': 'serif', 'axes.spines.top': False, 'axes.spines.right': False})


def panel(ax, g, show_legend):
    for arm, lab, c, ls, mk in ARMS:
        ax.fill_between(g.bin_mid, g[f'{arm}_q25'], g[f'{arm}_q75'], color=c, alpha=0.15, lw=0)
        ax.plot(g.bin_mid, g[f'{arm}_med'], color=c, ls=ls, marker=mk, ms=3, lw=1.5, label=lab)
    ax.set_yscale('log'); ax.set_ylim(0.3, 120)
    ax.set_yticks([0.5, 1, 2, 5, 10, 20, 50, 100]); ax.set_yticklabels(['0.5', '1', '2', '5', '10', '20', '50', '100'])
    ax.grid(True, which='major', color='#e5e5e5', lw=0.6)
    if show_legend:
        ax.legend(frameon=False, loc='upper left', fontsize=7)


fig, axs = plt.subplots(4, 3, figsize=(10, 11), constrained_layout=True)
for i, (axis, xl) in enumerate(AXES):
    for j, (route, title) in enumerate(ROUTES):
        ax = axs[i, j]; g = B[(B.route == route) & (B.axis == axis)]
        panel(ax, g, False)
        ax.set_xlabel(xl)
        if j == 0:
            ax.set_ylabel('Heading RMSE in bin (deg)')
        if i == 0:
            ax.set_title(title, fontsize=9)
h, l = axs[0, 0].get_legend_handles_labels()
fig.legend(h, l, loc='outside lower center', ncol=3, frameon=False, fontsize=8)
fig.suptitle('Heading RMSE per bin: median of 20 seeds (line) and IQR (band); C6 PRIMARY, box start, same seeds for all arms',
             fontsize=9)
fig.savefig(FIG / 'heading_rmse_vs_axes_all.png', dpi=200); fig.savefig(FIG / 'heading_rmse_vs_axes_all.pdf')
plt.close(fig)

for axis, xl in AXES:
    fig, axs = plt.subplots(1, 3, figsize=(10, 3.1), constrained_layout=True)
    for j, (route, title) in enumerate(ROUTES):
        g = B[(B.route == route) & (B.axis == axis)]
        panel(axs[j], g, False); axs[j].set_xlabel(xl); axs[j].set_title(title, fontsize=9)
    axs[0].set_ylabel('Heading RMSE in bin (deg)')
    h, l = axs[0].get_legend_handles_labels(); fig.legend(h, l, loc='outside lower center', ncol=3, frameon=False)
    fig.savefig(FIG / f'heading_rmse_vs_{axis}.png', dpi=200); fig.savefig(FIG / f'heading_rmse_vs_{axis}.pdf')
    plt.close(fig)
print('ok')
