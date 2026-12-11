"""Audit: corridor reference map from scans taken while the robot stood still. Read only on the inputs. PC only.
Every scan is placed on its own (no scan-to-scan chaining):
  along     = LiDAR distance to the nearer end wall (x from the rear end wall; the front wall is at the tape length L)
  lateral, heading = the two side walls (shared functions of ALONG_REFERENCE_CHECK_20261203/along_methods.py, which
              are the audit's station_map.walls / end_wall_range.py).
Step 1 (core): forward-facing scans whose wall width is the plain corridor width.  Step 2: every other scan keeps its
end-wall x and gets lateral + heading (and, for the return scans, the facing direction) from the best overlap with the
core map.  usage: reference_map.py <along_methods.py> <MAP_RUN scans dir> <scratchpad> <out dir>"""
import sys, math, json, os, glob, hashlib
import numpy as np
from scipy.spatial import cKDTree
src = open(sys.argv[1], encoding='utf-8').read().split('# --- map run')[0].replace('MAIN, MAPRUN, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])', '')
exec(compile(src, 'along_methods_head', 'exec'))
SCANS, SP, OUT = sys.argv[2], sys.argv[3], sys.argv[4]
L = 12.258; PLAIN = (1.955, 2.005); CAP = 'F6_execute_E1/collection/capture/scans/P001.npz'
items = []
for d in sorted(glob.glob(SCANS + '/*')):
    t = os.path.basename(d); f = '%s/%s_static.npz' % (d, t)
    if os.path.isfile(f): items.append(dict(tag='map:' + t, file=f, src='MAP_RUN_P001_P028_20261203/scans/%s/%s_static.npz' % (t, t)))
for run, n0, cnt in (('b', 1, 10), ('c', 10, 7), ('e', 16, 3), ('g', 19, 3), ('h', 22, 3), ('i', 24, 1)):
    for i in range(1, cnt + 1):
        f = '%s/main%s/P%03d/%s' % (SP, run, i, CAP)
        if os.path.isfile(f): items.append(dict(tag='main:%s:P%03d' % (run, n0 + i - 1), file=f, src='main run %s station folder P%03d, scans/P001.npz (0 deg opening capture)' % (run, i)))
R2 = lambda a: np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
for it in items:
    z = np.load(it['file'], allow_pickle=False); p = points(z); w = walls(p); q = frame(p, w); e = end_walls(q)
    it.update(sha256=hashlib.sha256(open(it['file'], 'rb').read()).hexdigest(), p=p, q=q, heading_deg=math.degrees(w['th']), lateral_cm=100 * w['lateral'], width_cm=100 * w['width'],
              rear=e['rear'], front=e['front'], plain=PLAIN[0] <= w['width'] <= PLAIN[1])
def along(it, flipped=False):
    """x of the wheel-axle centre from the rear end wall, by the nearer end wall (flipped: the robot faces the rear wall)."""
    a, b = (it['front'], it['rear']) if flipped else (it['rear'], it['front'])      # a = toward the rear end wall
    c = [(a['d'], 'rear', a['d'])] if a and a['n'] >= 5 else []
    c += [(b['d'], 'front', L - b['d'])] if b and b['n'] >= 5 else []
    if not c: return None, None
    d, name, x = min(c); return x, name
forward = lambda t: t.startswith('main:') or t.split(':')[1] in ('P001_pre', 'P007_arr', 'P007_fix', 'P013_arr', 'P013_fix', 'P019_arr', 'P019_fix', 'P025_arr', 'P025_fix', 'P028_arr', 'P028_stop', 'P028_fwd')
core = []
for it in items:
    if forward(it['tag']) and it['plain']:
        x, name = along(it)
        if x is None: continue
        it.update(x=x, x_from=name, y=it['lateral_cm'] / 100, th=-math.radians(it['heading_deg']), flipped=False, stage='CORE'); core.append(it)
def world(it): return it['q'] + np.array([it['x'], 0.]) if it['stage'] == 'CORE' else (R2(it['th']) @ it['p'].T).T + np.array([it['x'], it['y']])
vox = lambda P, v=.01: np.unique(np.round(P / v).astype(np.int64), axis=0) * v
cm = vox(np.vstack([world(it) for it in core])); tree = cKDTree(cm)
print('core scans %d, core map points %d' % (len(core), len(cm)))
def place(it):
    best = None
    for flipped in ((False,) if forward(it['tag']) else (False, True)):
        x, name = along(it, flipped)
        if x is None: continue
        p = it['p'][np.linalg.norm(it['p'], axis=1) < 6.0]; base = math.pi if flipped else 0.
        h0 = -math.radians(it['heading_deg'])
        for dth in np.radians(np.arange(-4, 4.01, .2)):
            w = (R2(base + h0 + dth) @ p.T).T
            for y in np.arange(-.30, .301, .01):
                d, _ = tree.query(w + np.array([x, y]), distance_upper_bound=.03); s = float(np.isfinite(d).mean())
                if best is None or s > best[0]: best = (s, x, y, base + h0 + dth, flipped, name)
    if best is None: return False
    s, x, y, th, flipped, name = best
    for dth in np.radians(np.arange(-.2, .201, .05)):                      # fine
        w = (R2(th + dth) @ p.T).T
        for dy in np.arange(-.01, .0101, .0025):
            d, _ = tree.query(w + np.array([x, y + dy]), distance_upper_bound=.03); s2 = float(np.isfinite(d).mean())
            if s2 > best[0]: best = (s2, x, y + dy, th + dth, flipped, name)
    it.update(score=best[0], x=best[1], y=best[2], th=best[3], flipped=best[4], x_from=best[5], stage='FITTED'); return True
for it in items:
    if it.get('stage') != 'CORE' and not place(it): it['stage'] = 'NOT_PLACED'
print('\ntag | stage | x from rear wall (m), by | y cm | heading deg | facing | walls in the scan: heading lateral width | rear d(n) front d(n) | rear+front-L cm | overlap score')
for it in items:
    if it['stage'] == 'NOT_PLACED': print('%-18s NOT_PLACED' % it['tag']); continue
    r, f = it['rear'], it['front']; both = (100 * (r['d'] + f['d'] - L)) if r and f and r['n'] >= 5 and f['n'] >= 5 else None
    print('%-18s %-6s %7.3f %-5s %6.1f %7.2f %s | %6.2f %6.1f %6.1f | %s %s | %s | %s' % (it['tag'], it['stage'], it['x'], it['x_from'], 100 * it['y'], math.degrees(it['th']) % 360 if it['flipped'] else math.degrees(it['th']),
          'REAR' if it['flipped'] else 'FRONT', it['heading_deg'], it['lateral_cm'], it['width_cm'], '%.3f(%d)' % (r['d'], r['n']) if r else '-', '%.3f(%d)' % (f['d'], f['n']) if f else '-',
          '%+.1f' % both if both is not None else '-', '%.2f' % it['score'] if 'score' in it else '-'))
placed = [it for it in items if it['stage'] != 'NOT_PLACED']
W = [world(it) for it in placed]
cells = {}
for k, w in enumerate(W):
    for c in set(map(tuple, np.round(w / .01).astype(np.int64))): cells.setdefault(c, set()).add(k)
P = np.array([c for c in cells], float) * .01; N = np.array([len(cells[c]) for c in cells])
print('\nmap points (1 cm cells) %d, seen in >= 2 scans %d, >= 3 scans %d' % (len(P), int((N >= 2).sum()), int((N >= 3).sum())))
np.savez_compressed(OUT + '/reference_map_points.npz', xy_m=P, scans=N)
json.dump([dict({k: v for k, v in it.items() if k not in ('p', 'q', 'file')}) for it in items], open(OUT + '/reference_map_scans.json', 'w'), indent=1)
