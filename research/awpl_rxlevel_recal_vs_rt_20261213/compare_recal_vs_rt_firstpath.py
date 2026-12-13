"""Drive B / C2: recalibrated measured s (CURRENT / PRIMARY / SENS, branch analysis/awpl-rxlevel-recal-mw-20261213, d74370a)
vs RT FIRST-PATH s from H_full.npy (F6_RF_PACKAGE_MEASTRAJ_20261212, data/f6-meastraj-rt-20261212, 94526b1, Git LFS).

First-path definition = fp_obs() of research/awpl_rt_vs_meas_20261213/meastraj_rt_filter/run_meastraj_filter.py
(analysis/awpl-rt-vs-meas-xpol-20261213, 911d8c1): TX0, Hann window over 257 bins, 4x zero-padded IFFT,
first delay bin where sqrt(P_RX0 + P_RX1) >= 0.3 * max, s_rt = (P_RX1 - P_RX0)/(P_RX0 + P_RX1) at that bin.
Port mapping as there: measured A <-> RT RX1 (LP_minus45), measured B <-> RT RX0 (LP_plus45). Rows aligned by txn.
Zones |x_map - 5.3586| < 0.8 / 0.8-2 / >= 2 m. Validation: CURRENT (= measured s) corr must reproduce
out/meastraj_pose_matched_s.csv of that branch (B all 0.9216, C2 all 0.5967).

Also the B-vs-C2 diagnosis of b_vs_c2_diagnosis.py with the RT reference switched to first path
(per-port RT FP power vs measured chip-corrected FP level; A-B difference; approx. per-port correction from txn means).

usage: python -I compare_recal_vs_rt_firstpath.py <recal mw code dir> <F6_RF_PACKAGE_MEASTRAJ_20261212 dir> <out dir>
writes: drive_txn_vs_rt_firstpath.csv, stats_vs_rt_firstpath.csv, b_vs_c2_diagnosis_firstpath.csv
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

CODE, PKG, OUT = (Path(a) for a in sys.argv[1:4]); OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(CODE))
from recal import fp_current, fp_recal   # noqa: E402

CAL = ("CURRENT", "PRIMARY", "SENS"); AX = 5.3586; C = 299792458.0
fq = np.load(PKG / "frequencies_hz.npy"); NF = len(fq); NP = 4 * NF; win = np.hanning(NF)


def fp_obs(Hf):
    """returns s_rt, P_RX0, P_RX1 (first-path bin, linear), wideband-free"""
    cir = np.fft.ifft(Hf[:, :, :, 0] * win[None, :, None], n=NP, axis=1); P = np.abs(cir) ** 2
    A = np.sqrt(P[:, :, 0] + P[:, :, 1]); idx = np.argmax(A >= 0.3 * A.max(1, keepdims=True), 1)
    PA, PB = P[np.arange(len(P)), idx, 0], P[np.arange(len(P)), idx, 1]
    return (PB - PA) / (PA + PB), PA, PB


def zone(dx):
    a = np.abs(dx); return np.where(a < 0.8, "near", np.where(a < 2.0, "mid", "far"))


def stats(m, r):
    k = np.isfinite(m) & np.isfinite(r); m, r = m[k], r[k]; e = m - r
    return dict(n=int(k.sum()), mean_offset=e.mean(), rmse=np.sqrt(np.mean(e ** 2)), corr=np.corrcoef(m, r)[0, 1],
                sign_agree=np.mean(np.sign(m) == np.sign(r)))


def rx_raw(c):
    return np.where(c > -88, (c - 2.3334 * 88) / 3.3334, c)   # inverse of fp_current stretch


TX, D, G = [], [], []
for run in ("B", "C2"):
    m = pd.read_csv(CODE / "out" / f"rf_txn_{run}_recal.csv"); m = m[m.ok == True].reset_index(drop=True)
    r = pd.read_csv(PKG / run / "RF_MEASUREMENTS.csv")
    assert (m.txn.values == r.txn.values).all() and np.nanmax(np.abs(m.s.values - r.s_meas.values)) == 0
    s_fp, P0, P1 = fp_obs(np.load(PKG / run / "H_full.npy"))
    s_fp, P0, P1 = s_fp[r.pose_id.values], P0[r.pose_id.values], P1[r.pose_id.values]
    pa, pb = 10 ** (r.full_B_TX0_db / 10), 10 ** (r.full_A_TX0_db / 10); s_wb = ((pa - pb) / (pa + pb)).values
    rtA, rtB = 10 * np.log10(P1), 10 * np.log10(P0)            # RT FP level mapped to measured A, B
    z = zone(r.x_map_m.values - AX)
    TX.append(pd.DataFrame(dict(run=run, txn=m.txn, x_map_m=r.x_map_m, yaw_deg=r.yaw_deg, zone=z, s_rt_fp=s_fp, s_rt_wb_tx0=s_wb,
                                s_CURRENT=m.s_CURRENT, s_PRIMARY=m.s_PRIMARY, s_SENS=m.s_SENS, fp_A_dbm=m.fp_A_dbm, fp_B_dbm=m.fp_B_dbm,
                                rt_fp_A_db=rtA, rt_fp_B_db=rtB)))
    # validation vs published pose-matched corr (all ok txns, measured s = CURRENT)
    for zn in ("all", "near", "mid", "far"):
        k = np.ones(len(m), bool) if zn == "all" else (z == zn)
        D.append(dict(level="validation_all_ok", run=run, zone=zn, quantity="s_meas (=CURRENT) vs s_rt first path", **stats(m.s.values[k], s_fp[k])))
    ok = m[["s_PRIMARY", "s_SENS"]].notna().all(1).values
    for zn in ("all", "near", "mid", "far"):
        sel = ok & ((z == zn) if zn != "all" else True)
        for cal in CAL:
            D.append(dict(level="drive_txn", run=run, zone=zn, quantity=f"s_{cal} vs s_rt first path", **stats(m[f"s_{cal}"].values[sel], s_fp[sel])))
        D.append(dict(level="drive_txn", run=run, zone=zn, quantity="s_rt wideband vs s_rt first path", **stats(s_wb[sel], s_fp[sel])))
        D.append(dict(level="drive_txn", run=run, zone=zn, quantity="port A FP level dBm (CURRENT) vs RT FP dB", **stats(m.fp_A_dbm.values[sel], rtA[sel])))
        D.append(dict(level="drive_txn", run=run, zone=zn, quantity="port B FP level dBm (CURRENT) vs RT FP dB", **stats(m.fp_B_dbm.values[sel], rtB[sel])))
        D.append(dict(level="drive_txn", run=run, zone=zn, quantity="FP A-B dB (CURRENT) vs RT FP A-B", **stats((m.fp_A_dbm - m.fp_B_dbm).values[sel], (rtA - rtB)[sel])))
    # diagnosis (as b_vs_c2_diagnosis.py; per-port correction approximated from txn-mean levels)
    okd = ok & m[["fp_A_dbm_uncorrected", "fp_B_dbm_uncorrected", "rx_A_dbm", "rx_B_dbm"]].notna().all(axis=1).values
    cor = {}
    for p in "AB":
        fu, rx = m[f"fp_{p}_dbm_uncorrected"].values, rx_raw(m[f"rx_{p}_dbm"].values)
        cp = np.full_like(fu, np.nan); cp[okd] = fp_recal(fu[okd], rx[okd], "PRIMARY"); cor[p] = (fp_current(fu) - fu, cp - fu)
    for zn in ("all", "near", "mid", "far"):
        k = okd & ((z == zn) if zn != "all" else True)
        dA_cur, dA_pri = (m.fp_A_dbm_uncorrected.values[k] + cor["A"][0][k]) - (m.fp_B_dbm_uncorrected.values[k] + cor["B"][0][k]), \
                         (m.fp_A_dbm_uncorrected.values[k] + cor["A"][1][k]) - (m.fp_B_dbm_uncorrected.values[k] + cor["B"][1][k])
        G.append(dict(run=run, zone=zn, n=int(k.sum()), fpu_A_mean=m.fp_A_dbm_uncorrected[k].mean(), fpu_B_mean=m.fp_B_dbm_uncorrected[k].mean(),
                      share_fpA_gt_m88=np.mean(m.fp_A_dbm_uncorrected.values[k] > -88), share_fpB_gt_m88=np.mean(m.fp_B_dbm_uncorrected.values[k] > -88),
                      corrA_CURRENT_db=cor["A"][0][k].mean(), corrA_PRIMARY_db=cor["A"][1][k].mean(), corrB_CURRENT_db=cor["B"][0][k].mean(), corrB_PRIMARY_db=cor["B"][1][k].mean(),
                      AminusB_meas_CURRENT_db=dA_cur.mean(), AminusB_meas_PRIMARY_db_approx=dA_pri.mean(), AminusB_rt_fp_db=(rtA - rtB)[k].mean(), AminusB_rt_wb_db=(r.full_B_TX0_db - r.full_A_TX0_db).values[k].mean(),
                      rt_fp_s_mean=s_fp[k].mean(), rt_fp_s_std=s_fp[k].std(), rt_wb_s_mean=s_wb[k].mean(), rt_wb_s_std=s_wb[k].std(),
                      s_CURRENT_mean=m.s_CURRENT[k].mean(), s_PRIMARY_mean=m.s_PRIMARY[k].mean(), s_SENS_mean=m.s_SENS[k].mean(),
                      corr_CURRENT_fp=np.corrcoef(m.s_CURRENT[k], s_fp[k])[0, 1], corr_PRIMARY_fp=np.corrcoef(m.s_PRIMARY[k], s_fp[k])[0, 1],
                      rmse_CURRENT_fp=np.sqrt(np.mean((m.s_CURRENT.values[k] - s_fp[k]) ** 2)), rmse_PRIMARY_fp=np.sqrt(np.mean((m.s_PRIMARY.values[k] - s_fp[k]) ** 2)),
                      corr_fpA_rtfp=np.corrcoef(m.fp_A_dbm[k], rtA[k])[0, 1], corr_fpB_rtfp=np.corrcoef(m.fp_B_dbm[k], rtB[k])[0, 1]))

pd.concat(TX).to_csv(OUT / "drive_txn_vs_rt_firstpath.csv", index=False)
S = pd.DataFrame(D); S.to_csv(OUT / "stats_vs_rt_firstpath.csv", index=False)
GG = pd.DataFrame(G); GG.to_csv(OUT / "b_vs_c2_diagnosis_firstpath.csv", index=False)
pd.set_option("display.width", 250)
print(S.round(4).to_string()); print(GG.round(3).T.to_string())
