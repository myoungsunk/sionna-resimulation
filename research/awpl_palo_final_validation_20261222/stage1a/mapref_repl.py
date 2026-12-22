"""L1-L3 replica of map_reference/tools/mapref.py (data/r30-map-reference-20261214, commit 1690fb5b) for R30 b_loop3.
The kit function sweep.scanproc.scan_to_base_points is not in the repository; scan_to_base() below is a
reimplementation (polar -> laser frame -> body with laser_xy, laser_yaw). Agreement with the stored trajectory is checked.
Options (diagnosis only): --init {odom,hold,cv,reverse}, --laser_yaw, --laser_x, --map {full,no_curtain,drop_left,drop_right,drop_end,half_a,half_b}
usage: python -I mapref_repl.py OUT.csv [--init odom] [--laser_yaw 0.0314] [--laser_x -0.087] [--map no_curtain] [--max N]"""
import sys, json, math, sqlite3, struct, argparse, numpy as np
from scipy.spatial import cKDTree
sys.path.insert(0, __import__('os').environ.get('R30_RAW_DIR', '/home/user/work/r30raw') + '/tools'); import bagread
import os
R30 = os.environ.get('R30_RAW_DIR', '/home/user/work/r30raw')
COL = R30 + '/b_loop3_rf/collection'; MAP = R30 + '/reference_map_points.npz'
ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--init', default='odom'); ap.add_argument('--laser_yaw', type=float, default=.0314)
ap.add_argument('--laser_x', type=float, default=-.087); ap.add_argument('--map', default='no_curtain'); ap.add_argument('--max', type=int, default=0)
ap.add_argument('--maxrange', type=float, default=12.0); ap.add_argument('--perturb', type=float, default=0.0); ap.add_argument('--basin', type=int, default=0); ap.add_argument('--reverse_from', default='')
A = ap.parse_args(); BODY_R = .28; X_FACING = .7
def se2(p): c, s = math.cos(p[2]), math.sin(p[2]); return np.array([[c, -s, p[0]], [s, c, p[1]], [0, 0, 1.]])
def pose(m): return np.array([m[0, 2], m[1, 2], math.atan2(m[1, 0], m[0, 0])])
def apply(p, pts): c, s = math.cos(p[2]), math.sin(p[2]); return pts @ np.array([[c, s], [-s, c]]) + p[:2]
def scan_to_base(sc):
    r = np.asarray(sc['ranges'], float); a = sc['angle_min'] + sc['angle_inc']*np.arange(len(r))
    ok = np.isfinite(r) & (r > max(sc['range_min'], 1e-3)) & (r < min(sc['range_max'], A.maxrange))
    xl, yl = r*np.cos(a), r*np.sin(a); c, s = math.cos(A.laser_yaw), math.sin(A.laser_yaw)
    p = np.c_[A.laser_x + c*xl - s*yl, 0. + s*xl + c*yl]; p[~ok] = np.nan; return p
def body(sc):
    p = scan_to_base(sc); return p[np.isfinite(p).all(1) & (np.linalg.norm(p, axis=1) > BODY_R)]
def map_model():
    xy = np.load(MAP)['xy_m'].astype(float)
    if A.map == 'no_curtain': xy = xy[xy[:, 0] <= 11.5]
    elif A.map == 'full': pass
    elif A.map == 'drop_left': xy = xy[(xy[:, 0] <= 11.5) & ~(xy[:, 1] > 0.5)]
    elif A.map == 'drop_right': xy = xy[(xy[:, 0] <= 11.5) & ~(xy[:, 1] < -0.5)]
    elif A.map == 'drop_end': xy = xy[(xy[:, 0] <= 11.5) & (xy[:, 0] > 0.3)]
    tree = cKDTree(xy); _, idx = tree.query(xy, k=8); nrm = np.empty_like(xy)
    for i, nb in enumerate(idx):
        q = xy[nb]-xy[nb].mean(0); w, v = np.linalg.eigh(q.T@q); nrm[i] = v[:, 0]
    return xy, tree, nrm
def icp(model, pts, init):
    xy, tree, nrm = model; p = np.array(init, float)
    for corr in (.30, .15, .08, .08, .08):
        for _ in range(8):
            q = apply(p, pts); d, i = tree.query(q, distance_upper_bound=corr); ok = np.isfinite(d)
            if ok.sum() < 30: return None
            n, e = nrm[i[ok]], np.einsum('ij,ij->i', q[ok]-xy[i[ok]], nrm[i[ok]]); r = q[ok]-p[:2]
            J = np.c_[n, n[:, 1]*r[:, 0]-n[:, 0]*r[:, 1]]; w = np.minimum(1., (corr/3)/np.maximum(np.abs(e), 1e-9))
            H = J.T@(J*w[:, None]); dp = -np.linalg.lstsq(H, J.T@(w*e), rcond=1e-9)[0]; p += dp
            if np.abs(dp).max() < 1e-5: break
    q = apply(p, pts); d, i = tree.query(q, distance_upper_bound=.08); ok = np.isfinite(d)
    n, e = nrm[i[ok]], np.einsum('ij,ij->i', q[ok]-xy[i[ok]], nrm[i[ok]]); r = q[ok]-p[:2]
    J = np.c_[n, n[:, 1]*r[:, 0]-n[:, 0]*r[:, 1]]; H = J.T@J
    ev = np.linalg.eigvalsh(H) if ok.sum() >= 3 else np.zeros(3)
    return dict(pose=p, inliers=int(ok.sum()), frac=float(ok.mean()), rms=float(np.sqrt(np.mean(e**2))),
                x_facing=int((np.abs(n[:, 0]) > X_FACING).sum()), Hxx=float(H[0, 0]), Hyy=float(H[1, 1]), Htt=float(H[2, 2]), Hmin=float(ev[0]))
def scan_msg(b):
    t, frame, o = bagread._hdr(b); o = bagread._al(o, 4)
    amin, amax, ainc, tinc, stime, rmin, rmax = struct.unpack_from('<7f', b, o); n, = struct.unpack_from('<I', b, o+28)
    return t, dict(ranges=np.frombuffer(b, '<f4', n, o+32).astype(float), angle_min=amin, angle_inc=ainc, range_min=rmin, range_max=rmax)
model = map_model(); db = COL+'/rosbag/rosbag_0.db3'
z = np.load(COL+'/capture/scans/P001_lidar_ref.npz')
rp = np.vstack([body(dict(ranges=z['ranges'][k, :z['lengths'][k]].astype(float), angle_min=z['angle_min'][k], angle_inc=z['angle_inc'][k],
                          range_min=z['range_min'][k], range_max=z['range_max'][k])) for k in range(len(z['lengths']))])
best = None
for x0 in (1.95, 2.05, 2.15):
    for y0 in (-.1, 0., .1):
        for h0 in np.radians(np.arange(-6, 6.1, 1.)):
            f = icp(model, rp, (x0, y0, h0))
            if f and (best is None or (f['inliers'], -f['rms']) > (best['inliers'], -best['rms'])): best = f
M0 = se2(best['pose'])
off = [r['stamp_ns']-r['scan_t']*1e9 for r in map(json.loads, open(COL+'/capture/lidar_estimate.jsonl')) if r.get('kind') == 'scan' and r.get('stamp_ns') and r.get('scan_t')]
off_ns = float(np.median(off))
od = bagread.read(db, '/odom', bagread.odom); ot = np.array([o['stamp_ns'] for _, o in od], float)
oyaw = np.unwrap([2*math.atan2(o['q'][2], o['q'][3]) for _, o in od]); oxy = np.array([o['p'][:2] for _, o in od])
c = sqlite3.connect('file:'+db+'?mode=ro', uri=True); tid, = c.execute("select id from topics where name='/scan'").fetchone()
msgs = [scan_msg(bytes(d)) for _, d in c.execute('select timestamp,data from messages where topic_id=? order by timestamp', (tid,))]
msgs = [m for m in msgs if ot[0] <= m[0] <= ot[-1]]
if A.max: msgs = msgs[:A.max]
if A.reverse_from: msgs = msgs[::-1]
rng = np.random.default_rng(7); rows = []; basin = []; idx = -1; prev = pose(M0); prev_od = None; hist = []
if A.reverse_from:
    import pandas as _pd
    _l = _pd.read_csv(A.reverse_from).sort_values('t_mono_s').iloc[-1]
    prev = pose(M0 @ se2(np.array([_l.x_m, _l.y_m, _l.yaw_rad])))
for t, scan in msgs:
    o = np.array([np.interp(t, ot, oxy[:, 0]), np.interp(t, ot, oxy[:, 1]), np.interp(t, ot, oyaw)])
    if A.init == 'odom':
        init = prev if prev_od is None else pose(se2(prev) @ np.linalg.inv(se2(prev_od)) @ se2(o))
    elif A.init == 'hold': init = prev
    elif A.init == 'cv': init = prev if len(hist) < 2 else pose(se2(hist[-1]) @ np.linalg.inv(se2(hist[-2])) @ se2(hist[-1]))
    pts = body(scan)
    if A.perturb > 0: init = init + rng.normal(0, 1, 3)*np.array([A.perturb, A.perturb, np.deg2rad(50*A.perturb)])
    f = icp(model, pts, init) if len(pts) >= 60 else None
    ok = f is not None and f['frac'] >= .6 and f['rms'] <= .03 and np.linalg.norm(f['pose'][:2]-init[:2]) <= .15
    p = f['pose'] if ok else init
    idx += 1
    if A.basin and ok and idx % A.basin == 0:
        for trial in range(5):
            st = p + rng.normal(0, 1, 3)*np.array([0.05, 0.05, np.deg2rad(3)])
            g = icp(model, pts, st)
            basin.append(((t-off_ns)/1e9, trial, np.nan if g is None else float(np.hypot(*(g['pose'][:2]-p[:2]))), np.nan if g is None else float(np.rad2deg(abs(g['pose'][2]-p[2]))),
                          float(np.hypot(*(st[:2]-p[:2]))), float(np.rad2deg(abs(st[2]-p[2])))))
    rel = pose(np.linalg.inv(M0) @ se2(p))
    rows.append((( t-off_ns)/1e9, rel[0], rel[1], rel[2], int(ok), f and f['inliers'], f and f['rms'], f and f['x_facing'],
                 f and f['Hxx'], f and f['Hyy'], f and f['Htt'], f and f['Hmin']))
    prev, prev_od = p, o; hist.append(p)
import pandas as pd
df = pd.DataFrame(rows, columns=['t_mono_s', 'x_m', 'y_m', 'yaw_rad', 'fit_accepted', 'inliers', 'rms_m', 'x_facing', 'Hxx', 'Hyy', 'Htt', 'Hmin']).sort_values('t_mono_s')
df.to_csv(A.out, index=False)
if basin: pd.DataFrame(basin, columns=['t_mono_s','trial','dpos_m','dyaw_deg','start_dpos_m','start_dyaw_deg']).to_csv(A.out.replace('.csv','_basin.csv'), index=False)
print(json.dumps(dict(out=A.out, scans=len(df), accepted=int(df.fit_accepted.sum()), p001=best['pose'].tolist(), p001_rms=best['rms'], init=A.init, map=A.map, laser_yaw=A.laser_yaw, laser_x=A.laser_x)))
