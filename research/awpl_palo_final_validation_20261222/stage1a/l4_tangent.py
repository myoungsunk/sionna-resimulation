"""L4 independent check: for a differential-drive robot the body heading equals the direction of travel of the axle
point on straight segments. Compare the LiDAR reference yaw with the travel direction of the same reference positions.
Uses only the reference trajectories (no RF, no filter)."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, '/home/user/work/palo_final/code'); import ekf_diag as D
def tangent(t, x, y, yaw, U=None, win=None, step=0.30, max_rate_deg_s=0.3):
    # arc-length resampling: pairs of points ~step apart along the path
    s = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]
    sg = np.arange(s[0], s[-1], 0.02); tg = np.interp(sg, s, t)
    xg, yg = np.interp(sg, s, x), np.interp(sg, s, y); yw = np.interp(tg, t, yaw)
    k = int(round(step/0.02)); dx = xg[k:]-xg[:-k]; dy = yg[k:]-yg[:-k]
    trav = np.arctan2(dy, dx); ymid = 0.5*(yw[k:]+yw[:-k]); dyaw = yw[k:]-yw[:-k]; dt = tg[k:]-tg[:-k]
    rate = np.rad2deg(np.abs(dyaw)/np.maximum(dt, 1e-3))
    ok = (rate < max_rate_deg_s) & (np.abs(np.rad2deg(dyaw)) < 1.0) & (dt > 0)
    if win is not None: ok &= (tg[:-k] >= win[0]) & (tg[k:] <= win[1])
    e = np.rad2deg(D.wrap(trav - ymid))
    # forward vs backward travel
    fwd = np.abs(e) < 90; e2 = np.where(fwd, e, np.rad2deg(D.wrap(np.deg2rad(e) - np.pi)))
    return e2[ok], fwd[ok], tg[:-k][ok], yw[k:][ok]
rows = []
def add(name, t, x, y, yaw, win=None):
    e, fwd, tt, ww = tangent(np.asarray(t), np.asarray(x), np.asarray(y), np.unwrap(np.asarray(yaw)), win=win)
    # by travel direction (axis +x / -x / other) to expose direction-dependent errors
    trav = np.rad2deg(D.wrap(ww + np.deg2rad(e)))
    rows.append(dict(reference=name, n=len(e), fwd_frac=float(fwd.mean()), travel_minus_yaw_median_deg=float(np.median(e)),
        mad_deg=float(np.median(np.abs(e-np.median(e)))), p25=float(np.percentile(e, 25)), p75=float(np.percentile(e, 75)),
        median_when_heading_plus_x=float(np.median(e[np.abs(trav) < 30])) if (np.abs(trav) < 30).any() else np.nan,
        median_when_heading_minus_x=float(np.median(e[np.abs(trav) > 150])) if (np.abs(trav) > 150).any() else np.nan,
        n_plus_x=int((np.abs(trav) < 30).sum()), n_minus_x=int((np.abs(trav) > 150).sum())))
    print(rows[-1], flush=True)
Z = D.load('Zigzag'); T = Z['Tr']; add('Zigzag Tr (paper, yaw = ICP - 2.536 deg)', T.t, T.x, T.y, T.yaw, Z['win'])
add('Zigzag Tr whole record', T.t, T.x, T.y, T.yaw)
L = D.load('Loop'); T = L['Tr']; add('Loop Tr (paper)', T.t, T.x, T.y, T.yaw, L['win'])
for nm in ('b_loop3_no_curtain', 'b_loop3_full_map'):
    d = pd.read_csv(f'/home/user/work/r30x/{nm}.csv'); add(f'Loop {nm}', d.t_mono_s, d.x_m, d.y_m, d.yaw_rad, L['win'])
pd.DataFrame(rows).to_csv('out/L4_travel_direction_vs_yaw.csv', index=False)
# block bootstrap CI of the median (blocks of 25 consecutive pairs) for each reference
import numpy as _n
rng=_n.random.default_rng(1); ci=[]
for nm,(t,x,y,yw,w) in {'Zigzag Tr (paper)':(Z['Tr'].t,Z['Tr'].x,Z['Tr'].y,Z['Tr'].yaw,Z['win']),'Loop Tr (paper)':(L['Tr'].t,L['Tr'].x,L['Tr'].y,L['Tr'].yaw,L['win'])}.items():
    e,*_=tangent(_n.asarray(t),_n.asarray(x),_n.asarray(y),_n.unwrap(_n.asarray(yw)),win=w); B=25; nb=max(len(e)//B,1)
    bl=[e[i*B:(i+1)*B] for i in range(nb)]; m=[_n.median(_n.concatenate([bl[j] for j in rng.integers(0,nb,nb)])) for _ in range(2000)]
    ci.append(dict(reference=nm,median=float(_n.median(e)),ci95_lo=float(_n.percentile(m,2.5)),ci95_hi=float(_n.percentile(m,97.5)),n=len(e)))
print(ci); pd.DataFrame(ci).to_csv('out/L4_travel_direction_ci.csv',index=False)
