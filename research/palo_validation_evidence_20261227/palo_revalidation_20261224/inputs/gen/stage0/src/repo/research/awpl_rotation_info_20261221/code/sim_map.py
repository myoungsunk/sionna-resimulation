"""[SIMULATION, LoS only] Global-rotation information map from the HFSS far-field banks.

For every grid pose (dx, dy, psi) around the anchor:
  ds/dpsi          independent heading sensitivity (position fixed)
  H_s g            global-rotation sensitivity, g = d(x, y, psi)/d(delta) for a rotation delta of the whole pose about the
                   vertical axis through the anchor: g = [-(y - y_a), x - x_a, 1]. Computed by rotating the pose (+/-0.5 deg).
  ds/dphi|psi      = H_s g - ds/dpsi, the tangential (bearing) term the station model does not contain
  I_rot = (H_s g)^2 / R_ss, I_psi = (ds/dpsi)^2 / R_ss with the C6 filter R_ss (kappa_s V_s)
Range is invariant under g exactly (h_r depends on the anchor distance only), so H_r g = 0 and I_rot is all the
rotation information that one range + s update carries.
Also: the 180 deg global rotation (pose -> R(pi) pose, psi + pi), which range cannot see.
usage: python -B code/sim_map.py   (needs /home/user/work/LP_{plus,minus}45_sub8.npz, see README)
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ffd_los as F
from common import *

OUT = HERE / 'results'; OUT.mkdir(exist_ok=True)
M = F.LoSModel(WORK / 'LP_plus45_sub8.npz', WORK / 'LP_minus45_sub8.npz')
D = np.deg2rad(0.5)


def sens(dx, dy, psi):
    s0 = M.s(AX + dx, AY + dy, psi)
    sp = (M.s(AX + dx, AY + dy, psi + D) - M.s(AX + dx, AY + dy, psi - D)) / (2 * D)
    x1, y1 = rot(dx, dy, D); x2, y2 = rot(dx, dy, -D)
    hg = (M.s(AX + x1, AY + y1, psi + D) - M.s(AX + x2, AY + y2, psi - D)) / (2 * D)
    rho = np.hypot(dx, dy); ux, uy = np.where(rho > 1e-6, dx / np.maximum(rho, 1e-9), 1.0), np.where(rho > 1e-6, dy / np.maximum(rho, 1e-9), 0.0)
    e = 0.01
    sr = (M.s(AX + dx + e * ux, AY + dy + e * uy, psi) - M.s(AX + dx - e * ux, AY + dy - e * uy, psi)) / (2 * e)
    xr, yr = rot(dx, dy, np.pi)
    s180 = M.s(AX + xr, AY + yr, psi + np.pi)
    return s0, sp, hg, sr, s180


def check_frame():
    t = pd.read_csv(HERE / 'inputs' / 'closed_vs_fit_vs_meas_by_distance__256373d.csv')
    psi = np.deg2rad(np.arange(0, 360, 5.0)); rows = []
    for _, r in t.iterrows():
        c0, eta, p0 = F.fit4(psi, M.s(AX + r.dx, AY, psi))
        rows.append(dict(station=r.att, dx_m=r.dx, ffd_los_s0=c0, ffd_los_eta=eta, ffd_los_psi0_deg=p0,
                         rt_los_fit_eta=r.fL_eta, rt_los_fit_psi0_deg=r.fL_psi, rt_fp_all_eta=r.fFp_eta, rt_fp_all_psi0_deg=r.fFp_psi,
                         rt_total_all_eta=r.fF_eta, rt_total_all_psi0_deg=r.fF_psi, meas_eta=r.M_eta, meas_psi0_deg=r.M_psi))
    f = pd.DataFrame(rows); f.to_csv(OUT / 'sim_frame_check_vs_rt_los.csv', index=False, float_format='%.5g')
    dpsi = wrapd(2 * (f.ffd_los_psi0_deg - f.rt_los_fit_psi0_deg)) / 2
    print('frame check vs RT LoS fit: eta rms %.4f, psi0 rms %.3f deg' % (np.sqrt(np.mean((f.ffd_los_eta - f.rt_los_fit_eta) ** 2)), np.sqrt(np.mean(dpsi ** 2))))


def grid():
    dxs = np.round(np.arange(-3.6, 3.81, 0.1), 2); dys = np.round(np.arange(-0.9, 0.91, 0.1), 2); ps = np.arange(0, 360, 5.0)
    DX, DY, PS = np.meshgrid(dxs, dys, ps, indexing='ij')
    s0, sp, hg, sr, s180 = sens(DX.ravel(), DY.ravel(), np.deg2rad(PS.ravel()))
    R = r_ss(DX.ravel(), DY.ravel())
    g = pd.DataFrame(dict(dx_m=DX.ravel(), dy_m=DY.ravel(), psi_deg=PS.ravel(), s=s0, ds_dpsi=sp, Hs_g=hg,
                          ds_dphi_tangential=hg - sp, ds_drho=sr, s_rot180=s180, R_ss=R,
                          I_rot=hg ** 2 / R, I_psi=sp ** 2 / R))
    g.to_csv(OUT / 'sim_grid_los.csv.gz', index=False, float_format='%.5g', compression={'method': 'gzip', 'mtime': 0})
    # per position summary over headings
    rows = []
    for (dx, dy), q in g.groupby(['dx_m', 'dy_m']):
        hg, sp = q.Hs_g.values, q.ds_dpsi.values
        rows.append(dict(dx_m=dx, dy_m=dy, rho_m=np.hypot(dx, dy), R_ss=q.R_ss.iloc[0],
                         mean_I_rot=q.I_rot.mean(), mean_I_psi=q.I_psi.mean(),
                         sigma_delta_1upd_deg=np.degrees(1 / np.sqrt(q.I_rot.mean())),
                         sigma_psi_1upd_deg=np.degrees(1 / np.sqrt(q.I_psi.mean())),
                         rms_Hs_g=np.sqrt(np.mean(hg ** 2)), rms_ds_dpsi=np.sqrt(np.mean(sp ** 2)),
                         rms_tangential=np.sqrt(np.mean((hg - sp) ** 2)),
                         info_ratio_rot_over_psi=q.I_rot.mean() / q.I_psi.mean(),
                         frac_psi_weak_rot=np.mean(np.abs(hg) < 0.25 * np.abs(hg).max()),
                         rms_s180_diff=np.sqrt(np.mean((q.s_rot180 - q.s) ** 2)),
                         I_180_per_upd=np.mean((q.s_rot180 - q.s) ** 2) / q.R_ss.iloc[0]))
    S = pd.DataFrame(rows); S.to_csv(OUT / 'sim_map_summary.csv', index=False, float_format='%.5g')
    return g, S


def nulls(g):
    """Headings where H_s g = 0 vs where ds/dpsi = 0 (sign changes on the 5 deg grid, linear interpolation)."""
    rows = []
    for (dx, dy), q in g.groupby(['dx_m', 'dy_m']):
        if dy not in (0.0, -0.3, 0.3, -0.6, 0.6, -0.45, 0.45) and abs(dy) > 1e-9 and round(abs(dy), 2) not in (0.3, 0.6):
            continue
        q = q.sort_values('psi_deg'); p = q.psi_deg.values
        for col in ('Hs_g', 'ds_dpsi'):
            v = q[col].values; v2 = np.r_[v, v[0]]; p2 = np.r_[p, 360.0]
            for i in range(len(v)):
                if v2[i] == 0 or v2[i] * v2[i + 1] < 0:
                    z = p2[i] + (p2[i + 1] - p2[i]) * v2[i] / (v2[i] - v2[i + 1])
                    rows.append(dict(dx_m=dx, dy_m=dy, quantity=col, null_psi_deg=z % 360))
    pd.DataFrame(rows).to_csv(OUT / 'sim_null_headings.csv', index=False, float_format='%.4g')


if __name__ == '__main__':
    check_frame()
    g, S = grid()
    nulls(g)
    a = S[S.dy_m == 0]
    print(a[['dx_m', 'sigma_delta_1upd_deg', 'sigma_psi_1upd_deg', 'info_ratio_rot_over_psi', 'rms_tangential', 'rms_s180_diff']].iloc[::5].to_string())
