# Build the upload tables of the R30 map reference (PC, offline; inputs read only).
# usage: python3 -B make_tables.py TRACK_DIR IN_DIR EKF_EXPORT_DIR OUT_DIR
#   TRACK_DIR: <run>.json (full map) and nocurtain_<run>.json from mapref.py
#   IN_DIR: <run>/RUNS/run_<run>_rf/F6_execute_E1/collection extracted from the run tars
import csv, json, math, os, sys
import numpy as np

RUNS = ('b_loop3', 'c2a', 'c2s', 'c2orig', 'c2t')
STEP, SLIP = (0.8, 3.75), ((4.25, 4.75), (5.25, 5.75))
CURTAIN_MAP_X = 11.5                # map x (from the rear wall) beyond which the front curtain partition starts
WEAK_X_FACING = 30


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def track(path):
    d = json.load(open(path))
    T = d['track']
    a = np.array([[r['t_mono'], *r['ref'], *r['map'], r['inliers'] or 0, r['rms'] or np.nan, r['x_facing'] or 0, r['fit']]
                  for r in T], float)
    a[:, 3] = np.unwrap(a[:, 3])
    return d, a


def interp(a, tq):
    i = np.clip(np.searchsorted(a[:, 0], tq), 1, len(a) - 1)
    w = ((tq - a[i - 1, 0]) / (a[i, 0] - a[i - 1, 0]))[:, None]
    v = a[i - 1, 1:7] * (1 - w) + a[i, 1:7] * w
    inside = (tq >= a[0, 0]) & (tq <= a[-1, 0]) & (a[i, 0] - a[i - 1, 0] < .5)
    weak = (a[i - 1, 9] < WEAK_X_FACING) | (a[i, 9] < WEAK_X_FACING) | (a[i - 1, 10] < 1) | (a[i, 10] < 1)
    return v, inside, weak


def main(tdir, idir, edir, out):
    os.makedirs(os.path.join(out, 'trajectories'), exist_ok=True)
    os.makedirs(os.path.join(out, 'rf_joined'), exist_ok=True)
    meta = {}
    for run in RUNS:
        tr = {}
        for ver, f in (('no_curtain', 'nocurtain_%s.json' % run), ('full_map', '%s.json' % run)):
            d, a = track(os.path.join(tdir, f))
            tr[ver] = a
            with open(os.path.join(out, 'trajectories', '%s_%s.csv' % (run, ver)), 'w', newline='') as fh:
                w = csv.writer(fh, lineterminator='\n')
                w.writerow(['t_mono_s', 'x_m', 'y_m', 'yaw_rad', 'map_x_m', 'map_y_m', 'map_yaw_rad',
                            'inliers', 'rms_m', 'x_facing', 'fit_accepted'])
                for r in a:
                    w.writerow(['%.6f' % r[0], *('%.5f' % v for v in r[1:7]), int(r[7]), '%.5f' % r[8], int(r[9]), int(r[10])])
            if ver == 'no_curtain':
                ref = d['reference']
                meta[run] = dict(p001_in_map=dict(x_m=ref['fit']['pose'][0], y_m=ref['fit']['pose'][1],
                                                  yaw_rad=ref['fit']['pose'][2], rms_m=ref['fit']['rms'],
                                                  inlier_fraction=ref['fit']['frac']),
                                 p001_reference_sha256=ref['sha256'], bag_sha256=d['bag_sha256'],
                                 clock_offset_ns=d['clock_offset_ns'], clock_offset_spread_ns=d['clock_offset_spread_ns'],
                                 scans=d['scans'], fitted=d['fitted'])
        # difference between the two map versions at the same scans (the curtain sensitivity)
        A, B = tr['no_curtain'], tr['full_map']
        dd = np.abs(np.c_[A[:, 1:3] - B[:, 1:3], wrap(A[:, 3] - B[:, 3])])
        meta[run]['curtain_sensitivity'] = {k: dict(median=float(np.median(dd[:, j])), p95=float(np.percentile(dd[:, j], 95)),
                                                    max=float(dd[:, j].max())) for j, k in enumerate(('x_m', 'y_m', 'yaw_rad'))}
        # RF rows: rf_points (ekf_export) joined with rf_location_labels by time, then the map at that time
        col = os.path.join(idir, run, 'RUNS', 'run_%s_rf' % run, 'F6_execute_E1', 'collection')
        L = json.load(open(os.path.join(col, 'capture', 'rf_location_labels.json')))['rows']
        R = list(csv.DictReader(open(os.path.join(edir, 'rf_points_%s_rf.csv' % run))))
        assert len(R) == len(L), (run, len(R), len(L))
        tl = np.array([int(r['identity']['t_begin_mono_ns']) / 1e9 for r in L])
        tp = np.array([float(r['t_mono']) for r in R])
        assert np.abs(tl - tp).max() < 1e-3, run                          # same rows, same order
        m, inside, weak = interp(A, tl)
        mf, _, _ = interp(B, tl)
        rows = []
        for k, (r, l) in enumerate(zip(R, L)):
            lid = l.get('lidar')
            rank = lid['observed_rank'] if lid else 2
            P = np.array(lid['observed_projector'] if lid else np.eye(2))
            lab = [*lid['projected_xy_m'], lid['heading_rad']] if lid else [*l['odom']['corrected_odom']]
            mp = P @ m[k, :2]
            mx = m[k, 0]
            rows.append(dict(
                txn=r['txn'], t_mono=r['t_mono'], pair_leg=r['pair_leg'], rf_ok=r['ok'],
                rf_points_x_m=r['x'], rf_points_y_m=r['y'],
                label_status=l['status'], label_rank=rank,
                label_x_m='%.5f' % lab[0], label_y_m='%.5f' % lab[1], label_yaw_rad='%.5f' % lab[2],
                map_x_m='%.5f' % m[k, 0], map_y_m='%.5f' % m[k, 1], map_yaw_rad='%.5f' % wrap(m[k, 2]),
                map_full_x_m='%.5f' % mf[k, 0], map_full_y_m='%.5f' % mf[k, 1], map_full_yaw_rad='%.5f' % wrap(mf[k, 2]),
                label_minus_map_x_m='%.5f' % (lab[0] - mp[0]), label_minus_map_y_m='%.5f' % (lab[1] - mp[1]),
                label_minus_map_yaw_rad='%.5f' % wrap(lab[2] - m[k, 2]),
                rf_points_minus_map_x_m='' if not r['x'] else '%.5f' % (float(r['x']) - m[k, 0]),
                rf_points_minus_map_y_m='' if not r['y'] else '%.5f' % (float(r['y']) - m[k, 1]),
                zone_step=int(STEP[0] <= mx < STEP[1]),
                zone_slip=int(any(lo <= mx < hi for lo, hi in SLIP)),
                zone_curtain_near=int(m[k, 3] > CURTAIN_MAP_X),
                map_weak=int(weak[k]), map_inside=int(inside[k])))
        with open(os.path.join(out, 'rf_joined', '%s_rf_joined.csv' % run), 'w', newline='') as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator='\n')
            w.writeheader()
            w.writerows(rows)
        meta[run]['rf_rows'] = len(rows)
    json.dump(dict(schema='r30_map_reference_meta/v1', frame='body at each run capture/scans/P001_lidar_ref.npz '
                   '(x forward, y left), the frame of rf_location_labels.json',
                   clock='t_mono / t_mono_s: Pi CLOCK_MONOTONIC seconds, the clock of rf_points t_mono and the label '
                   't_begin_mono_ns; scan header stamp_ns = t_mono*1e9 + clock_offset_ns',
                   curtain_map_x_m=CURTAIN_MAP_X, weak_x_facing=WEAK_X_FACING, runs=meta),
              open(os.path.join(out, 'meta.json'), 'w'), indent=1)
    print(json.dumps({r: dict(rf_rows=v['rf_rows'], scans=v['scans'],
                              curtain=v['curtain_sensitivity']) for r, v in meta.items()}, indent=0)[:3000])


if __name__ == '__main__':
    main(*sys.argv[1:5])
