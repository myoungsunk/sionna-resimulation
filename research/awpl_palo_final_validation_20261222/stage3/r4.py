"""R4: Loop cut into windows matched to the Zigzag evaluation (368 s, or ~601 range observations), re-initialized from the
reference at each window start with the same seed perturbations; unchanged C6 filter. Also residual statistics per window."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, '/home/user/work/palo_final/code'); import ekf_diag as D
import ekf as E; b0, b1 = E.CONFIG['range_model']['b0_m_fixed'], E.CONFIG['range_model']['b1_m_fitted']; H = E.H
L = D.load('Loop'); t0, t1 = L['win']; Z = D.load('Zigzag'); zdur = Z['win'][1]-Z['win'][0]
X = L['X']; Tr = L['Tr']
xr, yr = np.interp(X.t, Tr.t, Tr.x), np.interp(X.t, Tr.t, Tr.y); rho2 = (xr-D.AXd)**2+(yr-D.AYd)**2; ell = np.sqrt(rho2+H*H)
e = X.range_direct_m - (ell + b0 + b1*rho2/ell**2); v = np.isfinite(X.range_direct_m) & (X.range_direct_m > .5) & (X.range_direct_m < 15)
U = L['U']; rows = []
for a0 in np.arange(t0, t1 - zdur + 1, zdur/2):
    w = (a0, a0 + zdur); m = v & X.t.between(*w); ee = e[m]
    seg = U[U.t.between(*w)]; dist = seg.ds.sum(); turn = np.rad2deg(np.abs(seg.wz*seg.t.diff().fillna(0)).sum())
    r = dict(start_s=a0-t0, dur_s=zdur, n_range=int(m.sum()), dist_m=dist, abs_turn_deg=turn, e_mean_cm=100*ee.mean(), e_rms_cm=100*np.sqrt((ee**2).mean()),
             med_horiz_dist_m=float(np.median(np.sqrt(rho2[m]))))
    for a in ('H0', 'H1', 'H2'):
        per, *_ = D.run('Loop', a, win=w); h, p = D.table(per); r[f'{a}_head'] = h; r[f'{a}_pos_cm'] = p
    rows.append(r); print(r, flush=True)
df = pd.DataFrame(rows); df['H1_minus_H0_head'] = df.H1_head - df.H0_head; df.to_csv('out/R4_loop_windows.csv', index=False)
zx = Z['X']; zt = Z['Tr']; zxr, zyr = np.interp(zx.t, zt.t, zt.x), np.interp(zx.t, zt.t, zt.y); zr2 = (zxr-D.AXd)**2+(zyr-D.AYd)**2; zl = np.sqrt(zr2+H*H)
ze = zx.range_direct_m - (zl + b0 + b1*zr2/zl**2); zv = np.isfinite(zx.range_direct_m) & (zx.range_direct_m > .5) & (zx.range_direct_m < 15) & zx.t.between(*Z['win'])
zs = Z['U'][Z['U'].t.between(*Z['win'])]
print('Zigzag', dict(n=int(zv.sum()), dist=zs.ds.sum(), turn=np.rad2deg(np.abs(zs.wz*zs.t.diff().fillna(0)).sum()), e_mean_cm=100*ze[zv].mean(), med_horiz=np.median(np.sqrt(zr2[zv]))))
print(df.round(2).to_string())
