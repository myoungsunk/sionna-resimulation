# 경로 위 탐침 성공 여부와 수신 세기(Tag가 받은 A·B 탐침의 rx_dbm). 읽기 전용.
import csv, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['font.family'] = 'Malgun Gothic'; plt.rcParams['axes.unicode_minus'] = False
TILE, Y0, X0 = 0.60, -0.23, 0.09   # X0: 캐스터 튐 위상에서 추정(0.06~0.15), 실측 아님
WALL_L, WALL_R = 0.973, -1.005
D = {n: list(csv.DictReader(open('FLOOR_TILE_MAP_20261211/rf_points_%s.csv' % n))) for n in ('B', 'C2')}
allv = [float(r[k]) for rows in D.values() for r in rows for k in ('A_dbm', 'B_dbm') if r[k]]
vmin, vmax = np.percentile(allv, 1), np.percentile(allv, 99)
fig, axs = plt.subplots(4, 1, figsize=(16, 17))
for ax, (n, leg) in zip(axs, [('B', 'A'), ('B', 'B'), ('C2', 'A'), ('C2', 'B')]):
    rows = D[n]; ok = [r for r in rows if r[leg+'_rx'] == '1']; bad = [r for r in rows if r[leg+'_rx'] != '1']
    both = sum(r['A_rx'] == '1' and r['B_rx'] == '1' for r in rows)
    ax.axhspan(WALL_R, WALL_L, color='#f4f4f4'); ax.axhline(WALL_L, color='k', lw=2); ax.axhline(WALL_R, color='k', lw=2)
    for k in range(-2, 3):
        if WALL_R < Y0+TILE*k < WALL_L: ax.axhline(Y0+TILE*k, color='#c77700', lw=1, alpha=.7)
    for k in range(-4, 12): ax.axvline(X0+TILE*k, color='#c77700', lw=.8, ls='--', alpha=.7)
    sc = ax.scatter([float(r['x']) for r in ok], [float(r['y']) for r in ok], c=[float(r[leg+'_dbm']) for r in ok], cmap='turbo', vmin=vmin, vmax=vmax, s=14)
    ax.scatter([float(r['x']) for r in bad], [float(r['y']) for r in bad], marker='x', c='k', s=60, lw=2, label='탐침 %s 수신 실패 %d회' % (leg, len(bad)))
    ax.plot(0, 0, 'g^', ms=11)
    ax.set_aspect('equal'); ax.set_xlim(-2.1, 6.6); ax.set_ylim(-1.12, 1.12); ax.legend(loc='upper left', fontsize=9)
    ax.set_title('%s (R13) 탐침 %s  |  전체 %d회 중 %s 수신 %d회, A·B 둘 다 수신 %d회  |  색: Tag 수신 세기 [dBm]' % (n, leg, len(rows), leg, len(ok), both))
    ax.set_ylabel('y [m]'); fig.colorbar(sc, ax=ax, pad=0.01, fraction=0.012)
axs[-1].set_xlabel('복도 방향 x [m] (P01 기준). 주황: 타일 틈(가로 틈 위치는 추정)')
fig.tight_layout(); fig.savefig('FLOOR_TILE_MAP_20261211/rf_power_map_B_C2.png', dpi=110)
for n, rows in D.items():
    for leg in 'AB':
        v = np.array([float(r[leg+'_dbm']) for r in rows if r[leg+'_dbm']]); print(n, leg, 'dBm min/med/max', v.min().round(1), np.median(v).round(1), v.max().round(1))
    f = [(round(float(r['x']), 1)) for r in rows if not (r['A_rx'] == '1' and r['B_rx'] == '1')]
    print(n, 'not-both by x bin', {k: f.count(k) for k in sorted(set(int(q) for q in f))} , np.unique(np.floor(f), return_counts=True))
