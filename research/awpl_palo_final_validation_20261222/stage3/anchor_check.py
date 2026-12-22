"""Range residual vs signed position: constant offset (b0) vs anchor-position error vs elevation-term error.
Fits e_r = c + gx*(dx/ell) + gy*(dy/ell) [+ k*sin^2theta] per route; dx/ell is the range sensitivity to an anchor x shift."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, '/home/user/work/palo_final/code'); import ekf_diag as D
import ekf as E; b0, b1 = E.CONFIG['range_model']['b0_m_fixed'], E.CONFIG['range_model']['b1_m_fitted']; H = E.H
rows = []; bins = []
for route in ('Loop', 'Zigzag'):
    d = D.load(route); X = d['X']; Tr = d['Tr']; w = d['win']
    xr, yr = np.interp(X.t, Tr.t, Tr.x), np.interp(X.t, Tr.t, Tr.y); dx = xr-D.AXd; dy = yr-D.AYd; r2 = dx*dx+dy*dy; ell = np.sqrt(r2+H*H)
    v = (np.isfinite(X.range_direct_m) & (X.range_direct_m > .5) & (X.range_direct_m < 15) & X.t.between(*w)).values
    e = (X.range_direct_m - (ell + b0 + b1*r2/ell**2)).values[v]; dx, dy, ell, r2 = dx[v], dy[v], ell[v], r2[v]
    for name, A in (('offset only', np.c_[np.ones_like(e)]), ('offset + anchor xy shift', np.c_[np.ones_like(e), -dx/ell, -dy/ell]),
                    ('offset + anchor xy + sin2', np.c_[np.ones_like(e), -dx/ell, -dy/ell, r2/ell**2])):
        b, *_ = np.linalg.lstsq(A, e, rcond=None); res = e - A@b
        rows.append(dict(route=route, model=name, coef_cm=np.round(100*b, 2).tolist(), resid_rms_cm=100*np.sqrt(np.mean(res**2)), n=len(e)))
    q = pd.DataFrame(dict(dx=dx, e=e)); q['bin'] = (np.floor(q.dx/0.5)*0.5).round(2)
    g = q.groupby('bin').e.agg(['size', 'mean']).reset_index(); g['route'] = route; g['mean'] *= 100; bins.append(g)
R = pd.DataFrame(rows); R.to_csv('out/R3_range_residual_structure.csv', index=False); print(R.to_string())
B = pd.concat(bins); B.to_csv('out/R3_range_residual_by_dx.csv', index=False); print(B.round(1).to_string())
