# Map-based trajectory of one R30 run (PC, offline, read-only inputs). Not ground truth: a scan-to-map registration.
# usage: python3 -B mapref.py COLLECTION_DIR OUT_JSON [MAP_X_MAX_M]
#   MAP_X_MAX_M: drop map points beyond it (sensitivity check without the front curtain partition)
#   COLLECTION_DIR = .../F6_execute_E1/collection (rosbag/, capture/) extracted from the run tar
# Map: REFERENCE_MAP_STATIC_20261203/reference_map_points.npz (static stop scans of 12-03, no R30 scan in it).
# Frame of the result: the body at this run's scans/P001_lidar_ref.npz, the frame of rf_location_labels.json.
import json, math, os, sqlite3, struct, sys, hashlib
import numpy as np
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
F6 = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(F6, 'run3_fafb_20261128', 'dev_template', 'F6_E1_10cm', 'vendor', 'candidate', 'runtime'))
sys.path.insert(0, os.path.join(F6, 'run3_fafb_20261128', 'fusion_fafb13_20261206', 'R30_RAW_UPLOAD_20261214', 'stage', 'ekf_export'))
from sweep.scanproc import scan_to_base_points          # kit conversion (scan -> body)
import bagread                                          # existing CDR reader (odom)

MAP = os.path.join(F6, 'REFERENCE_MAP_STATIC_20261203', 'reference_map_points.npz')
# kit registration extrinsic (station_pose_policy REGISTRATION_PROFILE) and robot.laser_yaw_rad of capture.json
CFG = dict(capture=dict(max_range_m=12.0), robot=dict(laser_xy_m=[-.087, 0.], laser_yaw_rad=.0314))
BODY_R = .28                                            # kit DEFAULTS body_radius_m
X_FACING = .7                                           # |normal_x| above this: a face that fixes the corridor axis


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def se2(p):
    c, s = math.cos(p[2]), math.sin(p[2])
    return np.array([[c, -s, p[0]], [s, c, p[1]], [0, 0, 1.]])


def pose(m):
    return np.array([m[0, 2], m[1, 2], math.atan2(m[1, 0], m[0, 0])])


def apply(p, pts):
    c, s = math.cos(p[2]), math.sin(p[2])
    return pts @ np.array([[c, s], [-s, c]]) + p[:2]


def map_model(x_max=None):
    xy = np.load(MAP)['xy_m'].astype(float)
    if x_max is not None:
        xy = xy[xy[:, 0] <= x_max]
    tree = cKDTree(xy)
    _, idx = tree.query(xy, k=8)
    nrm = np.empty_like(xy)
    for i, nb in enumerate(idx):                         # PCA normal of 8 neighbours
        q = xy[nb] - xy[nb].mean(0)
        w, v = np.linalg.eigh(q.T @ q)
        nrm[i] = v[:, 0]
    return xy, tree, nrm


def icp(model, pts, init):
    xy, tree, nrm = model
    p = np.array(init, float)
    for corr in (.30, .15, .08, .08, .08):
        for _ in range(8):
            q = apply(p, pts)
            d, i = tree.query(q, distance_upper_bound=corr)
            ok = np.isfinite(d)
            if ok.sum() < 30:
                return None
            n, e = nrm[i[ok]], np.einsum('ij,ij->i', q[ok] - xy[i[ok]], nrm[i[ok]])
            r = q[ok] - p[:2]
            J = np.c_[n, n[:, 1] * r[:, 0] - n[:, 0] * r[:, 1]]   # d(e)/d(tx,ty,th)
            w = np.minimum(1., (corr / 3) / np.maximum(np.abs(e), 1e-9))
            H = J.T @ (J * w[:, None])
            dp = -np.linalg.lstsq(H, J.T @ (w * e), rcond=1e-9)[0]
            p += dp
            if np.abs(dp).max() < 1e-5:
                break
    q = apply(p, pts)
    d, i = tree.query(q, distance_upper_bound=.08)
    ok = np.isfinite(d)
    n, e = nrm[i[ok]], np.einsum('ij,ij->i', q[ok] - xy[i[ok]], nrm[i[ok]])
    r = q[ok] - p[:2]
    J = np.c_[n, n[:, 1] * r[:, 0] - n[:, 0] * r[:, 1]]
    H = J.T @ J
    rms = float(np.sqrt(np.mean(e ** 2)))
    sx = H[0, 0] - H[0, 1:] @ np.linalg.pinv(H[1:, 1:]) @ H[1:, 0]   # corridor-axis information, y and yaw marginalised
    return dict(pose=p, inliers=int(ok.sum()), frac=float(ok.mean()), rms=rms,
                x_facing=int((np.abs(n[:, 0]) > X_FACING).sum()),
                along_std_proxy=float(max(rms, .005) / math.sqrt(max(sx, 1e-12))))


def scan_msg(b):
    t, frame, o = bagread._hdr(b)
    o = bagread._al(o, 4)
    amin, amax, ainc, tinc, stime, rmin, rmax = struct.unpack_from('<7f', b, o)
    n, = struct.unpack_from('<I', b, o + 28)
    r = np.frombuffer(b, '<f4', n, o + 32).astype(float)
    return t, dict(ranges=r, angle_min=amin, angle_inc=ainc, range_min=rmin, range_max=rmax)


def body(scan):
    p = scan_to_base_points(scan, CFG)
    return p[np.isfinite(p).all(1) & (np.linalg.norm(p, axis=1) > BODY_R)]


def run(col, out, x_max=None):
    cap = os.path.join(col, 'capture')
    db = os.path.join(col, 'rosbag', 'rosbag_0.db3')
    model = map_model(x_max)
    # 1. this run's P001 reference (the label frame) into the map: start grid, best ICP
    ref = os.path.join(cap, 'scans', 'P001_lidar_ref.npz')
    z = np.load(ref)
    rp = np.vstack([body(dict(ranges=z['ranges'][k, :z['lengths'][k]].astype(float), angle_min=z['angle_min'][k],
                              angle_inc=z['angle_inc'][k], range_min=z['range_min'][k], range_max=z['range_max'][k]))
                    for k in range(len(z['lengths']))])
    best = None
    for x0 in (1.95, 2.05, 2.15):
        for y0 in (-.1, 0., .1):
            for h0 in np.radians(np.arange(-6, 6.1, 1.)):
                f = icp(model, rp, (x0, y0, h0))
                if f and (best is None or (f['inliers'], -f['rms']) > (best['inliers'], -best['rms'])):
                    best = f
    M0 = se2(best['pose'])
    ref_fit = {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in best.items()}
    # 2. clock: Pi monotonic (labels) <- scan header stamp (bag), from the kit's lidar_estimate log
    off = [r['stamp_ns'] - r['scan_t'] * 1e9 for r in map(json.loads, open(os.path.join(cap, 'lidar_estimate.jsonl')))
           if r.get('kind') == 'scan' and r.get('stamp_ns') and r.get('scan_t')]
    off_ns = float(np.median(off))
    # 3. odom prior and scan-to-map tracking
    od = bagread.read(db, '/odom', bagread.odom)
    ot = np.array([o['stamp_ns'] for _, o in od], float)
    oyaw = np.unwrap([2 * math.atan2(o['q'][2], o['q'][3]) for _, o in od])
    oxy = np.array([o['p'][:2] for _, o in od])
    c = sqlite3.connect('file:' + db + '?mode=ro', uri=True)
    tid, = c.execute("select id from topics where name='/scan'").fetchone()
    track, prev, prev_od = [], pose(M0), None
    for _, data in c.execute('select timestamp,data from messages where topic_id=? order by timestamp', (tid,)):
        t, scan = scan_msg(bytes(data))
        if not ot[0] <= t <= ot[-1]:
            continue
        k = np.searchsorted(ot, t)
        o = np.array([np.interp(t, ot, oxy[:, 0]), np.interp(t, ot, oxy[:, 1]), np.interp(t, ot, oyaw)])
        init = prev if prev_od is None else pose(se2(prev) @ np.linalg.inv(se2(prev_od)) @ se2(o))
        pts = body(scan)
        f = icp(model, pts, init) if len(pts) >= 60 else None
        ok = f is not None and f['frac'] >= .6 and f['rms'] <= .03 and np.linalg.norm(f['pose'][:2] - init[:2]) <= .15
        p = f['pose'] if ok else init
        rel = pose(np.linalg.inv(M0) @ se2(p))
        track.append(dict(t_mono=(t - off_ns) / 1e9, map=p.tolist(), ref=rel.tolist(), fit=bool(ok),
                          inliers=f and f['inliers'], rms=f and f['rms'], x_facing=f and f['x_facing'],
                          along_std_proxy=f and f['along_std_proxy']))
        prev, prev_od = p, o
    json.dump(dict(schema='map_reference_trajectory/v1', map=dict(path=os.path.relpath(MAP, F6), sha256=sha(MAP)),
                   reference=dict(path='capture/scans/P001_lidar_ref.npz', sha256=sha(ref), fit=ref_fit),
                   bag_sha256=sha(db), clock_offset_ns=off_ns, clock_offset_spread_ns=float(np.ptp(off)),
                   config=CFG, map_x_max_m=x_max, scans=len(track), fitted=sum(r['fit'] for r in track), track=track), open(out, 'w'))
    print(json.dumps(dict(out=out, scans=len(track), fitted=sum(r['fit'] for r in track), ref_fit=ref_fit,
                          clock_spread_ms=float(np.ptp(off)) / 1e6)))


if __name__ == '__main__':
    run(sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else None)
