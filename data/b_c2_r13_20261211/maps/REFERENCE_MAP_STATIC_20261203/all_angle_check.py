"""Audit: do the 36-angle captures of the main run (27 stations x 36 headings, already on the PC) confirm the reference
map's results and its stated limits? Read only on the inputs. PC only. No scan-to-scan matching: every scan is rotated
by its nominal sweep angle (label Pkkk = (k-1)*10 deg), then heading/lateral from the side walls and the end-wall
distances by the shared functions of along_methods.py.
 A  rear + front - L by facing angle (both end walls with >= 5 points)   -> is the far end wall read long when facing back?
 B  wall-to-wall widths read inside single scans, in x windows of the map (x from the nearer end wall)
usage: all_angle_check.py <along_methods.py> <scratchpad> <out json>"""
import sys, math, json, os
import numpy as np
src = open(sys.argv[1], encoding='utf-8').read().split('# --- map run')[0].replace('MAIN, MAPRUN, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])', '')
exec(compile(src, 'along_methods_head', 'exec'))
SP, OUT = sys.argv[2], sys.argv[3]
L = 12.258
REG = (('A1_rear', 1.0, 2.5, 197.0), ('B3+A1', 2.95, 3.45, 279.0), ('B5+B3+A1', 3.7, 4.55, 296.0), ('B6', 5.0, 5.6, 180.0), ('A1_front', 6.5, 9.5, 198.0),
       ('x10.7-10.9', 10.7, 10.9, 204.0), ('x11.2-11.8', 11.2, 11.8, None))
R2 = lambda a: np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])


def width(q, x, x0, x1):
    """wall centre to wall centre inside one scan, corridor x window [x0, x1] (map x; the scan's own x = map x - x)."""
    m = (q[:, 0] + x >= x0) & (q[:, 0] + x <= x1); y = q[m, 1]
    if len(y) < 12: return None
    h, e = np.histogram(y, bins=np.arange(-2.6, 2.601, 0.01)); c = .5 * (e[:-1] + e[1:])
    k = np.convolve(h, np.ones(3), 'same'); Lm = c > 0.45; Rm = c < -0.45
    iL = np.flatnonzero(Lm)[np.argmax(k[Lm])]; iR = np.flatnonzero(Rm)[np.argmax(k[Rm])]
    if k[iL] < 6 or k[iR] < 6: return None
    yl = np.median(y[np.abs(y - c[iL]) < 0.025]); yr = np.median(y[np.abs(y - c[iR]) < 0.025])
    return dict(w=100 * float(yl - yr), n=int(min(k[iL], k[iR])), dist=float(abs(.5 * (x0 + x1) - x)))


rows = []
for run, n0, cnt in (('b', 1, 10), ('c', 10, 7), ('e', 16, 3), ('g', 19, 3), ('h', 22, 3), ('i', 24, 1)):
    for i in range(1, cnt + 1):
        for k in range(1, 37):
            f = '%s/main%s/P%03d/F6_execute_E1/collection/capture/scans/P%03d.npz' % (SP, run, i, k)
            if not os.path.isfile(f): continue
            a = math.radians(10 * (k - 1)); p = (R2(a) @ points(np.load(f, allow_pickle=False)).T).T
            tot = 0.
            for _ in range(4):                                             # walls() searches +-6 deg only: re-centre until inside
                w = walls(p)
                if abs(math.degrees(w['th'])) < 4: break
                tot += w['th']; p = (R2(-w['th']) @ p.T).T
            w = walls(p); tot += w['th']; q = frame(p, w); e = end_walls(q); r, fr = e['rear'], e['front']
            ok = lambda v: v is not None and v['n'] >= 5
            x = r['d'] if ok(r) and (not ok(fr) or r['d'] <= fr['d']) else (L - fr['d'] if ok(fr) else None)
            row = dict(st='%s:P%03d' % (run, n0 + i - 1), ang=10 * (k - 1), head=math.degrees(tot), width=100 * w['width'], x=x,
                       rear=r, front=fr, both=100 * (r['d'] + fr['d'] - L) if ok(r) and ok(fr) else None, reg={})
            if x is not None:
                for name, x0, x1, _ in REG: row['reg'][name] = width(q, x, x0, x1)
            rows.append(row)
print('scans read %d, with an end wall %d, with both end walls %d' % (len(rows), sum(r['x'] is not None for r in rows), sum(r['both'] is not None for r in rows)))
print('side-wall heading found by walls() after the nominal rotation: median %+.2f deg, 5..95 %% %+.2f..%+.2f' % tuple(np.percentile([r['head'] for r in rows], [50, 5, 95])))
print('heading by angle (median over stations): ' + ' '.join('%d:%+.1f' % (a, np.median([r['head'] for r in rows if r['ang'] == a])) for a in range(0, 360, 30)))
print('scans with |heading| > 8 deg: %d' % sum(abs(r['head']) > 8 for r in rows))
st = sorted({r['st'] for r in rows}, key=lambda s: int(s[-3:]) * 10 + ord(s[0]))
x0 = {s: next(r['x'] for r in rows if r['st'] == s and r['ang'] == 0) for s in st}
print('\nA. rear + front - L (cm) by facing angle; all stations. forward = 0 deg, facing the rear end wall = 180 deg')
print('angle | n | median | min | max | median of the points on the rear wall | on the front wall')
for a in range(0, 360, 10):
    v = [r for r in rows if r['ang'] == a and r['both'] is not None]
    if not v: print('%5d | 0' % a); continue
    b = np.array([r['both'] for r in v])
    print('%5d | %2d | %+6.1f | %+6.1f | %+6.1f | %4.0f | %4.0f' % (a, len(v), np.median(b), b.min(), b.max(), np.median([r['rear']['n'] for r in v]), np.median([r['front']['n'] for r in v])))
print('\nA2. per station: the far end wall over the 36 headings, relative to the 0 deg scan of the same station (cm; the axle itself moves a few cm in the sweep)')
print('station | x m | far wall | d at 0 deg m (n) | over angles: n_scans median-d0 min max | scans beyond +10 cm (angles)')
for s in st:
    r0 = next(r for r in rows if r['st'] == s and r['ang'] == 0); far = 'front' if x0[s] < L / 2 else 'rear'
    if r0[far] is None: print('%s | %.2f | %s | - ' % (s, x0[s], far)); continue
    d0 = r0[far]['d']; v = [(r['ang'], 100 * (r[far]['d'] - d0), r[far]['n']) for r in rows if r['st'] == s and r[far] is not None and r[far]['n'] >= 5]
    d = np.array([t[1] for t in v]); big = ['%d(%+.0f,n%d)' % t for t in v if abs(t[1]) > 10]
    print('%s | %.2f | %-5s | %.3f (%d) | %2d %+5.1f %+6.1f %+6.1f | %s' % (s, x0[s], far, d0, r0[far]['n'], len(v), np.median(d), d.min(), d.max(), ' '.join(big) or '-'))
print('\nA3. the NEAR end wall over the 36 headings, relative to 0 deg (cm)')
d = []
for s in st:
    near = 'rear' if x0[s] < L / 2 else 'front'; r0 = next(r for r in rows if r['st'] == s and r['ang'] == 0)
    if r0[near] is None: continue
    d += [100 * (r[near]['d'] - r0[near]['d']) for r in rows if r['st'] == s and r[near] is not None and r[near]['n'] >= 5]
d = np.array(d); print('n %d, median %+.1f, 5..95 %% %+.1f..%+.1f, min %+.1f, max %+.1f, share within 3 cm %.2f' % (len(d), np.median(d), *np.percentile(d, [5, 95]), d.min(), d.max(), (np.abs(d) <= 3).mean()))
print('\nB. widths read inside single scans (wall centre to wall centre, cm). map = reference map value; tape = user')
TAPE = {'A1_rear': '197.6~203', 'B3+A1': '274.5', 'B5+B3+A1': '294.3', 'B6': '179.7', 'A1_front': '197.6~203'}
print('region (map x m) | map | tape | scans | median | 25..75 % | 5..95 % | scans nearer than 2 m: n median | farther than 2 m: n median')
res = {}
for name, a, b, mv in REG:
    v = [r['reg'][name] for r in rows if r['reg'].get(name)]
    if not v: print('%-10s (%.2f-%.2f) | no scan' % (name, a, b)); continue
    w = np.array([t['w'] for t in v]); dd = np.array([t['dist'] for t in v]); nr, fa = w[dd < 2], w[dd >= 2]
    res[name] = dict(n=len(w), median=float(np.median(w)), p25=float(np.percentile(w, 25)), p75=float(np.percentile(w, 75)))
    print('%-10s (%.2f-%.2f) | %s | %s | %3d | %6.1f | %6.1f..%6.1f | %6.1f..%6.1f | %3d %s | %3d %s' % (name, a, b, '%.1f' % mv if mv else '-', TAPE.get(name, '-'), len(w), np.median(w),
          *np.percentile(w, [25, 75]), *np.percentile(w, [5, 95]), len(nr), '%.1f' % np.median(nr) if len(nr) else '-', len(fa), '%.1f' % np.median(fa) if len(fa) else '-'))
print('\nB2. B3+A1 by the station the scan was taken at (median over its angles)')
for s in st:
    w = [r['reg']['B3+A1']['w'] for r in rows if r['st'] == s and r['reg'].get('B3+A1')]
    if w: print('%s x %.2f | n %2d | median %.1f | min %.1f max %.1f' % (s, x0[s], len(w), np.median(w), min(w), max(w)))
json.dump(dict(rows=rows, regions=res), open(OUT, 'w'))
