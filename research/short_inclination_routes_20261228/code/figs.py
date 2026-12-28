import sys; import numpy as np, pandas as pd, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt; from matplotlib import font_manager as fm
from incroutes import *
fm.fontManager.addfont('/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc'); plt.rcParams.update({'font.family': 'WenQuanYi Zen Hei', 'axes.unicode_minus': False, 'font.size': 12, 'axes.spines.top': False, 'axes.spines.right': False, 'axes.edgecolor': '#c3c2b7', 'xtick.color': '#52514e', 'ytick.color': '#52514e', 'axes.labelcolor': '#52514e', 'figure.facecolor': 'white'})
O = '/mnt/project-files/short_inclination_routes_20261228/results/'; INK, SUB, GRID = '#0b0b0b', '#52514e', '#e1e0d9'; C = {'DR': '#898781', 'range': '#2a78d6', 'all': '#eb6834', 'axis': '#1baf7a', 'flat': '#4a3aa7', 'diag': '#e34948'}
J = build(); cm = matplotlib.colors.LinearSegmentedColormap.from_list('b', ['#9ec5f4', '#2a78d6', '#0d366b']); fold = lambda h: np.rad2deg(np.arcsin(np.abs(np.sin(h))))
fig = plt.figure(figsize=(16, 11)); gs = fig.add_gridspec(3, 2, height_ratios=[1, 1, 1.05], hspace=.36, wspace=.1, left=.05, right=.98, top=.87, bottom=.065)
tt = {'A': '직선 1 m: 기울기 24가지 × 위치 6곳 (144개)', 'Z': '지그재그: 기울기 ±15, 30, 45, 60, 75° (30개)', 'P': '꺾인 경로, 방향 무작위 (40개)', 'C': '곡선 경로, 방향 무작위 (40개)'}
for i, k in enumerate('AZPC'):
    ax = fig.add_subplot(gs[i//2, i%2])
    for n, p in J.items():
        if n[0] == k:
            for a, b in zip(range(0, len(p)-1, 5), range(5, len(p)+4, 5)): q = p[a:b+1]; ax.plot(q[:, 0], q[:, 1], color=cm(fold(q[:, 2]).mean()/90), lw=1.7, alpha=.9, solid_capstyle='round')
    ax.axhline(.9, color=SUB, lw=1); ax.axhline(-.95, color=SUB, lw=1); ax.plot(0, 0, '^', ms=10, color=INK, mec='white', mew=1.5, zorder=9); ax.set(xlim=(-3.3, 3.3), ylim=(-1.02, 1.02), aspect='equal', yticks=[-.5, 0, .5]); ax.set_title(tt[k], loc='left', color=INK, fontsize=14, pad=6); ax.spines[:].set_visible(False); ax.tick_params(length=0)
    if k == 'A': ax.text(.06, .12, '앵커', color=INK, fontsize=11, zorder=10, bbox=dict(fc='white', ec='none', pad=1, alpha=.8)); ax.text(3.28, .82, '벽(대략)', ha='right', va='top', color=SUB, fontsize=10)
    ax.set_xlabel('앵커 기준 복도 방향 x (m)' if k in 'PC' else '')
cax = fig.add_axes([.70, .935, .27, .014]); cb = fig.colorbar(plt.cm.ScalarMappable(cmap=cm, norm=plt.Normalize(0, 90)), cax=cax, orientation='horizontal', ticks=[0, 15, 30, 45, 60, 75, 90]); cb.outline.set_visible(False); cax.set_title('복도 방향 대비 heading 기울기 (°)', fontsize=11, color=SUB, pad=4)
H = {k: np.concatenate([p[:, 2] for n, p in J.items() if n[0] == k]) for k in 'AZPC'}
for j, (f, e, xl, t) in enumerate(((fold, np.arange(0, 91, 15), 'heading 기울기 (°)', '자세의 heading 기울기 분포'), (lambda h: np.abs(np.sin(2*h)), np.linspace(0, 1, 6), 's 기울기, 45°의 최댓값 대비 (|sin 2ψ|)', '자세의 s 기울기 분포'))):
    ax = fig.add_subplot(gs[2, j]); w = .8/4; m = np.arange(len(e)-1)
    for i, (k, c, l) in enumerate(zip('AZPC', ('#2a78d6', '#eb6834', '#1baf7a', '#eda100'), ('직선', '지그재그', '꺾인 경로', '곡선'))): ax.bar(m+(i-1.5)*w, 100*np.histogram(f(H[k])-1e-9, np.r_[-.01, e[1:]])[0]/len(H[k]), w*.88, color=c, label=l)
    ax.set_xticks(m, [f'{a:g}~{b:g}' for a, b in zip(e, e[1:])] if j == 0 else [f'{a:.1f}~{b:.1f}' for a, b in zip(e, e[1:])]); ax.set(xlabel=xl, ylabel='자세 비율 (%)'); ax.grid(axis='y', color=GRID, lw=.8); ax.set_axisbelow(True); ax.set_title(t, loc='left', color=INK, fontsize=14); ax.tick_params(length=0); ax.spines['left'].set_visible(False)
    if j == 0: ax.legend(frameon=False, ncol=4, fontsize=11, loc='upper right', bbox_to_anchor=(1, 1.02)); ax.set_ylim(0, 48)
    else: ax.set_ylim(0, 60)
fig.text(.05, .945, 'RT에서 새로 만든 짧은 궤적 254개', fontsize=19, color=INK); fig.savefig(O+'routes.png', dpi=120); plt.close(fig)
b = pd.read_csv(O+'bins.csv'); fig, X = plt.subplots(2, 2, figsize=(14, 9.6), sharex=True); fig.subplots_adjust(left=.07, right=.97, top=.80, bottom=.08, hspace=.3, wspace=.14); W = {'W1': 'RT의 s만 사용', 'W2': 'RT의 s + 실측에서 본 오차 추가'}
q = b[b.ver == 'A1']
for j, w in enumerate(W):
    d = q[q.world == w]; ax = X[0, j]
    for a, l in (('DR', 'DR'), ('range', '거리만'), ('all', '거리 + s 모두')): ax.plot(d.fold, d[a], color=C[a], lw=2, marker='o', ms=7, mec='white', mew=1.2, label=l, ls='-')
    ax.fill_between(d.fold, d.range-d.lo, d.range-d.hi, color=C['all'], alpha=.13, lw=0); ax.set(ylim=(1.7, 2.6), ylabel='heading RMSE (°)' if j == 0 else ''); ax.set_title(W[w], loc='left', color=INK, fontsize=14)
    ax = X[1, j]; ax.axhline(0, color=SUB, lw=1)
    for a, l, m in (('axis', '0·90° 근처 s 빼기', 'o'), ('flat', '기울기가 작은 s 빼기', 's'), ('diag', '45° 근처 s 빼기', '^')): ax.plot(d.fold, d['d_'+a], color=C[a], lw=2, marker=m, ms=7, mec='white', mew=1.2, label=l)
    ax.set(ylim=(-.2, .4), ylabel='s를 모두 쓸 때와의 차이 (°)' if j == 0 else '', xlabel='복도 방향 대비 경로 기울기 (°)', xticks=[0, 15, 30, 45, 60, 75, 90])
    if j == 0: ax.text(1, .365, '0보다 위: s를 빼서 나빠진 것', color=SUB, fontsize=11)
for ax in X.flat: ax.grid(axis='y', color=GRID, lw=.8); ax.set_axisbelow(True); ax.tick_params(length=0); ax.spines['left'].set_visible(False)
fig.legend(*X[0, 0].get_legend_handles_labels(), loc='upper left', bbox_to_anchor=(.06, .885), ncol=3, frameon=False, fontsize=12); fig.legend(*X[1, 0].get_legend_handles_labels(), loc='upper left', bbox_to_anchor=(.06, .47), ncol=3, frameon=False, fontsize=12)
fig.text(.07, .95, '경로 기울기별 heading 오차: 직선 1 m, 33초', fontsize=19, color=INK); fig.text(.07, .905, '144개 직선, 경로마다 200회. 시작 heading 오차 3° (1σ). DR과 거리만은 거의 겹침. 음영은 s 이득의 95 % 구간. RT 안에서의 비교이며 실측 성능이 아님.', fontsize=12, color=SUB)
fig.savefig(O+'heading_vs_inclination.png', dpi=120)

n = {'A1': '직선 1 m, 33초', 'A2': '같은 직선 1 m를 6번 왕복, 198초', 'A3': '직선 0.5 m, 33초'}; k = {'fold': '경로 기울기(도)', 'n': '경로 수', 'DR': 'DR heading(도)', 'range': '거리만 heading(도)', 'all': '거리+s 모두 heading(도)', 'h_axis': '0·90도 근처 s 빼기 heading(도)', 'h_flat': '기울기 작은 s 빼기 heading(도)', 'h_diag': '45도 근처 s 빼기 heading(도)', 'gain': 's 이득(도)', 'lo': 's 이득 95% 아래', 'hi': 's 이득 95% 위', 'pos': 's가 도움된 경로 비율', 'xy_DR': 'DR position(cm)', 'xy_range': '거리만 position(cm)', 'xy_all': '거리+s 모두 position(cm)'}
t = b.assign(궤적=b.ver.map(n), s종류=b.world.map(W))[['궤적', 's종류', *k]].rename(columns=k); t.round(3).to_csv(O+'table_ko.csv', index=False, encoding='utf-8-sig')
