"""[RAY TRACING SIMULATION on measured poses] Does multipath give wrong global-rotation information?

Sionna RT package F6_RF_PACKAGE_MEASTRAJ_20261212 (branch data/f6-meastraj-rt-20261212): H_full and H_LoS at every
measured truth pose of B and C2 (= Zigzag). First-path s from H with the processing of run_meastraj_filter.py
(branch analysis/awpl-rt-vs-meas-xpol-20261213): TX0, Hann window, 4x zero-padded IFFT, first sample >= 30 % of the
peak of sqrt(P_A + P_B), s = (P_B - P_A)/(P_A + P_B) (RX order LP_plus45, LP_minus45).
Only epochs inside the C6 window are used, so the poses match meas_drive.py.

Three residuals, each projected on a rotation sensitivity Hg to give the global rotation it prefers (deg):
  e_mp    = s_fp_full - s_fp_LoS                 pure multipath, model = LoS   (Hg_LoS from the FFD LoS model)
  e_RTcal = s_fp_full - h_RTst(x, psi)           RT analog of the filter: a station model fitted to the RT centerline
                                                 sweep (station_pose_vs_rt.csv, s_sim = RT first path, all paths),
                                                 evaluated without y like M4    (Hg_RTst = dh/dpsi - dy dh/dx)
  e_meas  = s_meas - h_M4(x, psi)               measurement, from meas_drive.py (same poses, PRIMARY)
Also checks the FFD LoS model against the RT LoS first-path s at the same (off-axis) poses.
usage: python -B code/rt_drive.py   (needs /home/user/work/f6/{B,C2}/H_full.npy, H_LoS.npy, RF_MEASUREMENTS.csv)
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ffd_los as F
from common import *

OUT = HERE / 'results'
PKG = WORK / 'f6'
AXR, AYR = 5.3564 - REAR0, 0.0 - LAT0                         # RT scene anchor in the drive frame
WIN = {'B': (23847.392755777, 24634.807744064), 'C2': (26003.986794037002, 26372.351174747)}
NAME = {'B': 'B', 'C2': 'Zigzag'}
LOS = F.LoSModel(WORK / 'LP_plus45_sub8.npz', WORK / 'LP_minus45_sub8.npz')
D = np.deg2rad(0.5)
fq = np.load(PKG / 'frequencies_hz.npy'); NF = len(fq); NP = 4 * NF; win = np.hanning(NF)


def fp_obs(Hf):
    cir = np.fft.ifft(Hf[:, :, :, 0] * win[None, :, None], n=NP, axis=1); P = np.abs(cir) ** 2
    A = np.sqrt(P[:, :, 0] + P[:, :, 1]); idx = np.argmax(A >= 0.3 * A.max(1, keepdims=True), 1)
    PA, PB = P[np.arange(len(P)), idx, 0], P[np.arange(len(P)), idx, 1]
    return (PB - PA) / (PA + PB)


class RTStation:
    """Per-station c0 + a cos2psi + b sin2psi fitted to RT centerline first-path s; interpolated like the C6 M4 model."""
    def __init__(self):
        p = pd.read_csv(HERE / 'inputs' / 'station_pose_vs_rt.csv')
        rows = []
        for st, q in p.groupby('station', sort=False):
            ps = np.deg2rad(q.psi_deg.values); A = np.c_[np.ones(len(ps)), np.cos(2 * ps), np.sin(2 * ps)]
            c = np.linalg.lstsq(A, q.s_sim.values, rcond=None)[0]; rows.append((q.dx_m.iloc[0], *c))
        t = np.array(sorted(rows)); _, u = np.unique(np.round(t[:, 0], 2), return_index=True); t = t[u]
        self.dx, self.C0, self.A, self.B = t.T
        self.g = [np.gradient(v, self.dx) for v in (self.C0, self.A, self.B)]
        pd.DataFrame(t, columns=['dx_m', 'c0', 'a', 'b']).to_csv(OUT / 'rt_station_model_fp_full.csv', index=False, float_format='%.6g')

    def hs(self, dx, psi):
        dc = np.clip(dx, self.dx[0], self.dx[-1]); inr = (dx > self.dx[0]) & (dx < self.dx[-1])
        c2, s2 = np.cos(2 * psi), np.sin(2 * psi); I = lambda v: np.interp(dc, self.dx, v)
        h = I(self.C0) + I(self.A) * c2 + I(self.B) * s2
        hx = np.where(inr, I(self.g[0]) + I(self.g[1]) * c2 + I(self.g[2]) * s2, 0.0)
        return h, hx, -2 * I(self.A) * s2 + 2 * I(self.B) * c2


def pull(Hg, e, R):
    return np.degrees(np.sum(Hg * e / R) / np.sum(Hg ** 2 / R))


if __name__ == '__main__':
    RT = RTStation()
    meas = pd.read_csv(OUT / 'meas_drive_epochs.csv.gz')
    allr, summ, bins = [], [], []
    for run in ('B', 'C2'):
        m = pd.read_csv(PKG / run / 'RF_MEASUREMENTS.csv')
        sf = fp_obs(np.load(PKG / run / 'H_full.npy'))[m.pose_id.values]; sl = fp_obs(np.load(PKG / run / 'H_LoS.npy'))[m.pose_id.values]
        k = (m.t_mono_s >= WIN[run][0]) & (m.t_mono_s <= WIN[run][1])
        d = pd.DataFrame(dict(route=NAME[run], t=m.t_mono_s[k] - WIN[run][0], dx=m.x_map_m[k] - REAR0 - AXR, dy=m.y_map_m[k] - LAT0 - AYR,
                              psi=np.deg2rad(m.yaw_deg[k]), s_fp_full=sf[k], s_fp_LoS=sl[k])).reset_index(drop=True)
        d['s_LoS_model'] = LOS.s(AX + d.dx, AY + d.dy, d.psi)            # model evaluated relative to the RT anchor
        x1, y1 = rot(d.dx.values, d.dy.values, D); x2, y2 = rot(d.dx.values, d.dy.values, -D)
        d['Hg_LoS'] = (LOS.s(AX + x1, AY + y1, d.psi + D) - LOS.s(AX + x2, AY + y2, d.psi - D)) / (2 * D)
        h, hx, hp = RT.hs(d.dx.values, d.psi.values)
        d['h_RTst'], d['Hg_RTst'] = h, hp - d.dy * hx
        d['R'] = r_ss(d.dx, d.dy)
        d['e_mp'] = d.s_fp_full - d.s_fp_LoS; d['e_RTcal'] = d.s_fp_full - d.h_RTst
        # measured residual on the same poses (nearest epoch in time, both from the same txn stream)
        q = meas[meas.route == NAME[run]].sort_values('t')
        j = np.clip(np.searchsorted(q.t.values, d.t.values), 1, len(q) - 1); j = np.where(np.abs(q.t.values[j - 1] - d.t.values) < np.abs(q.t.values[j] - d.t.values), j - 1, j)
        dt = np.abs(q.t.values[j] - d.t.values)
        d['e_meas'] = np.where(dt < 0.05, q.e.values[j], np.nan); d['Hg_M4'] = np.where(dt < 0.05, q.Hg_M4.values[j], np.nan)
        d['zone'] = np.array(ZONES)[zone(d.dx.values)]
        allr.append(d)
        print(run, len(d), 'matched meas', np.isfinite(d.e_meas).sum(),
              'LoS model vs RT LoS first path: rms %.4f, corr %.4f' % (np.sqrt(np.mean((d.s_LoS_model - d.s_fp_LoS) ** 2)), np.corrcoef(d.s_LoS_model, d.s_fp_LoS)[0, 1]))
        for zn, q2 in [('all', d)] + [(z, d[d.zone == z]) for z in ZONES]:
            ok = np.isfinite(q2.e_meas)
            summ.append(dict(route=NAME[run], zone=zn, n=len(q2),
                             rms_LoSmodel_minus_RTLoS=np.sqrt(np.mean((q2.s_LoS_model - q2.s_fp_LoS) ** 2)),
                             rms_e_mp=np.sqrt(np.mean(q2.e_mp ** 2)), rms_e_RTcal=np.sqrt(np.mean(q2.e_RTcal ** 2)), rms_e_meas=np.sqrt(np.mean(q2.e_meas[ok] ** 2)),
                             pull_mp_LoS_deg=pull(q2.Hg_LoS, q2.e_mp, q2.R), pull_RTcal_deg=pull(q2.Hg_RTst, q2.e_RTcal, q2.R),
                             pull_meas_M4_deg=pull(q2.Hg_M4[ok], q2.e_meas[ok], q2.R[ok]),
                             mean_I_rot_LoS=np.mean(q2.Hg_LoS ** 2 / q2.R), mean_I_rot_RTst=np.mean(q2.Hg_RTst ** 2 / q2.R),
                             sign_agree_Hg_RTst_vs_LoS=np.mean(np.sign(q2.Hg_RTst) == np.sign(q2.Hg_LoS))))
    A = pd.concat(allr); A.to_csv(OUT / 'rt_drive_epochs.csv.gz', index=False, float_format='%.6g', compression={'method': 'gzip', 'mtime': 0})
    S = pd.DataFrame(summ); S.to_csv(OUT / 'rt_drive_summary.csv', index=False, float_format='%.5g'); print(S.round(3).to_string())
