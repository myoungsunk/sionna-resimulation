"""Audit: shape of the two end walls as seen in the main run's 36-angle scans, by the robot's facing angle. Read only.
Stations whose nearer end wall is the rear one (x by the rear wall of the same scan) -> points near the FRONT wall;
stations whose nearer wall is the front one -> points near the REAR wall. Per 10 cm of y: number of points and the
densest 2 cm of x, for facing groups. usage: front_wall_shape.py <along_methods.py> <scratchpad>"""
import sys, math, os
import numpy as np
src = open(sys.argv[1], encoding='utf-8').read().split('# --- map run')[0].replace('MAIN, MAPRUN, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])', '')
exec(compile(src, 'along_methods_head', 'exec'))
SP = sys.argv[2]; L = 12.258
R2 = lambda a: np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
GR = (('0-60', lambda a: a <= 60), ('80-170', lambda a: 80 <= a <= 170), ('180-220', lambda a: 180 <= a <= 220), ('230-350', lambda a: a >= 230))
acc = {(w, g): [] for w in ('front', 'rear') for g, _ in GR}; lidar_y = {g: [] for g, _ in GR}
for run, n0, cnt in (('b', 1, 10), ('c', 10, 7), ('e', 16, 3), ('g', 19, 3), ('h', 22, 3), ('i', 24, 1)):
    for i in range(1, cnt + 1):
        for k in range(1, 37):
            f = '%s/main%s/P%03d/F6_execute_E1/collection/capture/scans/P%03d.npz' % (SP, run, i, k)
            if not os.path.isfile(f): continue
            a = math.radians(10 * (k - 1)); p = (R2(a) @ points(np.load(f, allow_pickle=False)).T).T
            w = walls(p); q = frame(p, w); e = end_walls(q); g = next(n for n, t in GR if t(10 * (k - 1)) ) if any(t(10 * (k - 1)) for _, t in GR) else None
            if g is None: continue
            r, fr = e['rear'], e['front']
            if r and r['n'] >= 15 and r['d'] < 5.8:                      # x by the rear wall -> look at the front wall
                m = (q[:, 0] + r['d'] > 11.9) & (q[:, 0] + r['d'] < 13.4) & (np.abs(q[:, 1]) < 1.0); acc[('front', g)].append(np.c_[q[m, 0] + r['d'] - L, q[m, 1]])
            if fr and fr['n'] >= 15 and fr['d'] < 5.8:                   # x by the front wall -> look at the rear wall
                m = (L - fr['d'] + q[:, 0] < 0.3) & (L - fr['d'] + q[:, 0] > -1.2) & (np.abs(q[:, 1]) < 1.0); acc[('rear', g)].append(np.c_[-(L - fr['d'] + q[:, 0]), q[m.nonzero()[0] * 0 + 0, 1] if False else q[:, 1]][m])
for wname in ('front', 'rear'):
    print('\n%s end wall: cm beyond the wall face (0 = tape face; + = farther away). per 10 cm of y: points / densest 2 cm / share beyond +10 cm' % wname)
    print('y cm (+left) | ' + ' | '.join('facing %-8s' % g for g, _ in GR))
    P = {g: (np.vstack(acc[(wname, g)]) if acc[(wname, g)] else np.zeros((0, 2))) for g, _ in GR}
    for y0 in np.arange(-1.0, 1.0, 0.1):
        out = []
        for g, _ in GR:
            v = 100 * P[g][(P[g][:, 1] >= y0) & (P[g][:, 1] < y0 + 0.1), 0]
            if len(v) < 5: out.append('%4d    -     -  ' % len(v)); continue
            h, ed = np.histogram(v, bins=np.arange(-30, 140, 2)); out.append('%4d %+5.0f  %.2f' % (len(v), ed[h.argmax()] + 1, (v > 10).mean()))
        print('%+5.0f..%+4.0f | ' % (100 * y0, 100 * y0 + 10) + ' | '.join(out))
    print('scans: ' + ', '.join('%s %d' % (g, len(acc[(wname, g)])) for g, _ in GR))
