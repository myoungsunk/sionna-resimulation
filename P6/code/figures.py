"""P6 그림. python -B figures.py <결과폴더> <그림폴더>. 수치는 모두 결과 CSV에서 읽는다."""
import sys; from pathlib import Path
import numpy as np, pandas as pd, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, matplotlib.ticker
R, F = Path(sys.argv[1]), Path(sys.argv[2]); F.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({'font.family': 'Malgun Gothic', 'axes.unicode_minus': False, 'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False, 'axes.edgecolor': '#999999', 'axes.labelcolor': '#666666', 'xtick.color': '#666666', 'ytick.color': '#666666', 'text.color': '#191919', 'axes.grid': True, 'grid.color': '#e8e8e8', 'grid.linewidth': .8, 'axes.axisbelow': True, 'lines.linewidth': 2, 'legend.frameon': False})
C = {'still': '#257de0', 'turn': '#f47230', 'move': '#00b894'}; K = {'still': '정지', 'turn': '제자리 회전', 'move': '이동'}
def note(f, s): f.text(.01, .005, s, fontsize=8, color='#666666')
def save(f, n): f.savefig(F/n, dpi=150, facecolor='white'); plt.close(f)
m = pd.read_csv(R/'run_metrics.csv').query("residual=='e63'").set_index('run'); runs = list(m.index)
d = pd.read_csv(R/'residuals_states.csv'); a = pd.read_csv(R/'acf.csv').query("residual=='e63'")
f, ax = plt.subplots(8, 1, figsize=(11, 13), sharey=True)
for x, r in zip(ax, runs):
    g = d[d.run == r]; t = (g.t-g.t.iloc[0]).to_numpy(); e = g.e63.to_numpy(); x.axhline(0, color='#999999', lw=1); x.plot(t, e, '.', ms=2.5, color=C['still']); x.set_title(f'{r}   평균 {m.bias[r]:+.3f}, 표준편차 {m.sd[r]:.3f}', loc='left', fontsize=10); x.set_xlim(0, t[-1]); x.set_ylim(-1.7, 1.7)
ax[-1].set_xlabel('주행 시작 후 시간 (s). 가로축 길이는 run마다 다름'); f.supylabel('잔차 s_L6 - s_L3', fontsize=10, color='#666666'); f.suptitle('잔차는 0 주변에서 흩어지지 않고 수십 초씩 한쪽에 머문다', x=.01, ha='left', fontsize=13); f.tight_layout(rect=(0, .015, 1, .985)); note(f, '원인 규명용: GT는 map-ICP이며 독립 참값이 아님'); save(f, 'fig1_residual_time.png')
f, ax = plt.subplots(2, 4, figsize=(13, 6.4), sharex=True, sharey=True)
for x, r in zip(ax.flat, runs):
    g = a[(a.run == r) & (a.lag_s <= 60)]; x.axhline(0, color='#999999', lw=1); x.plot(g.lag_s, g.ar1, '--', color='#666666', label='AR(1) 예측 (lag-1만 맞춤)'); x.plot(g.lag_s, g.rho, color=C['still'], label='측정한 자기상관'); x.set_title(f'{r}   lag-1 {m.lag1[r]:.3f}', loc='left', fontsize=10)
    x.text(.98, .93, f'유효 표본 {m.neff_acf[r]:.0f}개\n(AR(1) 식 {m.neff_ar1[r]:.0f}개)', transform=x.transAxes, ha='right', va='top', fontsize=9)
f.supxlabel('시간 차이 (s)', fontsize=10, color='#666666'); f.supylabel('자기상관', fontsize=10, color='#666666'); f.legend(*ax[0, 0].get_legend_handles_labels(), loc='upper right', ncols=2); f.suptitle('AR(1)은 상관이 사라지는 시간을 크게 줄여 잡는다', x=.01, ha='left', fontsize=13); f.tight_layout(rect=(0, .03, 1, .97)); note(f, '원인 규명용: GT는 map-ICP. run 전체 평균을 뺀 값'); save(f, 'fig2_acf.png')
v = pd.read_csv(R/'structure_function.csv').query("residual=='e63'"); v['k'] = (v.lag_s/.3).round().astype(int)
f, ax = plt.subplots(1, 3, figsize=(12, 4.6), sharey=True)
for x, s in zip(ax, ('still', 'move', 'turn')):
    g = v[v.state == s]; q = g.groupby('k').agg(gamma=('gamma', 'median'), n=('gamma', 'size'), dist=('dist_m', 'median'), turn=('turn_deg', 'median')); q = q[q.n >= 5]
    for _, h in g.groupby('run'): x.plot(h.lag_s, h.gamma, color='#cccccc', lw=1)
    x.plot(q.index*.3, q.gamma, color=C[s]); e = q.iloc[-1]; mv = {'still': '위치·방향 고정', 'move': f'{q.index[-1]*.3:.1f}초 동안 {e.dist*100:.0f} cm 이동', 'turn': f'{q.index[-1]*.3:.1f}초 동안 {e.turn:.0f}° 회전'}[s]; x.set_title(f'{K[s]}  ({mv})', loc='left', fontsize=10); x.set_yscale('log'); x.set_yticks([.001, .01, .1], ['0.001', '0.01', '0.1']); x.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter()); x.set_xlim(0, 10); x.set_xlabel('시간 차이 (s)')
ax[0].set_ylabel('잔차 변화량 ½·평균[(e₁-e₂)²], 로그 눈금'); f.suptitle('자세를 고정하면 잔차 변화가 늘지 않고, 움직이거나 돌면 커진다', x=.01, ha='left', fontsize=13); f.tight_layout(rect=(0, .03, 1, .98)); note(f, '색 선은 5개 이상 run의 중앙값, 회색은 run별. 원인 규명용: GT는 map-ICP'); save(f, 'fig3_time_vs_pose.png')
p = pd.read_csv(R/'spatial_corr.csv').query("residual=='e63'"); L = pd.read_csv(R/'spatial_length.csv').query("residual=='e63'").set_index('run')
f, ax = plt.subplots(2, 4, figsize=(13, 6), sharex=True, sharey=True)
for x, r in zip(ax.flat, runs):
    g = p[p.run == r]; x.axhline(0, color='#999999', lw=1); x.axhline(np.exp(-1), color='#666666', lw=1, ls='--'); x.plot(g.dist_m, g.rho, color=C['still']); l = L.L_1e_m[r]; x.set_title(f'{r}   ' + (f'1/e 거리 {l:.2f} m' if np.isfinite(l) else f'{L.max_dist_m[r]:.2f} m까지 1/e 위'), loc='left', fontsize=10)
f.supxlabel('이동 거리 (m)', fontsize=10, color='#666666'); f.supylabel('잔차 상관', fontsize=10, color='#666666'); f.suptitle('이동 구간의 공간 상관 (점선은 1/e)', x=.01, ha='left', fontsize=13); f.tight_layout(rect=(0, .03, 1, .98)); note(f, '누적 회전 10° 이하인 쌍만, 이동 구간 3개 이상이 기여한 거리만. 원인 규명용: GT는 map-ICP'); save(f, 'fig4_spatial.png')
b = pd.read_csv(R/'revisit_blocks.csv'); f, ax = plt.subplots(1, 2, figsize=(9.5, 5), sharex=True, sharey=True)
for x, (k, n) in zip(ax, (('cross_run', '다른 run'), ('same_run_gt30s', '같은 run, 30초 넘게 지난 뒤'))):
    g = b[b.kind == k]; x.plot([-1.4, 1.4], [-1.4, 1.4], color='#999999', lw=1); x.plot(g.ea, g.eb, 'o', ms=6, mec='white', mew=.8, color=C['still']); x.set_title(f'{n}   블록 쌍 {len(g)}개, 상관 {np.corrcoef(g.ea, g.eb)[0, 1]:.2f}', loc='left', fontsize=10); x.set_aspect('equal'); x.set_xlabel('한 번 지날 때 잔차')
ax[0].set_ylabel('다시 지날 때 잔차'); f.suptitle('같은 자리를 같은 방향으로 다시 지나면 잔차가 되풀이된다', x=.01, ha='left', fontsize=13); f.tight_layout(rect=(0, .05, 1, .98)); note(f, '위치 5 cm·방향 5° 이내, 10초 블록 평균. 원인 규명용: GT는 map-ICP'); save(f, 'fig5_revisit.png')
