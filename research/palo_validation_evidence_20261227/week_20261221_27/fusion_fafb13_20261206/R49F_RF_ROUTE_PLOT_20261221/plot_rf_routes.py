"""12-20 PM RF teach runs (02-CW t02cw, 03-010 t03010, 03-020 t03020): route + RF row positions in the common P001 frame.
usage: python -B plot_rf_routes.py <R49F_FIELD_20261220 dir> <out.png>
Poses: each run's corrected_odom (rf_odom.jsonl / rf_location_labels.json, run-start frame), moved into the P001 frame by
2D ICP of the run's start scan (scans/P001.npz) against R49F P001_start_ref.npz, seeded from the approach moves. Offline, PC files only."""
import glob, json, sys
import numpy as np
from scipy.spatial import cKDTree
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

F, OUT = sys.argv[1], sys.argv[2]
# name, run dir, color (dataviz categorical slots 1-3), ICP seed x, y, deg from the approach moves out of P001
RUNS = [('02-CW teach', 't02cw', '#257de0', 0.855, 0.0, 0.0),
        ('03-010 teach', 't03010', '#f47230', 0.585, -0.242, 0.0),
        ('03-020 teach', 't03020', '#00b894', 0.585, -0.242, 0.0)]
INK, INK2, SCAN = '#191919', '#666666', '#b4b4b4'
plt.rcParams.update({'font.family': 'Malgun Gothic', 'axes.unicode_minus': False, 'font.size': 9})


def rot(a): return np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])


def compose(a, b):
    c, s = np.cos(a[2]), np.sin(a[2])
    return np.array([a[0] + c * b[0] - s * b[1], a[1] + s * b[0] + c * b[1], a[2] + b[2]])


def icp(ref, c, seed):
    T = cKDTree(ref); best = None
    for da in (-5, 0, 5):
        for dx in (-.1, 0, .1):
            for dy in (-.1, 0, .1):
                a, t = np.radians(seed[2] + da), np.array([seed[0] + dx, seed[1] + dy])
                for _ in range(50):
                    p = c @ rot(a).T + t; dd, i = T.query(p); m = dd < .3
                    if m.sum() < 20: break
                    q, pm = ref[i[m]], p[m]; mp, mq = pm.mean(0), q.mean(0)
                    U, _, Vt = np.linalg.svd((pm - mp).T @ (q - mq)); R = Vt.T @ U.T
                    a += np.arctan2(R[1, 0], R[0, 0]); t = R @ t + mq - R @ mp
                else:
                    dd, _ = T.query(c @ rot(a).T + t)
                    if best is None or np.median(dd) < best[1]: best = (np.array([t[0], t[1], a]), np.median(dd), (dd < .05).mean())
    return best


def scan_xy(r, amin, ainc, rmin, rmax, cfg):
    # same convention as the kit's scan_quality.points(): mount yaw added to beam angle, mount xy offset
    r = np.asarray(r, float); a = amin + np.arange(len(r)) * ainc + cfg['laser_yaw_rad']
    ok = np.isfinite(r) & (r >= max(.01, rmin)) & (r <= rmax)
    x = cfg['laser_xy_m'][0] + r * np.cos(a); y = cfg['laser_xy_m'][1] + r * np.sin(a)
    ok &= np.hypot(x, y) > cfg.get('self_filter_radius_m', .2)
    return np.c_[x[ok], y[ok]]


def world(pose, xy):
    return xy @ rot(pose[2]).T + pose[:2]


ref = np.load(F + '/P001_start_ref.npz')['cloud']
mapxy, runs = [world(np.zeros(3), ref)], []
for name, tag, col, *seed in RUNS:
    c = f'{F}/x/{tag}/run_{tag}/F6_execute_E1/collection/capture'
    cfg = json.load(open(c + '/capture.json'))['config']['robot']  # only robot geometry is read
    start, med, inl = icp(ref, np.load(c + '/scans/P001.npz')['cloud'], seed)
    path = np.array([compose(start, json.loads(l)['corrected_odom']) for l in open(c + '/rf_odom.jsonl')])
    L = json.load(open(c + '/rf_location_labels.json'))
    rf = [(compose(start, r['odom']['corrected_odom']), r['status']) for r in L['rows']]
    for f in sorted(glob.glob(c + '/keyframes/K*.npz')):
        z = np.load(f)
        mapxy.append(world(compose(start, z['corrected_odom']), scan_xy(z['ranges'], z['angle_min'], z['angle_inc'], z['range_min'], z['range_max'], cfg)))
    stop = None
    if L.get('partial'):
        prog = json.load(open(c + '/route_progress.json'))
        stop = (path[-1], L['partial']['failure'].split(': ')[-1], prog['station_index'])
    runs.append(dict(name=name, col=col, start=start, med=med, inl=inl, path=path, rf=rf, stop=stop))
    print(f'{name}: start in P001 frame x {start[0]:.3f} y {start[1]:.3f} yaw {np.degrees(start[2]):.1f} deg '
          f'(ICP median {med:.3f} m, inlier5cm {inl:.2f}); odom rows {len(path)}, RF rows {len(rf)}, end {path[-1].round(3)}')

M = np.vstack(mapxy); P = np.vstack([r['path'][:, :2] for r in runs])
lo, hi = np.minimum(P.min(0), 0) - [.3, .9], P.max(0) + [.4, .9]
M = M[(M[:, 0] > lo[0]) & (M[:, 0] < hi[0]) & (M[:, 1] > lo[1]) & (M[:, 1] < hi[1])]

fig = plt.figure(figsize=(13, 13))
gs = fig.add_gridspec(4, 1, height_ratios=[1.5, 1, 1, 1], hspace=.42)
axes = [fig.add_subplot(gs[i]) for i in range(4)]


def base(ax):
    ax.scatter(M[:, 0], M[:, 1], s=1, c=SCAN, linewidths=0, zorder=1)
    ax.plot(0, 0, marker='*', ms=13, color=INK, mec='white', mew=1, zorder=6)
    ax.annotate('P001', (0, 0), xytext=(-6, -14), textcoords='offset points', color=INK, fontsize=8.5, ha='right')
    ax.set_aspect('equal'); ax.set_xlim(lo[0], hi[0]); ax.set_ylim(lo[1], hi[1])
    ax.grid(color='#efefef', lw=.8, zorder=0)
    for sp in ax.spines.values(): sp.set_color('#cccccc')
    ax.tick_params(colors=INK2); ax.set_xlabel('x [m] (P001 기준)', color=INK2); ax.set_ylabel('y [m]', color=INK2)


def draw(ax, r, split_status):
    p = r['path']
    ax.plot(p[:, 0], p[:, 1], color=r['col'], lw=2, zorder=3, solid_capstyle='round', label=f"{r['name']} 궤적")
    pts = np.array([q[:2] for q, _ in r['rf']]); obs = np.array([s == 'LIDAR_OBSERVED' for _, s in r['rf']])
    if split_status:
        ax.scatter(*pts[obs].T, s=16, c=r['col'], edgecolors='white', linewidths=.6, zorder=4, label=f'RF 행, 라이다 관측 ({obs.sum()})')
        ax.scatter(*pts[~obs].T, s=16, facecolors='white', edgecolors=r['col'], linewidths=1, zorder=5, label=f'RF 행, odom만 ({(~obs).sum()})')
    else:
        ax.scatter(*pts.T, s=12, c=r['col'], edgecolors='white', linewidths=.5, zorder=4, label=f"{r['name']} RF 행 ({len(pts)})")
    s = r['start']; ax.plot(*s[:2], marker='o', ms=8, mfc='white', mec=r['col'], mew=2, zorder=6)
    if r['stop']:
        q, why, st = r['stop']
        ax.plot(*q[:2], marker='X', ms=13, color=INK, mec='white', mew=1, zorder=7)
        ax.annotate(f'03-020 정지: station {st}\n{why}', q[:2], xytext=(-16, 14), textcoords='offset points', ha='right', color=INK, fontsize=8.5,
                    arrowprops=dict(arrowstyle='-', color=INK2, lw=.8))


for r in runs: draw(axes[0], r, False)
base(axes[0])
axes[0].legend(loc='upper left', bbox_to_anchor=(1.01, 1), frameon=False, fontsize=8.5)
axes[0].set_title('12-20 오후 RF 기록 run 3개 — 궤적(선)과 RF 측정 행 위치(점), 공통 P001 좌표계 (회색 = 라이다 키프레임)', loc='left', color=INK, fontsize=11)
for ax, r in zip(axes[1:], runs):
    draw(ax, r, True); base(ax)
    ax.legend(loc='upper left', bbox_to_anchor=(1.01, 1), frameon=False, fontsize=8.5)
    ax.set_title(f"{r['name']} — RF {len(r['rf'])}행 (출발 ○, ICP 중앙 잔차 {r['med'] * 100:.1f} cm)", loc='left', color=INK, fontsize=10)
fig.text(.01, .008, '위치 = 각 run의 corrected odom(라이다 보정 odom)을 출발 스캔 ICP로 P001 좌표계에 옮긴 값. RF 점 = rf_location_labels.json 각 행의 odom 위치. '
         '03-020은 회전 누락 판정으로 멈춘 run이라 끝부분 방향에 오차가 있을 수 있음.', color=INK2, fontsize=8)
fig.savefig(OUT, dpi=150, facecolor='white', bbox_inches='tight')
print('saved', OUT, 'map points', len(M))
