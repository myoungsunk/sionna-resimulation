import json, numpy as np, pandas as pd
R = "/home/user/sionna-resimulation/research/"; b = json.load(open("out/bench/bench_summary.json")); lo, hi = b["rx_raw_min"], b["rx_raw_max"]
c = np.load(R + "awpl_c6_range_error_20261217/inputs/Zigzag.npz"); X, txn, w = c["X"], c["txn"], c["win"]
T = txn[(X[:, 0] >= w[0]) & (X[:, 0] <= w[1]) & np.isfinite(X[:, 1])]
d = np.load(R + "cir_ekf_b_c2_20261215/work/diag/full/C2_diag.npz"); s = np.isin(d["txn"], T)
rx, ct = d["rx_dbm_uncorrected"][s], d["ctrl"][s]
v = np.r_[[r[k == 1].mean() for r, k in zip(rx, ct)], [r[k == 0].mean() for r, k in zip(rx, ct)]]
out = {"zig_port_avg_uncorrected_pct": round(100 * ((v >= lo) & (v <= hi)).mean(), 3), "n_units": int(v.size)}
json.dump(out, open("out/zig_portavg.json", "w")); print(out)
