"""Inclusion fraction if the bench range excludes the in3 P8 session (lower bound -95.40 dBm)."""
import json, numpy as np, pandas as pd
R = "/home/user/sionna-resimulation/research/"; lo = json.load(open("out/bench/in3_noP8.json"))["rx_min_noP8"]; hi = json.load(open("out/bench/bench_summary.json"))["rx_raw_max"]
L = pd.read_csv("out/loop_window_probes.csv").rx_unc.astype(float).dropna()
c = np.load(R + "awpl_c6_range_error_20261217/inputs/Zigzag.npz"); X, t, w = c["X"], c["txn"], c["win"]
T = t[(X[:, 0] >= w[0]) & (X[:, 0] <= w[1]) & np.isfinite(X[:, 1])]
d = np.load(R + "cir_ekf_b_c2_20261215/work/diag/full/C2_diag.npz"); z = d["rx_dbm_uncorrected"][np.isin(d["txn"], T)].ravel(); z = z[np.isfinite(z)]
out = {"lo": lo, "hi": hi, "Loop_pct": round(100*((L>=lo)&(L<=hi)).mean(),3), "Zigzag_pct": round(100*((z>=lo)&(z<=hi)).mean(),3)}
json.dump(out, open("out/inclusion_noP8.json","w")); print(out)
