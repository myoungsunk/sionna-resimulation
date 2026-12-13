"""Compare the mW-averaged RX-level FP recalibration (branch analysis/awpl-rxlevel-recal-mw-20261213, commit d74370a)
with the Sionna RT data that is on GitHub.

usage: python -I compare_recal_vs_rt.py <recal out dir> <F6_RF_PACKAGE_MEASTRAJ_20261212 dir> <out dir>

Station sweep: s_CURRENT / s_PRIMARY / s_SENS vs s_sim of station_sweep_points_recal.csv
  (s_sim = EQ5 table column 'new RT, first path, full', same pose, same first-path processing).
Drive B / C2: per-transaction s_CURRENT / s_PRIMARY / s_SENS and measured wideband rx_A/rx_B
  vs RF_MEASUREMENTS.csv of the measured-trajectory RT package (full_*_TX0_db = all-path wideband power).
  Port mapping follows run_meastraj_filter.py (s_rt = (P_RX1 - P_RX0)/(P_RX0 + P_RX1), TX0):
  measured A <-> RT 'B' (RX1, LP_minus45), measured B <-> RT 'A' (RX0, LP_plus45).
  The first-path RT s (from H_full.npy, Git LFS) was not readable here, so the drive comparison is wideband only.
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

REC, PKG, OUT = (Path(a) for a in sys.argv[1:4]); OUT.mkdir(parents=True, exist_ok=True)
CAL = ("CURRENT", "PRIMARY", "SENS")
AX = 5.3586   # anchor x on the map, as AXm + REAR0 in run_meastraj_filter.py


def zone(dx):
    a = np.abs(dx)
    return np.where(a < 0.8, "near", np.where(a < 2.0, "mid", "far"))


def stats(m, r):
    k = np.isfinite(m) & np.isfinite(r); m, r = m[k], r[k]; e = m - r
    return dict(n=int(k.sum()), mean_offset=e.mean(), rmse=np.sqrt(np.mean(e ** 2)), corr=np.corrcoef(m, r)[0, 1],
                sign_agree=np.mean(np.sign(m) == np.sign(r)))


def fit2psi(psi_deg, s):
    p = np.deg2rad(psi_deg); c = np.linalg.lstsq(np.c_[np.ones(len(p)), np.cos(2 * p), np.sin(2 * p)], s, rcond=None)[0]
    return c[0], np.hypot(c[1], c[2]), 0.5 * np.degrees(np.arctan2(c[2], c[1]))


def wrap90(d):
    return (d + 90) % 180 - 90


# ---------------- station sweep ----------------
P = pd.read_csv(REC / "station_sweep_points_recal.csv")
P["zone"] = zone(P.dx_m.values)
common = P[["s_PRIMARY", "s_SENS"]].notna().all(1)
rows = []
for zn in ("all", "near", "mid", "far"):
    sel = common & ((P.zone == zn) if zn != "all" else True)
    for cal in CAL:
        rows.append(dict(level="station_pose", run="station", zone=zn, quantity=f"s_{cal} vs s_sim", **stats(P.loc[sel, f"s_{cal}"].values, P.loc[sel, "s_sim"].values)))
ST = pd.DataFrame(rows)
P[["station", "station_id", "dx_m", "zone", "psi_deg", "s_sim", "s_CURRENT", "s_PRIMARY", "s_SENS"]].assign(
    common=common, e_CURRENT=P.s_CURRENT - P.s_sim, e_PRIMARY=P.s_PRIMARY - P.s_sim, e_SENS=P.s_SENS - P.s_sim).to_csv(OUT / "station_pose_vs_rt.csv", index=False)

# per-station 2psi fit: s = c0 + A cos(2(psi - psi0)) for measured (common poses) and RT at the same poses
F = []
for st, g in P[common].groupby("station"):
    if len(g) < 12:
        continue
    c0r, ar, pr = fit2psi(g.psi_deg.values, g.s_sim.values)
    row = dict(station=st, dx_m=g.dx_m.iloc[0], zone=g.zone.iloc[0], n=len(g), rt_c0=c0r, rt_amp=ar, rt_psi0=pr)
    for cal in CAL:
        c0, a, p = fit2psi(g.psi_deg.values, g[f"s_{cal}"].values)
        row.update({f"{cal}_c0": c0, f"{cal}_amp": a, f"{cal}_psi0": p, f"{cal}_dpsi0": wrap90(p - pr), f"{cal}_damp": a - ar, f"{cal}_dc0": c0 - c0r})
    F.append(row)
F = pd.DataFrame(F); F.to_csv(OUT / "station_fit_vs_rt.csv", index=False)
FS = []
for zn in ("all", "near", "mid", "far"):
    g = F if zn == "all" else F[F.zone == zn]
    for cal in CAL:
        FS.append(dict(zone=zn, calibration=cal, n_station=len(g), amp_meas_mean=g[f"{cal}_amp"].mean(), amp_rt_mean=g.rt_amp.mean(),
                       amp_ratio_mean=(g[f"{cal}_amp"] / g.rt_amp).mean(), dpsi0_mean_deg=g[f"{cal}_dpsi0"].mean(),
                       dpsi0_rms_deg=np.sqrt(np.mean(g[f"{cal}_dpsi0"] ** 2)), dc0_mean=g[f"{cal}_dc0"].mean()))
pd.DataFrame(FS).to_csv(OUT / "station_fit_vs_rt_summary.csv", index=False)

# ---------------- drives B, C2 ----------------
D = []; TX = []
for run in ("B", "C2"):
    m = pd.read_csv(REC / f"rf_txn_{run}_recal.csv"); m = m[m.ok == True].reset_index(drop=True)
    r = pd.read_csv(PKG / run / "RF_MEASUREMENTS.csv")
    assert (m.txn.values == r.txn.values).all() and np.nanmax(np.abs(m.s.values - r.s_meas.values)) == 0
    pa, pb = 10 ** (r.full_B_TX0_db / 10), 10 ** (r.full_A_TX0_db / 10)      # mapped to measured A, B
    s_rt = ((pa - pb) / (pa + pb)).values                                     # = (P_RX1 - P_RX0)/sum, measured s sign
    ma, mb = 10 ** (m.rx_A_dbm / 10), 10 ** (m.rx_B_dbm / 10)
    s_rx = ((ma - mb) / (ma + mb)).values                                     # measured wideband s
    z = zone(r.x_map_m.values - AX)
    TX.append(pd.DataFrame(dict(run=run, txn=m.txn, x_map_m=r.x_map_m, yaw_deg=r.yaw_deg, zone=z, s_rt_wb_tx0=s_rt, s_rx_meas_wb=s_rx,
                                s_CURRENT=m.s_CURRENT, s_PRIMARY=m.s_PRIMARY, s_SENS=m.s_SENS,
                                rx_A_dbm=m.rx_A_dbm, rx_B_dbm=m.rx_B_dbm, rt_A_db=r.full_B_TX0_db, rt_B_db=r.full_A_TX0_db)))
    ok = m[["s_PRIMARY", "s_SENS"]].notna().all(1).values
    for zn in ("all", "near", "mid", "far"):
        sel = ok & ((z == zn) if zn != "all" else True)
        for cal in CAL:
            D.append(dict(level="drive_txn", run=run, zone=zn, quantity=f"s_{cal} (FP) vs s_rt wideband TX0", **stats(m[f"s_{cal}"].values[sel], s_rt[sel])))
        D.append(dict(level="drive_txn", run=run, zone=zn, quantity="s_rx measured wideband vs s_rt wideband TX0", **stats(s_rx[sel], s_rt[sel])))
        D.append(dict(level="drive_txn", run=run, zone=zn, quantity="port A level dBm vs RT dB", **stats(m.rx_A_dbm.values[sel], r.full_B_TX0_db.values[sel])))
        D.append(dict(level="drive_txn", run=run, zone=zn, quantity="port B level dBm vs RT dB", **stats(m.rx_B_dbm.values[sel], r.full_A_TX0_db.values[sel])))
        D.append(dict(level="drive_txn", run=run, zone=zn, quantity="A-B difference dB vs RT", **stats((m.rx_A_dbm - m.rx_B_dbm).values[sel], (r.full_B_TX0_db - r.full_A_TX0_db).values[sel])))
pd.concat(TX).to_csv(OUT / "drive_txn_vs_rt.csv", index=False)
pd.concat([ST, pd.DataFrame(D)]).to_csv(OUT / "stats_vs_rt.csv", index=False)
print(pd.concat([ST, pd.DataFrame(D)]).round(4).to_string()); print(pd.DataFrame(FS).round(4).to_string())
