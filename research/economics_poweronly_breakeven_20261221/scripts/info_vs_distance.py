"""Heading information of one stationary pose vs anchor offset, from the station-sweep fits (eq. 4).
s = s0 + eta cos2(psi - psi0) + e,  e ~ pose-level residual (free_rms).  Averaged over psi,
(ds/dpsi)^2 = 2 eta^2  ->  sigma_psi(pose) = free_rms / (sqrt(2) eta)  [rad].
Used only to bound the usable radius R_LP of one dual-LP anchor for the cost model.
usage: python scripts/info_vs_distance.py inputs/station_fits_eq5_20261209.csv H_m out/info_vs_distance.csv figs/info_vs_distance.png"""
import sys
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
src, H, dst, fig = sys.argv[1], float(sys.argv[2]), sys.argv[3], sys.argv[4]
f = pd.read_csv(src)
f['abs_dx'] = f.dx_m.abs()
f['elev_deg'] = np.degrees(np.arctan2(H, f.abs_dx))
f['sigma_psi_pose_deg'] = np.degrees(f.free_rms / (np.sqrt(2) * f.free_eta))
f['info_rel'] = (f.free_eta / f.free_rms) ** 2
f[['station', 'source', 'dx_m', 'abs_dx', 'elev_deg', 'free_eta', 'free_rms', 'sigma_psi_pose_deg', 'info_rel']].to_csv(dst, index=False)
fig_, ax = plt.subplots(1, 2, figsize=(9, 3.4))
for s, mk, c in [('meas', 'o', '#1f4e79'), ('sim', 's', '#9dc3e6')]:
    g = f[f.source == s]
    ax[0].plot(g.dx_m, g.free_eta, mk, color=c, label=s, ms=4)
    ax[1].plot(g.dx_m, g.sigma_psi_pose_deg, mk, color=c, label=s, ms=4)
ax[0].set_xlabel('anchor offset dx [m]'); ax[0].set_ylabel('eta (eq. 4)'); ax[0].set_ylim(0, 1.15)
ax[1].set_xlabel('anchor offset dx [m]'); ax[1].set_ylabel('sigma_psi per pose [deg]')
for a in ax: a.grid(alpha=.3); a.legend(frameon=False)
sec = ax[1].secondary_xaxis('top', functions=(lambda x: np.degrees(np.arctan2(H, np.abs(x) + 1e-9)), lambda e: H / np.tan(np.radians(np.clip(e, 1, 89)))))
sec.set_xlabel(f'elevation [deg] (H = {H} m)')
fig_.tight_layout(); fig_.savefig(fig, dpi=200)
m = f[f.source == 'meas']
for lo, hi in [(0, .7), (.7, 2.4), (2.4, 9)]:
    g = m[(m.abs_dx >= lo) & (m.abs_dx < hi)]
    print(f'|dx| {lo}-{hi}: n={len(g)} eta med {g.free_eta.median():.2f} rms med {g.free_rms.median():.3f} sigma_psi/pose med {g.sigma_psi_pose_deg.median():.1f} deg')
print('max |dx| measured', m.abs_dx.max(), 'min elevation', round(m.elev_deg.min(), 1))
