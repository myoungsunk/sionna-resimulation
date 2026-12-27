"""시스템 Python 3.13(matplotlib 있음)으로 실행: 두 경로의 헤딩과 대각선 띠."""
from pathlib import Path
import numpy as np, matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
B = Path(__file__).resolve().parents[1]; plt.rcParams['font.family'] = 'Malgun Gothic'; plt.rcParams['axes.unicode_minus'] = False
fig, ax = plt.subplots(figsize=(10, 4.2), dpi=150)
for s in (45, -45): ax.axhspan(s-7.5, s+7.5, color='#e1f0ee', lw=0)
for k, c, ls in (('P0F', '#15507a', '-'), ('P45F', '#bd5820', (0, (5, 3)))):
    d = np.genfromtxt(B/f'plans/dev00_{k}_truth20hz.csv', delimiter=',', names=True); ax.plot(d['t_s'], d['yaw_deg'], color=c, ls=ls, lw=2, label=f'{k}: {"축" if k == "P0F" else "대각선"}에서 추가 정지')
f = np.genfromtxt(B/'plans/fig06_digitized.csv', delimiter=',', names=True); ax.plot(f['t_s'][::10], f['P0F_deg'][::10], 'o', ms=4, mfc='none', color='#15507a', label='계획서 06쪽 그림에서 읽은 P0F'); ax.plot(f['t_s'][::10], f['P45F_deg'][::10], 's', ms=4, mfc='none', color='#bd5820', label='같은 그림의 P45F')
ax.set(xlabel='시간 (초)', ylabel='헤딩 (°)', yticks=range(-90, 91, 45), xlim=(0, 108), title='dev00 잠정 경로의 헤딩. 옅은 띠는 대각선 범위(37.5° 초과)'); ax.grid(axis='y', color='#ccd'); ax.spines[['top', 'right']].set_visible(False)
ax.legend(frameon=False, fontsize=8, loc='lower left'); fig.tight_layout(); fig.savefig(B/'plans/dev00_heading.png')
