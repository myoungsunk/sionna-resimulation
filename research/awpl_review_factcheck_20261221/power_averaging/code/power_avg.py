"""Section 5 check: per-transaction s with port means in mW (drive_recal.mw_s) vs dBm (station_recal.s_from_ports).
Inputs: per-probe uncorrected FP/RX.
 Loop  : ../ports_compression/out/loop_window_probes.csv (parsed from raw R30 tag_raw.rfb5, C6 Loop window, valid s)
 Zigzag: cir_ekf_b_c2_20261215/work/diag/full/C2_diag.npz (ctrl 1 = A, ctrl 0 = B)
PRIMARY correction = awpl_rxlevel_recal_mw_20261213/recal.py fp_recal."""
import json, math, sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parents[1]; R = HERE.parents[1]
sys.path.insert(0, str(R / "awpl_rxlevel_recal_mw_20261213"))
from recal import fp_recal

def s_mw(a, b):       # drive_recal.mw_s
    pa = np.mean(10 ** (np.asarray(a) / 10)); pb = np.mean(10 ** (np.asarray(b) / 10))
    return round((pa - pb) / (pa + pb), 5)
def s_db(a, b):       # station_recal.s_from_ports (round 4 per reception, dBm mean, tanh)
    ma = np.mean([round(float(v), 4) for v in a]); mb = np.mean([round(float(v), 4) for v in b])
    return math.tanh((ma - mb) * math.log(10) / 20)

def c6(run):
    c = np.load(R / f"awpl_c6_range_error_20261217/inputs/{run}.npz"); X, t, w = c["X"], c["txn"], c["win"]
    m = (X[:, 0] >= w[0]) & (X[:, 0] <= w[1]) & np.isfinite(X[:, 1])
    return pd.Series(X[m, 1], index=t[m].astype(int))

def probes_loop():
    P = pd.read_csv(HERE.parent / "ports_compression/out/loop_window_probes.csv")
    return [(int(t), g[g.port == "A"], g[g.port == "B"]) for t, g in P.groupby("txn")]

def probes_zig(T):
    d = np.load(R / "cir_ekf_b_c2_20261215/work/diag/full/C2_diag.npz")
    out = []
    for i in np.where(np.isin(d["txn"], T.index))[0]:
        c, fp, rx = d["ctrl"][i], d["fp_dbm_uncorrected"][i], d["rx_dbm_uncorrected"][i]
        ok = np.isfinite(fp) & np.isfinite(rx)
        mk = lambda k: pd.DataFrame(dict(fp_unc=fp[ok & (c == k)], rx_unc=rx[ok & (c == k)]))
        out.append((int(d["txn"][i]), mk(1), mk(0)))
    return out

res, rows = {}, []
for run in ("Loop", "Zigzag"):
    T = c6(run)
    items = probes_loop() if run == "Loop" else probes_zig(T)
    for txn, A, B in items:
        if txn not in T.index or len(A) == 0 or len(B) == 0: continue
        fa = fp_recal(A.fp_unc.values, A.rx_unc.values, "PRIMARY"); fb = fp_recal(B.fp_unc.values, B.rx_unc.values, "PRIMARY")
        m, db = s_mw(fa, fb), s_db(fa, fb)
        rows.append(dict(run=run, txn=txn, nA=len(fa), nB=len(fb), s_c6=T[txn], s_mw=m, s_dbm=db, ds=db - m,
                         A_dbm=" ".join(f"{v:.3f}" for v in fa), B_dbm=" ".join(f"{v:.3f}" for v in fb),
                         spread_repeat_db=float(np.ptp(fa) if len(fa) > 1 else np.ptp(fb))))
D = pd.DataFrame(rows); D.to_csv(HERE / "out/txn_s_mw_vs_dbm.csv", index=False)
for run, g in D.groupby("run"):
    a = g.ds.abs()
    res[run] = dict(n_txn=len(g), n_txn_c6_window=int(len(c6(run))),
                    max_abs_s_mw_minus_c6=float((g.s_mw - g.s_c6).abs().max()),
                    median=round(a.median(), 5), p95=round(a.quantile(.95), 5), rms=round(float(np.sqrt((a ** 2).mean())), 5),
                    max=round(a.max(), 5), txn_at_max=int(g.txn[a.idxmax()]), n_gt_0p1=int((a > .1).sum()),
                    repeat_spread_db_p95=round(g.spread_repeat_db.quantile(.95), 2), n_repeat_spread_gt_10db=int((g.spread_repeat_db > 10).sum()))
res["Loop_4022"] = D[(D.run == "Loop") & (D.txn == 4022)].drop(columns="run").to_dict("records")
json.dump(res, open(HERE / "out/power_avg_summary.json", "w"), indent=1, default=float); print(json.dumps(res, indent=1, default=float))
