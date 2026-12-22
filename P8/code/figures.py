"""P8 그림. 저장소 루트에서: python -B figures.py. 입력 results/*.csv(P8_OUT로 바꿀 수 있음), 출력 figures/*.png. 색은 dataviz 기본 팔레트 1~3번(모든 짝 검증 통과, 2·3번은 대비 3:1 미만이라 직접 라벨을 단다)."""
import os
from pathlib import Path
import numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
D = Path('research/pol_heading_causal_20261221/P8'); R = Path(os.environ.get('P8_OUT', D/'results')); F = Path(os.environ.get('P8_FIG', D/'figures')); F.mkdir(exist_ok=True)
C = ['#257de0', '#f47230', '#00b894']; INK, INK2, GRID = '#191919', '#666666', '#e5e5e5'; MK = ['o', 's', '^']
plt.rcParams.update({'font.family': ['Malgun Gothic', 'DejaVu Sans'], 'axes.unicode_minus': False, 'font.size': 9, 'axes.edgecolor': INK2, 'axes.labelcolor': INK, 'xtick.color': INK2, 'ytick.color': INK2, 'axes.spines.top': False, 'axes.spines.right': False})
def zero(ax, v=True): (ax.axvline if v else ax.axhline)(0, color=INK2, lw=.8, zorder=0)
G = pd.read_csv(R/'delta_group.csv'); G = G[(G.m == 2.3) & (G.block_s == 30)]
# 1. 구성별 B1 대비 헤딩 RMSE 변화
A = ['P1', 'P1w', 'P2', 'P3', 'P4', 'P4c', 'P5', 'SEP', 'JTAP', 'SHUF', 'UNB', 'ORA_R', 'ORA_G']
fig, ax = plt.subplots(figsize=(6.4, 4.6)); y = np.arange(len(A))[::-1]
for j, (g, nm) in enumerate((('all8', '8개 run'), ('test6', '시험 6개'))):
    q = G[(G.group == g) & (G.ref == 'B1')].set_index('arm').loc[A]; yy = y+(.17 if j == 0 else -.17)
    ax.errorbar(q.mean_d_rmse, yy, xerr=[q.mean_d_rmse-q.lo, q.hi-q.mean_d_rmse], fmt=MK[j], ms=6, color=C[j], ecolor=C[j], elinewidth=2, capsize=0, label=nm)
zero(ax); ax.axvspan(-1, 1, color=GRID, zorder=-1); ax.set_yticks(y, A); ax.set_xlabel('헤딩 RMSE 변화, 구성 − B1 [deg] (95% 구간: run→30초 블록)'); ax.grid(axis='x', color=GRID, lw=.6); ax.legend(frameon=False, loc='lower right')
ax.set_title('B1(주행거리계+IMU+거리) 대비 편파 추가의 효과, m = 2.3°', loc='left', color=INK); fig.tight_layout(); fig.savefig(F/'fig1_delta_vs_B1.png', dpi=160); plt.close(fig)
# 2. run별: P1, P1w, UNB의 B1 대비 변화
Rr = pd.read_csv(R/'delta_by_run.csv'); Rr = Rr[(Rr.m == 2.3) & (Rr.ref == 'B1')]; runs = list(dict.fromkeys(Rr.run)); x = np.arange(len(runs))
fig, ax = plt.subplots(figsize=(7.2, 3.8))
for j, a in enumerate(('P1', 'P1w', 'UNB')):
    q = Rr[Rr.arm == a].set_index('run').loc[runs]; xx = x+(j-1)*.22; ax.errorbar(xx, q.d_rmse, yerr=[q.d_rmse-q.lo, q.hi-q.d_rmse], fmt=MK[j], ms=6, color=C[j], elinewidth=2, capsize=0)
    ax.annotate(a, (xx[-1], q.d_rmse.iloc[-1]), xytext=(6, 0), textcoords='offset points', color=INK, va='center', fontsize=8)
zero(ax, False); ax.axhspan(-1, 1, color=GRID, zorder=-1); ax.set_xticks(x, [r+('⚠' if r in ('A2_R19B', 'C2S_R20', 'S2_R18') else '') for r in runs], rotation=20); ax.set_ylabel('헤딩 RMSE 변화, 구성 − B1 [deg]'); ax.grid(axis='y', color=GRID, lw=.6)
ax.set_title('run별 변화(⚠ 시계 실패 run, B·C2는 개발용). 구간은 run 안 30초 블록', loc='left', color=INK); fig.tight_layout(); fig.savefig(F/'fig2_by_run.png', dpi=160); plt.close(fig)
# 3. 갱신 한 건의 즉시 제곱오차 변화: |a_psi| x |e_s|
U = pd.read_csv(R/'update_conditional.csv'); U = U[U.by == 'a_x_es']; cats = ['alow_essmall', 'alow_esbig', 'ahigh_essmall', 'ahigh_esbig']; lab = ['|a|<1\n|e_s|<0.2', '|a|<1\n|e_s|≥0.2', '|a|≥1\n|e_s|<0.2', '|a|≥1\n|e_s|≥0.2']
fig, ax = plt.subplots(figsize=(6.4, 3.8)); x = np.arange(4)
for j, a in enumerate(('P1', 'P1w', 'UNB')):
    q = U[U.arm == a].set_index('bin').reindex(cats); xx = x+(j-1)*.22; ax.errorbar(xx, q.mean_dE_deg2, yerr=[q.mean_dE_deg2-q.lo, q.hi-q.mean_dE_deg2], fmt=MK[j], ms=6, color=C[j], elinewidth=2, capsize=0, label=a)
zero(ax, False); ax.set_xticks(x, lab); ax.set_ylabel('갱신 직후 헤딩 제곱오차 변화 [deg²]'); ax.grid(axis='y', color=GRID, lw=.6); ax.legend(frameon=False, loc='upper left'); ax.set_title('편파 갱신 한 건의 즉시 효과: 민감도 |a_ψ|와 관측 왜곡 |e_s|별', loc='left', color=INK)
fig.tight_layout(); fig.savefig(F/'fig3_update_conditional.png', dpi=160); plt.close(fig)
# 4. 지평별: 갱신 한 건을 넣은 것과 뺀 것의 제곱오차 차 (horizon_summary.csv, 문서 §6 표와 같은 값)
if (R/'horizon_summary.csv').exists():
    H = pd.read_csv(R/'horizon_summary.csv'); hs = [0, 1, 3, 5, 10]; fig, ax = plt.subplots(figsize=(6.4, 3.8))
    for j, a in enumerate(('P1', 'P1w', 'UNB')):
        q = H[H.arm == a].set_index('h').loc[[f'dE_{h}' for h in hs]]; xx = np.array(hs)+(j-1)*.15
        ax.errorbar(xx, q['mean'], yerr=[q['mean']-q.lo, q.hi-q['mean']], fmt=MK[j]+'-', lw=2, ms=6, color=C[j], elinewidth=1.5, capsize=0, label=a)
    zero(ax, False); ax.set_xticks(hs); ax.set_xlabel('갱신 뒤 시간 [s]'); ax.set_ylabel('넣음 − 뺌, 헤딩 제곱오차 [deg²]'); ax.grid(axis='y', color=GRID, lw=.6); ax.legend(frameon=False, loc='upper left')
    ax.set_title('편파 갱신 한 건의 영향이 남는 정도 (95%: run·30초 블록 재표집)', loc='left', color=INK); fig.tight_layout(); fig.savefig(F/'fig4_horizon.png', dpi=160); plt.close(fig)
print('figures ->', F)
