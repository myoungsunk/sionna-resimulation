import pandas as pd, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.size': 9, 'axes.edgecolor': '#999', 'text.color': '#191919', 'axes.labelcolor': '#191919', 'xtick.color': '#666', 'ytick.color': '#191919', 'pdf.fonttype': 42})
d = pd.read_csv('../results/other_drives_all.csv'); d = d[d.start == 'data']
R = [('Loop', 'Loop (rule found here)'), ('Zigzag', 'Zigzag (rule found here)'), ('B', 'B (repeat of Loop route)'), ('c2orig', 'C2 original (repeat of Zigzag route)'), ('b_seam055', 'B seam 0.55 m (new route)'), ('c2a', 'C2-A (new route)'), ('c2s', 'C2-S (new route)'), ('c2t', 'C2-T (new route, partial)')]
fig, ax = plt.subplots(1, 2, figsize=(9, 4.4), sharey=True)
for a, m, lim, lab in ((ax[0], 'head', 15, 'Heading RMSE (deg)'), (ax[1], 'xy', 45, 'Position RMSE (cm)')):
    for i, (k, _) in enumerate(R):
        g = d[d.drive == k]; y = len(R)-1-i; v = lambda s: g[g.set == s][m].iloc[0]; e = g[g.set == 'ends3'][m].to_numpy(); h1 = v('H1')
        a.axhline(y, color='#eee', lw=.8, zorder=0); a.plot(e, y+np.linspace(-.16, .16, 12), 'o', ms=4.5, color='#257de0', alpha=.75, mec='white', mew=.4, label='3 stations: nadir + both ends (12 combinations)' if i == 0 else None)
        a.plot(v('nominal22'), y, 'D', ms=7, mfc='none', mec='#191919', mew=1.4, label='22 stations' if i == 0 else None)
        a.plot([v('H0')]*2, [y-.3, y+.3], '-', color='#666', lw=2, label='H0 (DR)' if i == 0 else None)
        if h1 < lim: a.plot([h1]*2, [y-.3, y+.3], ':', color='#f47230', lw=2.4, label='H1 (DR + range)' if i == 1 else None)
        else: a.text(lim*(.8 if m == 'xy' else .995), y+.12, f'H1 {h1:.0f} →', ha='right', va='bottom', fontsize=8, color='#666')
    a.set_xlim(0, lim); a.set_xlabel(lab); a.spines[['top', 'right', 'left']].set_visible(False); a.tick_params(axis='y', length=0)
ax[0].set_yticks(range(len(R)), [l for _, l in R][::-1]); ax[0].axhline(5.5, color='#bbb', lw=1); ax[1].axhline(5.5, color='#bbb', lw=1)
h = {}; [h.setdefault(l, k) for a in ax for k, l in zip(*a.get_legend_handles_labels())]
fig.legend(h.values(), h.keys(), loc='upper center', ncol=4, frameon=False, fontsize=8.5); fig.tight_layout(rect=(0, 0, 1, .93)); fig.savefig('../figures/other_drives.png', dpi=200); fig.savefig('../figures/other_drives.pdf')
