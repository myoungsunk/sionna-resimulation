"""Fact-check §4 inclusion fraction: share of valid polarization probes in the C6 evaluation windows whose
uncorrected RX power lies inside the bench-observed range [rx_min, rx_max] (from bench_summary.json)."""
import json, sys, numpy as np, pandas as pd
R = "/home/user/sionna-resimulation/research/"; OUT = sys.argv[1]
b = json.load(open(OUT + "/bench/bench_summary.json")); lo, hi = b["rx_raw_min"], b["rx_raw_max"]
res = {"bench_range": [lo, hi]}
def inside(v): v = np.asarray(v, float); v = v[np.isfinite(v)]; return int(((v >= lo) & (v <= hi)).sum()), int(v.size), float(v.min()), float(v.max())
def frac(t): return dict(inside=t[0], n=t[1], pct=round(100 * t[0] / t[1], 3), min=round(t[2], 3), max=round(t[3], 3))
def win_txn(key, csv):
    z = np.load(R + f"awpl_c6_range_error_20261217/inputs/{key}.npz"); X, txn, w = z["X"], z["txn"], z["win"]
    m = (X[:, 0] >= w[0]) & (X[:, 0] <= w[1]) & np.isfinite(X[:, 1])
    D = pd.read_csv(csv).set_index("txn"); return D.loc[txn[m]], int(m.sum())
# Loop: port-averaged only
L, nL = win_txn("Loop", R + "cir_ekf_v5_v6_20261215/work/r30/r30_b_loop3__extract-2/rf_txn_r30_b_loop3_v5.csv")
vals = np.r_[L.rx_A_dbm.values, L.rx_B_dbm.values]
wts = np.r_[L.n_A.values, L.n_B.values]
ok = np.isfinite(vals); ins = (vals >= lo) & (vals <= hi)
res["Loop"] = {"n_txn_valid_in_window": nL, "port_avg_units": frac(inside(vals)),
               "port_avg_weighted_by_n_probes": dict(inside=int(wts[ok & ins].sum()), n=int(wts[ok].sum()), pct=round(100 * wts[ok & ins].sum() / wts[ok].sum(), 3))}
# Zigzag: per-probe from C2_diag + port-averaged from rf_txn_C2_recal.csv
Z, nZ = win_txn("Zigzag", R + "awpl_rxlevel_recal_mw_20261213/out/rf_txn_C2_recal.csv")
d = np.load(R + "cir_ekf_b_c2_20261215/work/diag/full/C2_diag.npz")
sel = np.isin(d["txn"], Z.index.values)
rx = d["rx_dbm_uncorrected"][sel]; hc = d["has_cir"][sel]; ctrl = d["ctrl"][sel]
vz = np.r_[Z.rx_A_dbm.values, Z.rx_B_dbm.values]; wz = np.r_[Z.n_A.values, Z.n_B.values]; okz = np.isfinite(vz); inz = (vz >= lo) & (vz <= hi)
# consistency: ctrl==1 probe count vs n_A
nA_diag = pd.Series((ctrl == 1).sum(1), index=d["txn"][sel]); nB_diag = pd.Series((ctrl == 0).sum(1), index=d["txn"][sel])
res["Zigzag"] = {"n_txn_valid_in_window": nZ, "n_txn_found_in_diag": int(sel.sum()),
                 "per_probe_all_finite": frac(inside(rx[np.isfinite(rx)])), "per_probe_has_cir": frac(inside(rx[hc & np.isfinite(rx)])),
                 "port_avg_units": frac(inside(vz)),
                 "port_avg_weighted_by_n_probes": dict(inside=int(wz[okz & inz].sum()), n=int(wz[okz].sum()), pct=round(100 * wz[okz & inz].sum() / wz[okz].sum(), 3)),
                 "ctrl1_count_equals_n_A": bool((nA_diag.values == Z.loc[nA_diag.index].n_A.values).all()),
                 "ctrl0_count_equals_n_B": bool((nB_diag.values == Z.loc[nB_diag.index].n_B.values).all())}
# Zigzag per-probe rx mean by ctrl reproduces rx_A_dbm / rx_B_dbm?
rxA = np.array([np.mean(r[c == 1]) for r, c in zip(rx, ctrl)]); rxB = np.array([np.mean(r[c == 0]) for r, c in zip(rx, ctrl)])
res["Zigzag"]["max|mean(rx ctrl=1)-rx_A_dbm|"] = float(np.nanmax(np.abs(rxA - Z.loc[d["txn"][sel]].rx_A_dbm.values)))
res["Zigzag"]["max|mean(rx ctrl=0)-rx_B_dbm|"] = float(np.nanmax(np.abs(rxB - Z.loc[d["txn"][sel]].rx_B_dbm.values)))
json.dump(res, open(OUT + "/rx_inclusion.json", "w"), indent=1); print(json.dumps(res, indent=1))
