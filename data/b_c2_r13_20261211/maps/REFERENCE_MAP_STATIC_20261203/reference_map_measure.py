"""Audit: dimensions of the static-scan reference map against the user's tape values, a figure, and a ROS-style
pgm/yaml (2 cm; occupied = cells seen in >= 2 scans). usage: reference_map_measure.py <out dir>"""
import sys, json, math, numpy as np
OUT = sys.argv[1]; z = np.load(OUT + '/reference_map_points.npz'); P, N = z['xy_m'], z['scans']; S = json.load(open(OUT + '/reference_map_scans.json'))
L = 12.258; Q = P[N >= 2]
print('points: all %d, in >= 2 scans %d' % (len(P), len(Q)))
# end walls in the map
for name, lo, hi in (('rear', -.6, .6), ('front', L - .6, L + .6)):
    v = Q[(np.abs(Q[:, 1]) < .5) & (Q[:, 0] > lo) & (Q[:, 0] < hi), 0]; h, e = np.histogram(v, bins=np.arange(lo, hi, .01)); i = h.argmax()
    w = v[np.abs(v - e[i]) < .04]; print('%s end wall face in the map: x = %.3f m (points %d, 5..95 %% %.3f..%.3f)' % (name, np.median(w), len(w), np.percentile(w, 5), np.percentile(w, 95)))
both = [(s['tag'], 100 * (s['rear']['d'] + s['front']['d'] - L), s['rear']['n'], s['front']['n']) for s in S if not s.get('flipped') and s['rear'] and s['front'] and min(s['rear']['n'], s['front']['n']) >= 20]
d = np.array([b[1] for b in both]); print('LiDAR-only length (forward scans, both end walls with >= 20 points, n=%d): L + median %+.1f cm (min %+.1f, max %+.1f) = %.1f cm' % (len(d), np.median(d), d.min(), d.max(), 100 * L + np.median(d)))
def face(y, sg):
    y = sg * y[sg * y > .5]; y = y[y < 2.3]
    if len(y) < 8: return None
    h, e = np.histogram(y, bins=np.arange(.5, 2.3, .01)); h = np.convolve(h, np.ones(3), 'same'); i = int(np.flatnonzero(h >= .4 * h.max())[0]); i = i + int(np.argmax(h[i:i + 7])); return float(np.median(y[np.abs(y - e[i] - .005) < .02]))   # centre of the innermost wall: the peak within 6 cm outward of its inner edge
rows = []
for x in np.arange(.1, L - .05, .1):
    s = Q[np.abs(Q[:, 0] - x) < .05, 1]; a, b = face(s, 1), face(s, -1); rows.append((x, a, b))
print('\nx from rear wall (m) | left face cm | right face cm | width cm')
for x, a, b in rows[::2]: print('%5.1f | %s | %s | %s' % (x, '%6.1f' % (100 * a) if a else '   -  ', '%6.1f' % (100 * b) if b else '   -  ', '%6.1f' % (100 * (a + b)) if a and b else '-'))
R = np.array([(x, a, b) for x, a, b in rows if a and b]); wd = 100 * (R[:, 1] + R[:, 2])
def seg(name, lo, hi, tape):
    m = (R[:, 0] >= lo) & (R[:, 0] <= hi); v = wd[m]
    print('%-46s x %.1f..%.1f m: map median %.1f cm (min %.1f, max %.1f, n %d) | tape %s' % (name, lo, hi, np.median(v), v.min(), v.max(), len(v), tape)); return float(np.median(v))
print()
res = dict(A1_rear=seg('A1 plain width, rear part', .3, 2.3, '197.6~203'), B3A1=seg('B3+A1 right recess to left wall', 2.8, 3.3, '274.5'), B5B3A1=seg('B5+B3+A1 both recessed', 3.7, 4.5, '294.3'),
           B6=seg('B6 narrow part', 5.0, 5.6, '179.7'), A1_front=seg('A1 plain width, front part', 6.0, 10.4, '197.6~203'))
# corners along x: where the right / left face steps by > 10 cm
for name, col in (('left', 1), ('right', 2)):
    st = [(R[i, 0] + .05, 100 * (R[i + 1, col] - R[i, col])) for i in range(len(R) - 1) if abs(R[i + 1, col] - R[i, col]) > .10 and R[i + 1, 0] - R[i, 0] < .15]
    print('%s wall steps (x from rear wall m, change cm): %s' % (name, ', '.join('%.2f (%+.0f)' % t for t in st)))
json.dump(dict(res, profile=[[float(x), a, b] for x, a, b in rows]), open(OUT + '/reference_map_dimensions.json', 'w'))
# pgm / yaml, 2 cm
r = .02; x0, y0 = -3.5, -3.0; nx, ny = int(19.5 / r), int(6.0 / r); img = np.full((ny, nx), 205, np.uint8)
i, j = ((Q[:, 0] - x0) / r).astype(int), ((Q[:, 1] - y0) / r).astype(int); m = (i >= 0) & (i < nx) & (j >= 0) & (j < ny); img[ny - 1 - j[m], i[m]] = 0
open(OUT + '/reference_map_2cm.pgm', 'wb').write(b'P5\n%d %d\n255\n' % (nx, ny) + img.tobytes())
open(OUT + '/reference_map_2cm.yaml', 'w').write('image: reference_map_2cm.pgm\nresolution: %.3f\norigin: [%.3f, %.3f, 0.0]\nnegate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.196\n# x = along the corridor from the rear end wall, y = from the corridor centre line (+ left). Occupied cells only; everything else unknown (205).\n' % (r, x0, y0))
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, os
from matplotlib import font_manager
fp = '/mnt/c/Windows/Fonts/malgun.ttf'
if os.path.exists(fp): font_manager.fontManager.addfont(fp); plt.rcParams['font.family'] = font_manager.FontProperties(fname=fp).get_name()
plt.rcParams['axes.unicode_minus'] = False
fig, ax = plt.subplots(2, 1, figsize=(19, 9.5), gridspec_kw=dict(height_ratios=[1.5, 1]))
a = ax[0]; a.scatter(P[N < 2, 0], P[N < 2, 1], s=.3, color='#bbbbbb', rasterized=True); a.scatter(Q[:, 0], Q[:, 1], s=.5, color='#222222', rasterized=True)
for s in S:
    if s.get('stage') in ('CORE', 'FITTED'): a.plot(s['x'], s['y'], 'o', ms=3.5, color='#d62728' if s['tag'].startswith('main') else '#1f77b4')
p1 = [s for s in S if s['tag'] == 'main:b:P001'][0]['x']
for n in range(1, 29): a.axvline(p1 + .30 * (n - 1), color='#2ca02c', lw=.4, alpha=.5)
def arrow(x, ya, yb, text):
    a.annotate('', xy=(x, ya), xytext=(x, yb), arrowprops=dict(arrowstyle='<->', color='#9467bd', lw=1.3)); a.text(x + .05, (ya + yb) / 2, text, color='#9467bd', fontsize=9, va='center')
def at(x): k = int(np.argmin(np.abs(R[:, 0] - x))); return R[k, 1], -R[k, 2]
for x, lab, key, tape in ((1.3, 'A1', 'A1_rear', '197.6~203'), (3.05, 'B3+A1', 'B3A1', '274.5'), (4.1, 'B5+B3+A1', 'B5B3A1', '294.3'), (5.3, 'B6', 'B6', '179.7'), (8.2, 'A1', 'A1_front', '197.6~203')):
    ya, yb = at(x); arrow(x, ya, yb, '%s 지도 %.1f\n줄자 %s' % (lab, res[key], tape))
a.annotate('', xy=(0, -2.55), xytext=(L, -2.55), arrowprops=dict(arrowstyle='<->', color='#9467bd', lw=1.3)); a.text(L / 2, -2.45, '전체 길이: 줄자 1,225.8 cm (앞쪽 끝 벽은 줄자 값으로 놓음). LiDAR만으로 잰 값 %.1f cm' % (100 * L + np.median(d)), color='#9467bd', ha='center', fontsize=9)
a.set_xlim(-3.2, 15.8); a.set_ylim(-2.8, 2.6); a.set_aspect('equal'); a.set_xlabel('뒤쪽 끝 벽에서의 거리 (m)   초록 세로선 = 본 주행 P001 자리에서 0.30 m 간격(P001~P028), 빨간 점 = 본 주행 0° 캡처, 파란 점 = 지도 주행 정지 스캔'); a.set_ylabel('복도 가운데 선에서 (m, + 왼쪽)')
a.set_title('기준 지도: 정지 스캔 %d장을 끝 벽 거리와 옆벽으로 하나씩 놓은 것 (검은 점 = 두 장 이상에서 본 점, 회색 = 한 장에서만 본 점)' % sum(s.get('stage') in ('CORE', 'FITTED') for s in S))
b = ax[1]; b.plot(R[:, 0], wd, '.-', ms=3, lw=.8, color='#222222'); b.set_ylim(170, 310); b.grid(alpha=.3)
for y, t in ((197.6, '줄자 A1 197.6'), (203, '줄자 A1 203'), (179.7, '줄자 B6 179.7'), (274.5, '줄자 B3+A1 274.5'), (294.3, '줄자 B5+B3+A1 294.3')): b.axhline(y, color='#9467bd', lw=.8, ls='--'); b.text(12.3, y, t, color='#9467bd', fontsize=8, va='bottom')
b.set_xlim(-3.2, 15.8); b.set_xlabel('뒤쪽 끝 벽에서의 거리 (m)'); b.set_ylabel('벽에서 벽까지의 폭 (cm)'); b.set_title('지도에서 0.1 m마다 잰 폭과 줄자 값')
fig.tight_layout(); fig.savefig(OUT + '/reference_map.png', dpi=110); print('saved figure')
