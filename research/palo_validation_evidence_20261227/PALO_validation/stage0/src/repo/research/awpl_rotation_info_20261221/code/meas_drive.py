"""[MEASUREMENT + LoS SIMULATION on measured poses] Global-rotation information along the measured drives.

Drives: Loop and Zigzag (Paper 1, C6 inputs) and B (supplementary, same C6 calibration). For each RF epoch inside the
C6 window with a finite s (PRIMARY) the truth pose (map ICP) is taken and:
  filter view (M4 station model, as the C6 EKF evaluates it; the model has no y dependence):
      dpsi_M4 = dh/dpsi, dx_M4 = dh/dx,  Hg_M4 = dpsi_M4 - (y - y_a) dx_M4
  LoS simulation (HFSS FFD, sim_map.py model) at the same pose: dpsi_LoS, Hg_LoS, tangential = Hg_LoS - dpsi_LoS
  residual e = s_meas - h_M4(x_true, psi_true)
  R = C6 R_ss (kappa_s V_s)
Outputs:
  cumulative rotation information J(t) = sum Hg^2/R and sigma_delta(t) = 1/sqrt(J)   (range adds nothing: H_r g = 0)
  rotation pull of the residuals b = sum(Hg e/R)/sum(Hg^2/R): the global rotation (deg) that the measured s prefers
      when the true trajectory is rotated about the anchor. Zero-mean if the model is right. 95% interval from a
      moving-block bootstrap (30 s blocks).
  ambiguity function over the global rotation delta in [-180, 180]: J_M4(delta) with the measured s and the M4 model,
      and J_LoS(delta) noise free with the LoS model.
usage: python -B code/meas_drive.py
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'awpl_heading_rmse_vs_axes_20261221' / 'c6_snapshot' / 'code'))
import ekf as C6K
import ffd_los as F
from common import *
import ekf as C6K

OUT = HERE / 'results'; OUT.mkdir(exist_ok=True)
INPUTS = {'Loop': C6K.ROOT / 'inputs' / 'Loop.npz', 'Zigzag': C6K.ROOT / 'inputs' / 'Zigzag.npz',
          'B': REF / 'supplementary_inputs' / 'B.npz'}
STATIONS = pd.read_csv(C6K.ROOT / 'calibration' / 'stations_22.csv', float_precision='round_trip')
M4 = C6K.Model(STATIONS)
LOS = F.LoSModel(WORK / 'LP_plus45_sub8.npz', WORK / 'LP_minus45_sub8.npz')
D = np.deg2rad(0.5)
BLOCK_S, NBOOT = 30.0, 2000


def epochs(route):
    with np.load(INPUTS[route]) as f:
        X = pd.DataFrame(f['X'], columns=['t', 's', 'range']); Tr = pd.DataFrame(f['Tr'], columns=['t', 'x', 'y', 'yaw']); w = f['win']
    X = X[(X.t >= w[0]) & (X.t <= w[1]) & np.isfinite(X.s)].reset_index(drop=True)
    x, y, psi = (np.interp(X.t, Tr.t, Tr[c]) for c in ('x', 'y', 'yaw'))
    d = pd.DataFrame(dict(t=X.t - w[0], x=x, y=y, psi=psi, s=X.s))
    d['dx'], d['dy'] = d.x - AX, d.y - AY
    h, hx, hp = M4.hs(d.x.values, d.psi.values)
    d['h_M4'], d['dx_M4'], d['dpsi_M4'] = h, hx, hp
    d['Hg_M4'] = hp - d.dy * hx
    d['e'] = d.s - d.h_M4
    d['R'] = r_ss(d.dx, d.dy)
    s0 = LOS.s(d.x, d.y, d.psi)
    sp = (LOS.s(d.x, d.y, d.psi + D) - LOS.s(d.x, d.y, d.psi - D)) / (2 * D)
    x1, y1 = rot(d.dx.values, d.dy.values, D); x2, y2 = rot(d.dx.values, d.dy.values, -D)
    hg = (LOS.s(AX + x1, AY + y1, d.psi + D) - LOS.s(AX + x2, AY + y2, d.psi - D)) / (2 * D)
    d['s_LoS'], d['dpsi_LoS'], d['Hg_LoS'], d['tangential_LoS'] = s0, sp, hg, hg - sp
    d['zone'] = np.array(ZONES)[zone(d.dx.values)]
    d['psi_mod180_deg'] = np.degrees(d.psi) % 180
    return d


def pull(Hg, e, R):
    return np.degrees(np.sum(Hg * e / R) / np.sum(Hg ** 2 / R))


def boot_ci(d, col_hg, rng):
    blk = (d.t // BLOCK_S).astype(int).values; ids = np.unique(blk); groups = [np.flatnonzero(blk == i) for i in ids]
    Hg, e, R = d[col_hg].values, d.e.values, d.R.values
    num = np.array([np.sum(Hg[g] * e[g] / R[g]) for g in groups]); den = np.array([np.sum(Hg[g] ** 2 / R[g]) for g in groups])
    b = []
    for _ in range(NBOOT):
        k = rng.integers(0, len(groups), len(groups)); b.append(np.degrees(num[k].sum() / den[k].sum()))
    return np.percentile(b, [2.5, 97.5])


def ambiguity(d, step=1.0):
    deltas = np.arange(-180, 180 + step / 2, step); rows = []
    sub = d.iloc[::2]                                       # every second epoch for the LoS part (cost)
    for dl in deltas:
        a = np.deg2rad(dl)
        xr, yr = rot(d.dx.values, d.dy.values, a)
        hm = M4.hs(AX + xr, d.psi.values + a)[0]
        jm = np.sum((d.s.values - hm) ** 2 / d.R.values)
        xr2, yr2 = rot(sub.dx.values, sub.dy.values, a)
        sl = LOS.s(AX + xr2, AY + yr2, sub.psi.values + a)
        jl = np.sum((sub.s_LoS.values - sl) ** 2 / sub.R.values) * 2
        rows.append(dict(delta_deg=dl, J_M4_meas=jm, J_LoS_noisefree=jl))
    A = pd.DataFrame(rows); A['dJ_M4_meas'] = A.J_M4_meas - A.loc[A.delta_deg == 0, 'J_M4_meas'].iloc[0]
    return A


if __name__ == '__main__':
    rng = np.random.default_rng(20261221)
    summ, wins, ambs, allep = [], [], [], []
    for route in ('Loop', 'Zigzag', 'B'):
        d = epochs(route); d.insert(0, 'route', route); allep.append(d)
        d['J_M4_cum'] = np.cumsum(d.Hg_M4 ** 2 / d.R); d['J_LoS_cum'] = np.cumsum(d.Hg_LoS ** 2 / d.R)
        for zn, q in [('all', d)] + [(z, d[d.zone == z]) for z in ZONES]:
            if len(q) < 30:
                continue
            row = dict(route=route, zone=zn, n=len(q), duration_s=q.t.max() - q.t.min() if zn == 'all' else np.nan,
                       resid_rms=np.sqrt(np.mean(q.e ** 2)), resid_mean=q.e.mean(),
                       mean_I_rot_M4=np.mean(q.Hg_M4 ** 2 / q.R), mean_I_rot_LoS=np.mean(q.Hg_LoS ** 2 / q.R),
                       mean_I_psi_M4=np.mean(q.dpsi_M4 ** 2 / q.R), mean_I_psi_LoS=np.mean(q.dpsi_LoS ** 2 / q.R),
                       rms_tangential_LoS=np.sqrt(np.mean(q.tangential_LoS ** 2)),
                       sigma_delta_all_updates_M4_deg=np.degrees(1 / np.sqrt(np.sum(q.Hg_M4 ** 2 / q.R))),
                       sigma_delta_all_updates_LoS_deg=np.degrees(1 / np.sqrt(np.sum(q.Hg_LoS ** 2 / q.R))),
                       rotation_pull_M4_deg=pull(q.Hg_M4.values, q.e.values, q.R.values),
                       sign_agree_Hg_M4_vs_LoS=np.mean(np.sign(q.Hg_M4) == np.sign(q.Hg_LoS)),
                       corr_Hg_M4_vs_LoS=np.corrcoef(q.Hg_M4, q.Hg_LoS)[0, 1])
            lo, hi = boot_ci(q, 'Hg_M4', rng); row['rotation_pull_M4_ci95_lo'], row['rotation_pull_M4_ci95_hi'] = lo, hi
            summ.append(row)
        # 60 s windows
        for k, q in d.groupby((d.t // 60).astype(int)):
            if len(q) < 30:
                continue
            J = np.sum(q.Hg_M4 ** 2 / q.R)
            wins.append(dict(route=route, t_start_s=60 * k, n=len(q), median_abs_dx=np.median(np.abs(q.dx)), median_abs_dy=np.median(np.abs(q.dy)),
                             frac_psi_within_15deg_of_axis=np.mean(np.minimum(q.psi_mod180_deg % 90, 90 - q.psi_mod180_deg % 90) < 15),
                             J_rot_M4=J, J_rot_LoS=np.sum(q.Hg_LoS ** 2 / q.R), sigma_delta_window_M4_deg=np.degrees(1 / np.sqrt(J)),
                             rotation_pull_M4_deg=pull(q.Hg_M4.values, q.e.values, q.R.values)))
        A = ambiguity(d); A.insert(0, 'route', route); ambs.append(A)
        print(route, 'done', len(d))
    E = pd.concat(allep); E.to_csv(OUT / 'meas_drive_epochs.csv.gz', index=False, float_format='%.6g', compression={'method': 'gzip', 'mtime': 0})
    pd.DataFrame(summ).to_csv(OUT / 'meas_drive_summary.csv', index=False, float_format='%.5g')
    pd.DataFrame(wins).to_csv(OUT / 'meas_drive_windows_60s.csv', index=False, float_format='%.5g')
    pd.concat(ambs).to_csv(OUT / 'meas_drive_ambiguity.csv', index=False, float_format='%.6g')
    print(pd.DataFrame(summ).to_string())
