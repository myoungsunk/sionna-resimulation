"""R5: linearization consistency. 'standard' = C6 filter as published; 'ideal' = the same filter with every Jacobian
(propagation F, range H, polarization H) evaluated at the LiDAR reference state instead of the estimate (ideal-EKF test,
diagnosis only; the residual still uses the estimate). For the global rotation about the anchor, n = [-(y-ya), x-xa, 1],
the filter's own standard deviation of the rotation angle is sigma_phi = 1/sqrt(n^T P^-1 n) (x, y, psi block)."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, '/home/user/work/palo_final/code'); import ekf_diag as D
rows = []
for route in ('Loop', 'Zigzag'):
    Tr = D.load(route)['Tr']
    for arm in ('H0', 'H1', 'H2'):
        for jr in (False, True):
            per, out, _, _ = D.run(route, arm, jac_ref=jr)
            t = np.array([o['t'] for o in out]); e = np.array([o['eh'] for o in out]); Pf = np.array([o['Pfull'] for o in out])
            sig = np.sqrt(Pf[:, :, 2, 2]); xr = np.interp(t, Tr.t, Tr.x); yr = np.interp(t, Tr.t, Tr.y)
            n = np.stack([-(yr-D.AYd), xr-D.AXd, np.ones_like(xr)], 1)
            Pi = np.linalg.inv(Pf); sphi = 1/np.sqrt(np.einsum('ti,tsij,tj->ts', n, Pi, n))
            nees = np.einsum('tsi,tsij,tsj->ts', np.stack([np.array([o['ex'] for o in out]), np.array([o['ey'] for o in out]), e], 2), Pi, np.stack([np.array([o['ex'] for o in out]), np.array([o['ey'] for o in out]), e], 2))
            h, p = D.table(per)
            rows.append(dict(route=route, arm=arm, jacobian='reference (ideal)' if jr else 'estimate (paper)', head_deg=h, pos_cm=p,
                             frac_outside_2sigma=float(np.mean(np.abs(e) > 2*sig)), mean_NEES3=float(nees.mean()),
                             median_sigma_psi_deg=float(np.rad2deg(np.median(sig))), median_sigma_rot_deg=float(np.rad2deg(np.median(sphi))),
                             median_abs_e_deg=float(np.rad2deg(np.median(np.abs(e))))))
            print(rows[-1], flush=True)
pd.DataFrame(rows).to_csv('out/R5_linearization.csv', index=False)
