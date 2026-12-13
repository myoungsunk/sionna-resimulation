"""Summaries of trace_b.py outputs (B, R2, H2, M5): heading error by 60-s window and by zone, s-update heading corrections.
usage: python -I summarize_trace.py <dir with cur.pkl pri.pkl pri_fix.pkl v3.pkl>
  cur     CURRENT, kappa 7.309          pri  PRIMARY, rule kappa 9.1353
  pri_fix PRIMARY, kappa 7.309          v3   V3 (bench P0-P6 refit) as PRIMARY, rule kappa 9.1077
writes trace_windows60.csv, trace_zone.csv here.
Definitions (all in degrees; every statistic is taken per seed first, then the median over the 20 seeds):
  rms_*      RMS of heading error inside the window
  signed_*   median of the signed heading error (estimate - truth) inside the window
  ds_corr_*  sum of the heading corrections applied by accepted s updates inside the window (K_psi * innovation)
  zone       |x_truth - AXd| < 0.8 near, < 2 mid, else far, at each filter output time"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SRC = Path(sys.argv[1]); HERE = Path(__file__).resolve().parent
TAGS = ("cur", "pri", "pri_fix", "v3")
D = {k: pd.read_pickle(SRC / f"{k}.pkl") for k in TAGS}
AXd = D["cur"]["AXd"]; T = D["cur"]["truth"]


def zone(x):
    d = np.abs(x - AXd)
    return np.where(d < 0.8, "near", np.where(d < 2.0, "mid", "far"))


def per_update(d):
    L = [r for r in d["log"] if r["q"] == "s"]
    t = np.array([r["t"] for r in L]) - d["t0"]
    dp = np.rad2deg(np.array([r["dpsi"] for r in L]))
    return t, dp


rows = []
t_ref = D["cur"]["t"] - D["cur"]["t0"]
zt = zone(np.interp(D["cur"]["t"], T.t, T.x))
nwin = int(np.ceil(t_ref.max() / 60))
for w in range(nwin):
    m = (t_ref >= 60 * w) & (t_ref < 60 * (w + 1))
    z, c = np.unique(zt[m], return_counts=True)
    r = dict(win=w, t_rel_s=60 * w, zone_mix="/".join(f"{a}{100 * b / c.sum():.0f}%" for a, b in zip(z, c)))
    for k, d in D.items():
        t = d["t"] - d["t0"]; e = np.asarray(d["eh"]); mm = (t >= 60 * w) & (t < 60 * (w + 1))
        r[f"rms_{k}"] = np.median(np.sqrt(np.mean(e[mm] ** 2, 0)))
        r[f"signed_{k}"] = np.median(np.median(e[mm], 0))
        tu, dp = per_update(d); mu = (tu >= 60 * w) & (tu < 60 * (w + 1))
        r[f"ds_corr_{k}"] = np.median(dp[mu].sum(0))
    rows.append(r)
W = pd.DataFrame(rows); W.to_csv(HERE / "trace_windows60.csv", index=False)

rows = []
for k, d in D.items():
    e = np.asarray(d["eh"]); z = zone(np.interp(d["t"], T.t, T.x))
    for zz in ("near", "mid", "far"):
        m = z == zz
        rows.append(dict(cal=k, zone=zz, time_share=m.mean(), mean_e2=np.median(np.mean(e[m] ** 2, 0)), signed=np.median(np.median(e[m], 0))))
    rows.append(dict(cal=k, zone="all", time_share=1.0, mean_e2=np.median(np.mean(e ** 2, 0)), signed=np.median(np.median(e, 0)),
                     head_rmse_median=float(np.median(d["per"].head_rmse)), nis_s=d["ex"]["nis_s"], rej_s=d["ex"]["rej_s"]))
Z = pd.DataFrame(rows); Z.to_csv(HERE / "trace_zone.csv", index=False)
pd.set_option("display.width", 250)
print(W.round(2).to_string(index=False)); print(Z.round(3).to_string(index=False))
