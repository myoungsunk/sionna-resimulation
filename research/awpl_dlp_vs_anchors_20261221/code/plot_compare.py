"""Figures from results/runs.csv: RMSE vs number of range anchors, with the Dual-LP level as a reference line.

fig_{heading,position}_{budget,rate}.png/pdf: rows = drive (Loop, Zigzag), columns = environment (E0, E1, E2).
x = number of range anchors (0 = DR, 1 = A1 only, 2..4 = A1 + added anchors).
Blue line + band: median and IQR over the 8 random layouts. Orange: corridor centre line. Aqua: wall-side stagger.
Dark dashed line: DR+1R+Dual-LP (budget figures: s on ranging slots only; rate figures: s on every RF epoch as measured).
"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent.parent
R = pd.read_csv(HERE / 'results' / 'runs.csv')
FIG = HERE / 'figures'; FIG.mkdir(exist_ok=True)
C = dict(rnd='#257de0', line='#f47230', stagger='#00b894', text='#191919', sub='#666666', grid='#e7e7e7')
ENV = {'E0': 'E0 measured noise', 'E1': 'E1 Gaussian LOS', 'E2': 'E2 harsh (2x + NLOS)'}
MET = {'heading': ('head_rmse_med', 'Heading RMSE (deg)'), 'position': ('xy_rmse_med', 'Position RMSE (m)')}
plt.rcParams.update({'font.size': 9, 'axes.edgecolor': C['sub'], 'axes.labelcolor': C['text'],
                     'xtick.color': C['sub'], 'ytick.color': C['sub'], 'axes.spines.top': False, 'axes.spines.right': False})


def panel(ax, drive, env, col, sched, smode):
    e = R[(R.drive == drive) & (R.env == env)]
    dr = R[(R.drive == drive) & (R.config == 'DR')][col].iloc[0]
    one = e[e.config == 'DR+1R']
    ks = [2, 3, 4]
    rnd = [e[(e.n_anchors == k) & (e.schedule == sched) & e.layout.str.startswith('rnd')][col] for k in ks]
    med = [one[col].median()] + [r.median() for r in rnd]
    lo = [one[col].quantile(.25)] + [r.quantile(.25) for r in rnd]
    hi = [one[col].quantile(.75)] + [r.quantile(.75) for r in rnd]
    x = [1, 2, 3, 4]
    ax.fill_between(x, lo, hi, color=C['rnd'], alpha=0.15, lw=0)
    ax.plot(x, med, '-o', color=C['rnd'], lw=2, ms=5, label='Random layouts (median, IQR)')
    for fam in ('line', 'stagger'):
        y = [one[one.realisation == 0][col].iloc[0]] + [e[(e.n_anchors == k) & (e.schedule == sched) & (e.layout == fam)][col].iloc[0] for k in ks]
        ax.plot(x, y, '-s' if fam == 'line' else '-^', color=C[fam], lw=1.5, ms=5,
                label='Centre-line layout' if fam == 'line' else 'Wall-side stagger layout')
    ax.plot([0], [dr], 'o', color=C['sub'], ms=6, label='DR')
    d = e[(e.config == 'DR+1R+DLP') & (e.s_mode == smode)][col].median()
    ax.axhline(d, color=C['text'], ls='--', lw=1.2, label='DR+1R+Dual-LP')
    ax.plot([1], [d], '*', color=C['text'], ms=10)
    ax.set_xticks([0, 1, 2, 3, 4]); ax.set_xticklabels(['DR', '1', '2', '3', '4'])
    ax.grid(axis='y', color=C['grid'], lw=0.6); ax.set_axisbelow(True)


def figure(metric, sched, smode):
    col, ylab = MET[metric]
    fig, axs = plt.subplots(2, 3, figsize=(10, 5.6), sharex=True)
    for i, drive in enumerate(('Loop', 'Zigzag')):
        for j, env in enumerate(ENV):
            ax = axs[i, j]; panel(ax, drive, env, col, sched, smode)
            if metric == 'heading': ax.set_yscale('log')
            ax.set_title(f'{drive} | {ENV[env]}', fontsize=9, color=C['text'])
            if j == 0: ax.set_ylabel(ylab)
            if i == 1: ax.set_xlabel('Range anchors')
    h, l = axs[0, 0].get_legend_handles_labels()
    what = ('equal air time: one ranging transaction per 0.6 s, anchors round-robin; Dual-LP s on the same slots'
            if sched == 'budget' else 'per-anchor rate 1.67 Hz (air time grows with anchors); Dual-LP s on every RF epoch as measured')
    fig.legend(h, l, loc='lower center', ncol=5, frameon=False, fontsize=8)
    fig.suptitle(f'{ylab.split(" (")[0]} vs number of range anchors ({what})', fontsize=9, color=C['text'])
    fig.text(0.5, 0.055, 'DR and DR+1R / Dual-LP in E0 are measured data; anchors 2-4 are synthetic (simulated ranges). '
             'E1/E2 ranges are simulated for all anchors; s is measured (E2 adds simulated s noise).',
             ha='center', fontsize=7, color=C['sub'])
    fig.tight_layout(rect=(0, 0.08, 1, 0.96))
    for ext in ('png', 'pdf'):
        fig.savefig(FIG / f'fig_{metric}_{sched}.{ext}', dpi=180)
    plt.close(fig)


def layouts():
    L = pd.read_csv(HERE / 'results' / 'layouts.csv')
    fig, ax = plt.subplots(figsize=(8, 3.4))
    for k in ('Loop', 'Zigzag'):
        with np.load(HERE / 'c6_snapshot' / 'inputs' / f'{k}.npz') as f:
            Tr, w = f['Tr'], f['win']
        m = (Tr[:, 0] >= w[0]) & (Tr[:, 0] <= w[1])
        ax.plot(Tr[m, 1], Tr[m, 2], color=C['grid'] if k == 'Loop' else '#cfcfcf', lw=1.2, zorder=1)
    r = L[L.layout.str.startswith('rnd') & (L.anchor > 1)]
    ax.scatter(r.x_m, r.y_m, s=16, color=C['rnd'], alpha=0.6, label='Random layouts (8, anchors 2-4)', zorder=2)
    for fam, mk in (('line', 's'), ('stagger', '^')):
        q = L[(L.layout == fam) & (L.anchor > 1)]
        ax.scatter(q.x_m, q.y_m, s=40, marker=mk, color=C[fam], label=('Centre-line' if fam == 'line' else 'Wall-side stagger') + ' layout', zorder=3)
        for _, p in q.iterrows():
            ax.annotate(str(int(p.anchor)), (p.x_m, p.y_m), xytext=(4, 3), textcoords='offset points', fontsize=7, color=C['text'])
    a1 = L[(L.layout == 'line') & (L.anchor == 1)].iloc[0]
    ax.scatter([a1.x_m], [a1.y_m], s=70, marker='*', color=C['text'], label='A1 (real anchor)', zorder=4)
    ax.axhspan(-0.9, 0.9, color='#f4f4f4', zorder=0)
    ax.set_xlabel('x (m, drive frame)'); ax.set_ylabel('y (m)'); ax.set_aspect('equal'); ax.set_ylim(-1.2, 1.2)
    ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.38), ncol=4, frameon=False, fontsize=7)
    ax.set_title('Anchor layouts (grey band = area for random layouts; lines = Loop and Zigzag paths)', fontsize=9, pad=8)
    fig.tight_layout()
    for ext in ('png', 'pdf'):
        fig.savefig(FIG / f'fig_layouts.{ext}', dpi=180)
    plt.close(fig)


if __name__ == '__main__':
    for metric in MET:
        figure(metric, 'budget', 's_rng')
        figure(metric, 'rate', 's_all')
    layouts()
