"""② 그림. resid2.py 의 CSV 만 읽는다. 시스템 Python(matplotlib 있음)으로 실행한다."""
from pathlib import Path
import numpy as np, pandas as pd
RUN = Path(__file__).resolve().parents[1]; ROUTES = ['Loop', 'Zigzag', 'B']; T = pd.read_csv(RUN/'out/resid_slots.csv.gz'); X = pd.read_csv(RUN/'out/resid_dx025.csv')
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.family': 'Malgun Gothic', 'axes.unicode_minus': False, 'font.size': 9, 'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.color': '#e4e4e0', 'grid.linewidth': .6, 'axes.edgecolor': '#b5b5b0', 'text.color': '#222', 'axes.labelcolor': '#444', 'xtick.color': '#555', 'ytick.color': '#555', 'figure.facecolor': 'white'})
C = dict(old='#2a78d6', new='#eb6834', d180='#1baf7a'); LB = dict(old='A 기존 FFD', new='B 새 FFD', d180='D 새 FFD, 태그 180°')
for r in ROUTES:
    q = T[T.route == r]; n = int(np.ceil(q.el.max()/240)); f, ax = plt.subplots(2*n, 1, figsize=(13, 3.6*n+.6), gridspec_kw=dict(height_ratios=[2, 1.2]*n), squeeze=False)
    for i in range(n):
        w = q[(q.el >= 240*i) & (q.el < 240*(i+1))]; a, b_ = ax[2*i, 0], ax[2*i+1, 0]; a.plot(w.el, w.s_meas, '.', color='#333', ms=2.5, label='실측')
        for b in ('old', 'new', 'd180'): a.plot(w.el, w[f's_{b}'], color=C[b], lw=1.2, label=LB[b]); b_.plot(w.el, w[f'e_{b}'], color=C[b], lw=.9)
        a.set_ylim(-1.05, 1.05); a.set_ylabel('s'); b_.set_ylim(-1.2, 1.2); b_.axhline(0, color='#999', lw=.7); b_.set_ylabel('실측 - 예측'); [z.set_xlim(240*i, 240*(i+1)) for z in (a, b_)]
    ax[0, 0].legend(ncol=4, frameon=False, loc='lower right', bbox_to_anchor=(1, 1)); ax[0, 0].set_title(f'{r}: 0° 실측 s와 세 예측, 아래는 잔차', loc='left'); ax[-1, 0].set_xlabel('채점 창 시작 뒤 시간 (s)'); f.tight_layout(); f.savefig(RUN/f'out/fig_{r}.png', dpi=110); plt.close(f)
f, ax = plt.subplots(3, 4, figsize=(14, 8), sharex=True, sharey='col')
for i, r in enumerate(ROUTES):
    for j, (m, sd) in enumerate([('mean', '왼쪽'), ('mean', '오른쪽'), ('rmse', '왼쪽'), ('rmse', '오른쪽')]):
        a = ax[i, j]; g = X[(X.route == r) & (X.side == sd) & (X.n >= 10)]; g = g.set_index('dx_lo').reindex(np.arange(X.dx_lo.min(), X.dx_lo.max()+.25, .25))
        for b in ('old', 'new', 'd180'): a.plot(g.index+.125, g[f'{m}_{b}'], '-o', color=C[b], lw=1.8, ms=3.5, label=LB[b])
        a.axhline(0, color='#999', lw=.7); a.set_title(f"{r} · {sd} · {'평균 잔차' if m == 'mean' else 'RMSE'}", loc='left', fontsize=9)
        if i == 2: a.set_xlabel('앵커 기준 복도 방향 위치 (m)')
ax[0, 0].legend(frameon=False); f.tight_layout(); f.savefig(RUN/'out/fig_dx.png', dpi=110)
