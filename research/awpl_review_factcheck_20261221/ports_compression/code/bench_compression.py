"""Fact-check §4: bench absorber sets in3/in4/in5 (RF_LP_SELECTED_7_DATASETS_20261002 selections 3,4,5).
Probe filter copied from research/cir_ekf_b_c2_20261215/work/diag/calibration/fit_bench_curves.py.
Correction = PRIMARY fp_recal from research/awpl_rxlevel_recal_mw_20261213/recal.py (re-implemented verbatim)."""
import glob, os, re, sys, json
import numpy as np, pandas as pd
ROOT = sys.argv[1].rstrip("/") + "/"; OUT = sys.argv[2]; os.makedirs(OUT, exist_ok=True)
PRIMARY = (-79.678, 7.989, -84.693, 5.927, 2.697, 0.05, 0.05)
GRID = np.linspace(-140.0, 20.0, 16001)
def fwd(x, x0, w, s): return x - (1 - s) * w * np.logaddexp(0, (x - x0) / w)
def fp_recal(fp, rx):
    x0r, wr, x0f, wf, k, sr, sf = PRIMARY
    x = np.interp(rx, fwd(GRID, x0r, wr, sr), GRID); u = x - k
    return fp + (u - fwd(u, x0f, wf, sf))
rec = []; ctrl_rows = []
for ds in ["in3", "in4", "in5"]:
    for f in sorted(glob.glob(ROOT + ds + "/**/rx_records.csv", recursive=True)):
        sess = os.path.basename(os.path.dirname(f)); m = re.search(r"_P(\d)", sess)
        if not m: continue
        d0 = pd.read_csv(f, encoding="utf-8-sig")
        for (t, c), n in d0.groupby(["type", "ctrl"]).size().items(): ctrl_rows.append(dict(ds=ds, session=sess, type=t, ctrl=c, n=n))
        d = d0[(d0.cir_bytes == 3968) & (d0.cir_crc_ok == True)]; k = np.floor(d.fp_index)
        d = d[(k >= 320) & (k <= 960) & d.type.isin(["A1", "A2", "B"])]
        fp_raw = 10 * np.log10((d.f1**2 + d.f2**2 + d.f3**2) / d.rxpacc**2) - 113.77
        rx_raw = 10 * np.log10(d.cir_pwr * 2**17 / d.rxpacc**2) - 113.77
        rec.append(pd.DataFrame(dict(ds=ds, session=sess, P=int(m.group(1)), port=np.where(d.type == "B", "B", "A"),
            fp_raw=fp_raw.values, rx_raw=rx_raw.values, fp_unc_col=d.fp_dbm_uncorrected.values, rx_unc_col=d.rx_dbm_uncorrected.values, ctrl=d.ctrl.values)))
T = pd.concat(rec, ignore_index=True)
T["fp_cor"] = fp_recal(T.fp_raw.values, T.rx_raw.values)
res = {"n_sessions": int(T.session.nunique()), "n_sessions_by_ds": T.groupby("ds").session.nunique().to_dict(),
       "n_probes": int(len(T)), "n_probes_by_ds": T.groupby("ds").size().to_dict(),
       "max_abs(fp_raw-fp_dbm_uncorrected)": float(np.nanmax(np.abs(T.fp_raw - T.fp_unc_col))),
       "max_abs(rx_raw-rx_dbm_uncorrected)": float(np.nanmax(np.abs(T.rx_raw - T.rx_unc_col))),
       "rx_raw_min": float(T.rx_raw.min()), "rx_raw_max": float(T.rx_raw.max()),
       "rx_raw_min_by_ds": T.groupby("ds").rx_raw.min().round(3).to_dict(), "rx_raw_max_by_ds": T.groupby("ds").rx_raw.max().round(3).to_dict()}
# sanity: reproduce bench_medians.csv
M = T.groupby(["ds", "P", "port"])[["fp_raw", "rx_raw"]].median().unstack("port").groupby("P").median()
M.round(3).to_csv(OUT + "/bench_medians_repro.csv")
ref = pd.read_csv(sys.argv[3], header=[0, 1], index_col=0, skiprows=[2]); ref.index = ref.index.astype(int)
res["bench_medians_repro_maxdiff"] = float(np.nanmax(np.abs(M.round(3).values - ref.values.astype(float))))
# claim metric: per (ds,P) median_A - median_B, range across P
rows = []
for col in ["fp_raw", "fp_cor", "rx_raw"]:
    G = T.groupby(["ds", "P", "port"])[col].median().unstack("port"); G["D"] = G.A - G.B
    for ds, g in G.groupby(level=0):
        rows.append(dict(metric=col, grouping="per_TX_step(P pooled sessions)", ds=ds, nP=len(g), Dmin=g.D.min(), Dmax=g.D.max(), range=g.D.max() - g.D.min()))
    Gs = T.groupby(["ds", "session", "port"])[col].median().unstack("port"); Gs["D"] = Gs.A - Gs.B
    for ds, g in Gs.groupby(level=0):
        rows.append(dict(metric=col, grouping="per_session", ds=ds, nP=len(g), Dmin=g.D.min(), Dmax=g.D.max(), range=g.D.max() - g.D.min()))
R = pd.DataFrame(rows)
piv = R[R.metric.isin(["fp_raw", "fp_cor"])].pivot_table(index=["grouping", "ds"], columns="metric", values="range")
piv["shrink_pct"] = 100 * (1 - piv.fp_cor / piv.fp_raw)
R.round(4).to_csv(OUT + "/interport_range.csv", index=False); piv.round(4).to_csv(OUT + "/interport_range_shrink.csv")
pd.DataFrame(ctrl_rows).to_csv(OUT + "/bench_ctrl_by_type.csv", index=False)
res["ctrl_by_type_filtered"] = {f"{t}": T.assign(t=np.where(T.port=="A","A","B")).query("port==@t").ctrl.value_counts().to_dict() for t in ["A", "B"]}
json.dump(res, open(OUT + "/bench_summary.json", "w"), indent=1, default=str)
print(json.dumps(res, indent=1, default=str)); print(piv.round(3).to_string())
