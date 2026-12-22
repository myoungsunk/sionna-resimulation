# RF label - map-based trajectory, at each RF measurement time (PC, offline).
# usage: python3 -B compare.py RUN TRACK_JSON LABELS_JSON RF_POINTS_CSV OUT_JSON
# Frame: the body at the run's P001 reference (x forward at P001, y left), the frame of rf_location_labels.json.
import csv, json, math, sys
import numpy as np

DEGENERATE_X_FACING = 30           # fewer corridor-axis-facing inliers than this: along-axis not observed by the map
SLIP = ((4.25, 4.75), (5.25, 5.75))
STEP = (0.8, 3.75)                 # map 2.85-5.8 m from the rear wall (wall changes, REFERENCE_MAP_KO.md section 4)


def stats(v):
    v = np.abs(np.asarray(v, float))
    return None if not len(v) else dict(n=int(len(v)), median=round(float(np.median(v)), 4),
                                        p95=round(float(np.percentile(v, 95)), 4), max=round(float(v.max()), 4))


def main(run, track, labels, points, out):
    d = json.load(open(track))
    T = d['track']
    t = np.array([r['t_mono'] for r in T])
    P = np.array([r['ref'] for r in T])
    P[:, 2] = np.unwrap(P[:, 2])
    deg = np.array([(r['x_facing'] or 0) < DEGENERATE_X_FACING or not r['fit'] for r in T])

    def at(tq):
        i = np.searchsorted(t, tq)
        good = (i > 0) & (i < len(t))
        i = np.clip(i, 1, len(t) - 1)
        gap = t[i] - t[i - 1]
        a = np.where(gap > 0, (tq - t[i - 1]) / np.where(gap > 0, gap, 1), 0)[:, None]
        p = P[i - 1] * (1 - a) + P[i] * a
        return p, good & (gap < .5), deg[i - 1] | deg[i]

    L = json.load(open(labels))['rows']
    tl = np.array([int(r['identity']['t_begin_mono_ns']) / 1e9 for r in L])
    st = np.array([r['status'] for r in L])
    lab = np.array([[*r['lidar']['projected_xy_m'], r['lidar']['heading_rad']] if r.get('lidar') else
                    [*r['odom']['corrected_odom'][:2], r['odom']['corrected_odom'][2]] for r in L], float)
    # projected_xy_m = projector @ xy: a direction the live fit did not observe is zeroed, so compare the map
    # position through the same projector (rank 2: identity; ODOM_ONLY: identity, odom position)
    Pj = np.array([r['lidar']['observed_projector'] if r.get('lidar') else np.eye(2) for r in L], float)
    rank = np.array([r['lidar']['observed_rank'] if r.get('lidar') else 2 for r in L])
    m, ok, dg = at(tl)
    e = lab - m
    e[:, :2] = lab[:, :2] - np.einsum('nij,nj->ni', Pj, m[:, :2])
    e[:, 2] = (e[:, 2] + math.pi) % (2 * math.pi) - math.pi
    res = dict(run=run, scans=d['scans'], fitted=d['fitted'], reference_fit=d['reference']['fit'],
               degenerate_scans=int(deg.sum()), labels=len(L), compared=int(ok.sum()), groups={})

    def group(name, sel):
        sel = sel & ok
        res['groups'][name] = dict(dx=stats(e[sel, 0]), dy=stats(e[sel, 1]), dyaw_deg=stats(np.degrees(e[sel, 2])),
                                   dx_signed_median=None if not sel.any() else round(float(np.median(e[sel, 0])), 4),
                                   dy_signed_median=None if not sel.any() else round(float(np.median(e[sel, 1])), 4),
                                   dyaw_signed_median_deg=None if not sel.any() else round(float(np.degrees(np.median(e[sel, 2]))), 3))

    x = m[:, 0]
    res['observed_rank'] = {str(k): int((rank == k).sum()) for k in sorted(set(rank.tolist()))}
    full = rank == 2
    group('LIDAR_OBSERVED rank2', (st == 'LIDAR_OBSERVED') & full & ~dg)
    group('ODOM_ONLY', (st == 'ODOM_ONLY') & ~dg)
    # rank 1: the one observed direction u (projector = u u^T); x/y below are the components of that error
    group('LIDAR_OBSERVED rank1 (observed direction only)', (st == 'LIDAR_OBSERVED') & (rank == 1) & ~dg)
    if ((rank == 1) & ok).any():
        u = np.array([np.linalg.eigh(p)[1][:, 1] for p in Pj[(rank == 1) & ok]])
        res['rank1_observed_direction_abs_mean'] = np.abs(u).mean(0).round(3).tolist()
    ok = ok & (full | (st == 'ODOM_ONLY'))      # zones and bins: rank 2 and odom rows only
    group('degenerate(any status)', dg)
    group('step x0.8-3.75', (x >= STEP[0]) & (x < STEP[1]) & ~dg)
    for lo, hi in SLIP:
        group('slip x%.2f-%.2f' % (lo, hi), (x >= lo) & (x < hi) & ~dg)
    xmax = x[ok].max() if ok.any() else 0
    group('far end (last 0.5 m of run, x>=%.2f)' % (xmax - .5), (x >= xmax - .5) & ~dg)
    for lo in np.arange(math.floor(x[ok].min()), xmax, 1.):
        group('bin x%.0f-%.0f' % (lo, lo + 1), (x >= lo) & (x < lo + 1) & ~dg)
    # ekf_export rf_points (x, y at t_mono): same comparison, position only
    R = [r for r in csv.DictReader(open(points)) if r['x'] and r['y']]
    tp = np.array([float(r['t_mono']) for r in R])
    pp = np.array([[float(r['x']), float(r['y'])] for r in R])
    mp, okp, dgp = at(tp)
    sel = okp & ~dgp
    res['rf_points'] = dict(rows=len(R), compared=int(sel.sum()), dx=stats(pp[sel, 0] - mp[sel, 0]),
                            dy=stats(pp[sel, 1] - mp[sel, 1]))
    sel = ok & ~dg & (st == 'LIDAR_OBSERVED')
    res['dy_vs_x_slope_rad'] = round(float(np.polyfit(m[sel, 0], e[sel, 1], 1)[0]), 4) if sel.sum() > 10 else None
    json.dump(res, open(out, 'w'), indent=1)
    g = res['groups']
    print(run, 'labels', len(L), 'compared', res['compared'], 'degenerate scans', res['degenerate_scans'])
    for k, v in g.items():
        if v['dx']:
            print('  %-40s n%5d dx %.3f/%.3f/%.3f (med %+.3f) dy %.3f/%.3f/%.3f (med %+.3f) dyaw %.2f/%.2f/%.2f (med %+.2f)' % (
                k, v['dx']['n'], *[v['dx'][q] for q in ('median', 'p95', 'max')], v['dx_signed_median'],
                *[v['dy'][q] for q in ('median', 'p95', 'max')], v['dy_signed_median'],
                *[v['dyaw_deg'][q] for q in ('median', 'p95', 'max')], v['dyaw_signed_median_deg']))
    print('  rf_points', res['rf_points'], 'dy/x slope', res['dy_vs_x_slope_rad'])


if __name__ == '__main__':
    main(*sys.argv[1:6])
