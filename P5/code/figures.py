"""P5 그림. 저장소 루트에서: python -B figures.py <결과폴더> <그림폴더>"""
import sys
from pathlib import Path
import numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
R, O = Path(sys.argv[1]), Path(sys.argv[2]); O.mkdir(parents=True, exist_ok=True); B, W, G, K = '#257de0', '#f47230', '#00b894', '#555555'
plt.rcParams.update({'font.family': 'Malgun Gothic', 'axes.unicode_minus': False, 'font.size': 9, 'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.color': '#e6e6e6', 'grid.linewidth': .6, 'axes.axisbelow': True, 'legend.frameon': False})
p = pd.read_csv(R/'poses_bands.csv'); F = pd.read_csv(R/'decomposition.csv'); C = pd.read_csv(R/'contribution.csv'); H = pd.read_csv(R/'heading_error.csv'); L = pd.read_csv(R/'l3_curves.csv', index_col=0)
def save(f, n): f.savefig(O/n, dpi=170, bbox_inches='tight'); plt.close(f)
# 1. station별 곡선
o = p.groupby('station').dx_m.first().sort_values(); f, ax = plt.subplots(5, 6, figsize=(14, 10.5), sharex=True, sharey=True); g = np.r_[L.index[L.index >= 0], L.index[L.index < 0]+360]
for a, (s, dx) in zip(ax.flat, o.items()):
    z = p[p.station == s]; c = np.r_[L[s][L.index >= 0], L[s][L.index < 0]]; a.plot(g, c, color=K, lw=1.2, label='L3 안테나 모델'); a.plot(z.psi_deg, z.s_L5, 'o', ms=3.5, mfc='none', mec=B, label='L5 RT 다중경로'); a.plot(z.psi_deg, z.s_L6, 'o', ms=3.5, color=W, label='L6 실측(mW)')
    e = F[(F.station == s) & (F.stage == 'L5_L6')].iloc[0]; a.set_title(f"{s[3:].replace('campaign', 'c').replace('c_', '')}  dx {dx:+.2f} m, RMSE {e.rmse:.2f}", fontsize=8.5); a.set_xticks([0, 90, 180, 270, 360]); a.set_ylim(-1.05, 1.05)
for a in ax.flat[26:]: a.axis('off')
for a in ax.flat[20:24]: a.tick_params(labelbottom=True)
ax.flat[27].legend(*ax.flat[0].get_legend_handles_labels(), loc='center', fontsize=10); f.supxlabel('차체 헤딩 (도)'); f.supylabel('편파 관측 s'); f.tight_layout(); save(f, 'fig1_station_curves.png')
# 2. 성분별 변화
x = F[F.stage == 'L5_L6']; f, ax = plt.subplots(2, 2, figsize=(11, 6.4), sharex=True)
for a, (c, t) in zip(ax.flat, (('db', 'δb (상하 이동)'), ('deta', 'δη (진폭 변화)'), ('dpsi0', 'δψ0 (위상 이동, 도)'), ('du_rms', '형상 차이 RMS'))):
    a.axvspan(4.1-5.3586, 6.6-5.3586, color='#f1f1f1', zorder=0)
    if c != 'du_rms': a.axhline(0, color='#999999', lw=.8); a.vlines(x.dx_m, x[c+'_lo'], x[c+'_hi'], color=B, lw=1.4)
    u = x.psi0_unstable.eq(1) if c == 'dpsi0' else np.zeros(len(x), bool); a.plot(x.dx_m[~u], x[c][~u], 'o', ms=6, color=B)
    if np.any(u): a.plot(x.dx_m[u], x[c][u], 'o', ms=6, mfc='white', mec=B, label='ψ0 불안정 station'); a.legend(loc='lower center', fontsize=8.5)
    a.set_title(t, loc='left')
for a in ax[1]: a.set_xlabel('앵커 기준 x 거리 dx (m)')
ax[0, 0].text(0, ax[0, 0].get_ylim()[0], '첫 경로 전력 눌림 구간', ha='center', va='bottom', color=K, fontsize=8.5); f.tight_layout(); save(f, 'fig2_components_vs_dx.png')
# 3. 성분 기여
f, a = plt.subplots(figsize=(8.6, 4)); Y = [('all', '전체 22블록'), ('Near', 'r < 0.8 m'), ('Mid', '0.8-2 m'), ('Far', 'r >= 2 m'), ('squeeze', '눌림 구간'), ('no_squeeze', '눌림 제외')]; left = np.zeros(6)
for c, n, col in (('u', '형상', K), ('psi0', '위상 ψ0', B), ('eta', '진폭 η', W), ('b', '상하 b', G)):
    v = np.array([C[(C.stage == 'L5_L6') & (C.subset == s) & (C.measure == 'shap_'+c)].value.item()*100 for s, _ in Y]); a.barh(range(6), v, left=left, color=col, edgecolor='white', linewidth=1.5, height=.62, label=n)
    for i, (l, w) in enumerate(zip(left, v)):
        if w > 6: a.text(l+w/2, i, f'{w:.0f}', ha='center', va='center', color='white' if col != W else 'black', fontsize=9)
    left += v
a.set_yticks(range(6), [n for _, n in Y]); a.invert_yaxis(); a.set_xlim(0, 100); a.set_xlabel('실측-RT 제곱오차에서 차지하는 몫 (%)'); a.grid(False, axis='y'); a.legend(ncol=4, loc='lower center', bbox_to_anchor=(.5, 1)); save(f, 'fig3_contribution.png')
# 4. 감도와 헤딩 오차
f, ax = plt.subplots(1, 2, figsize=(11, 4.2)); a = ax[0]; a.scatter(p.a_rel, p.abs_exact, s=9, color=B, alpha=.35, linewidths=0); q = p.groupby(pd.cut(p.a_rel, np.arange(0, 1.11, .1)), observed=True); a.plot(q.a_rel.median(), q.abs_exact.median(), '-', color='black', lw=2, label='구간 중앙값'); a.set_ylim(0, 60); a.set_xlabel('상대 감도 |a| / station 기준 기울기'); a.set_title('pose별 등가 헤딩 오차 (도)', loc='left'); a.legend()
a = ax[1]; h = H[H.subset == 'all'].set_index('band').loc[['low', 'mid', 'high']]
for i, (c, n, col) in enumerate((('abs_exact_med', '편향: 등가 헤딩 오차', B), ('spread_own_med', '거래 1회 잡음', W), ('spread_const_med', '잡음 σ를 0.09로 고정', G))): X = np.arange(3)+(i-1)*.16; a.vlines(X, h[c+'_lo'], h[c+'_hi'], color=col, lw=2); a.plot(X, h[c], 'o', ms=7, color=col, label=n)
lo = pd.read_csv(R/'threshold_trainval.csv').query('chosen').a_rel_min.item(); a.set_xticks(range(3), [f'낮음 (<{lo:.2f})', f'중간 ({lo:.2f}-0.70)', '높음 (>=0.70)']); a.set_ylim(0, 16); a.set_xlabel('상대 감도'); a.set_title('감도 구간별 중앙값과 95% 구간 (도)', loc='left'); a.legend(fontsize=8.5); f.tight_layout(); save(f, 'fig4_heading_error.png')
