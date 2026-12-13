"""Why does recalibration move B (not C2) away from RT? Per run x zone: signal levels, port imbalance,
share of transactions in the CURRENT stretch region (raw FP > -88 dBm), and the approximate per-port FP correction
(CURRENT vs PRIMARY applied to the transaction-mean raw FP and RX level; the real pipeline corrects per reception).
rx_A/B_dbm in the export are chip-corrected levels, so the raw level is recovered by inverting the CURRENT stretch.
usage: python -I b_vs_c2_diagnosis.py <recal mw code dir> <out dir>   (reads drive_txn_vs_rt.csv from <out dir>)"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

CODE, OUT = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(CODE))
from recal import fp_current, fp_recal   # noqa: E402


def rx_raw(c):
    return np.where(c > -88, (c - 2.3334 * 88) / 3.3334, c)   # inverse of fp_current


T = pd.read_csv(OUT / "drive_txn_vs_rt.csv")
rows = []
for run in ("B", "C2"):
    m = pd.read_csv(CODE / "out" / f"rf_txn_{run}_recal.csv"); m = m[m.ok == True].reset_index(drop=True)
    t = T[T.run == run].reset_index(drop=True); assert (t.txn.values == m.txn.values).all()
    ok = m[["s_PRIMARY", "s_SENS", "fp_A_dbm_uncorrected", "fp_B_dbm_uncorrected", "rx_A_dbm", "rx_B_dbm"]].notna().all(axis=1).values
    corr = {}
    for p in "AB":
        fu, rx = m[f"fp_{p}_dbm_uncorrected"].values, rx_raw(m[f"rx_{p}_dbm"].values)
        cc = fp_current(fu); cp = np.full_like(fu, np.nan); cp[ok] = fp_recal(fu[ok], rx[ok], "PRIMARY")
        corr[p] = (cc - fu, cp - fu)
    for zn in ("all", "near", "mid", "far"):
        k = ok & ((t.zone.values == zn) if zn != "all" else True)
        e_cur, e_pri = m.s_CURRENT.values[k] - t.s_rt_wb_tx0.values[k], m.s_PRIMARY.values[k] - t.s_rt_wb_tx0.values[k]
        rows.append(dict(run=run, zone=zn, n=int(k.sum()),
                         rx_A_mean=m.rx_A_dbm[k].mean(), rx_B_mean=m.rx_B_dbm[k].mean(),
                         rxraw_A_mean=rx_raw(m.rx_A_dbm.values[k]).mean(), rxraw_B_mean=rx_raw(m.rx_B_dbm.values[k]).mean(),
                         fpu_A_mean=m.fp_A_dbm_uncorrected[k].mean(), fpu_B_mean=m.fp_B_dbm_uncorrected[k].mean(),
                         share_fpA_gt_m88=np.mean(m.fp_A_dbm_uncorrected.values[k] > -88), share_fpB_gt_m88=np.mean(m.fp_B_dbm_uncorrected.values[k] > -88),
                         corrA_CURRENT_db=corr["A"][0][k].mean(), corrA_PRIMARY_db=corr["A"][1][k].mean(),
                         corrB_CURRENT_db=corr["B"][0][k].mean(), corrB_PRIMARY_db=corr["B"][1][k].mean(),
                         rt_s_mean=t.s_rt_wb_tx0[k].mean(), rt_s_std=t.s_rt_wb_tx0[k].std(),
                         s_CURRENT_mean=m.s_CURRENT[k].mean(), s_PRIMARY_mean=m.s_PRIMARY[k].mean(),
                         corr_CURRENT=np.corrcoef(m.s_CURRENT[k], t.s_rt_wb_tx0[k])[0, 1], corr_PRIMARY=np.corrcoef(m.s_PRIMARY[k], t.s_rt_wb_tx0[k])[0, 1],
                         rmse_CURRENT=np.sqrt(np.mean(e_cur ** 2)), rmse_PRIMARY=np.sqrt(np.mean(e_pri ** 2)),
                         corr_rxA_rt=np.corrcoef(m.rx_A_dbm[k], t.rt_A_db[k])[0, 1], corr_rxB_rt=np.corrcoef(m.rx_B_dbm[k], t.rt_B_db[k])[0, 1]))
D = pd.DataFrame(rows); D.to_csv(OUT / "b_vs_c2_diagnosis.csv", index=False)
print(D.round(3).T.to_string())
