import pandas as pd, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9, 'axes.edgecolor': '#999', 'text.color': '#191919', 'axes.labelcolor': '#191919', 'xtick.color': '#666', 'ytick.color': '#666', 'pdf.fonttype': 42})
T = pd.read_csv('../results/k3_by_station_count.csv'); C = pd.read_csv('../results/coverage_effect.csv'); NS = [22, 11, 7, 5, 3, 1]; X = np.arange(6)
B, O = '#257de0', '#f47230'; fig, ax = plt.subplots(2, 2, figsize=(8.4, 6.2), sharex=True)
for j, r in enumerate(('Loop', 'Zigzag')):
    for i, (m, lab, top) in enumerate((('head', 'Heading RMSE (deg)', (21, 10.5)), ('xy', 'Position RMSE (cm)', (52, 32)))):
        a = ax[i, j]; t = T[T.route == r].set_index(['variant', 'n']); med = lambda v: [t.loc[(v, n), m] if n in (22, 1) else t.loc[(v, n), m+'_med'] for n in NS]
        d = pd.read_csv('../results/all_runs.csv.gz') if (i, j) == (0, 0) else d
        q = d[(d.route == r) & (d.model == 'K3') & (d.variant == 'full') & (d.kind == 'random')].groupby('n')[m]
        a.fill_between(X[1:5], [q.get_group(n).quantile(.05) for n in NS[1:5]], [q.get_group(n).quantile(.95) for n in NS[1:5]], color=B, alpha=.15, lw=0, label='5–95% over station choices')
        a.plot(X, med('full'), '-o', color=B, lw=2, ms=7, mec='white', mew=1, label='H2, calibrated from retained stations only')
        a.plot(X, med('aug'), '--s', color=O, lw=2, ms=6, mec='white', mew=1, label=r'H2 + online $s_0$, $\eta$ states')
        c = C[(C.variant == 'full') & (C.route == r) & (C.n == 3) & (C.cover == 'both ends')].iloc[0]; a.plot(4, c['med' if m == 'head' else 'xy'], 'D', mfc='white', mec=B, mew=2, ms=7, zorder=5, label='3 stations: nadir + both ends (median of 12)')
        for v, ls, nm in (('H0', '-', 'H0 (DR)'), ('H1', ':', 'H1 (DR + range)')):
            y = {('Loop', 'H0'): (12.67, 39.29), ('Loop', 'H1'): (40.35, 102.6), ('Zigzag', 'H0'): (6.51, 23.71), ('Zigzag', 'H1'): (5.33, 22.05)}[(r, v)][i]
            if y < top[j]: a.axhline(y, color='#666', lw=1.2, ls=ls, zorder=1); a.text(-.2, y+top[j]*.012 if v == 'H0' else y-top[j]*.012, f'{nm} {y:.4g}', fontsize=8, color='#666', va='bottom' if v == 'H0' else 'top')
            else: a.text(-.2, top[j]*.985, f'{nm} {y:.4g}, off scale', fontsize=8, color='#666', va='top')
        a.set_ylim(0, top[j]); a.set_xlim(-.3, 5.3); a.set_xticks(X, NS); a.grid(axis='y', color='#eee', lw=.8); a.set_axisbelow(True); a.spines[['top', 'right']].set_visible(False)
        if j == 0: a.set_ylabel(lab)
        if i == 0: a.set_title(r, fontsize=10, loc='left')
        else: a.set_xlabel('Number of calibration stations (1 = nadir only)')
h, l = ax[0, 0].get_legend_handles_labels(); o = [1, 0, 3, 2]; fig.legend([h[k] for k in o], [l[k] for k in o], loc='upper center', ncol=2, frameon=False, fontsize=8.5)
fig.tight_layout(rect=(0, 0, 1, .92)); fig.savefig('../figures/rmse_vs_station_count.png', dpi=200); fig.savefig('../figures/rmse_vs_station_count.pdf')
