"""X2: measured B / C2 drives through the RT verification code (run_route of swbc_ekf_rss_verify.py, 4-state SWB-C EKF).

run_route, hs, zidx and wrap are taken verbatim from swbc_ekf_rss_verify.py. Adaptations (data interface only):
  - the station table (c0, a, b, range bias) is the measured centre-line sweep (out/station_model.csv; range bias recomputed for h = 1.568 m);
  - R_ss / R_rr by zone are the measured LOSO values (out/zone_table.csv, M4);
  - injected packet noise is set to zero (the measurements carry their own noise);
  - an update is skipped when the measured value is missing or out of range (the RT code has no missing data);
  - dead reckoning is synthesised from the truth trajectory exactly as the RT code does (wheel 1 %, gyro bias N(0, 0.01 deg/s),
    ARW by condition). The measured gyro and wheel odometry are NOT used here.
Truth and time grid: out/exp_series_rs_median_abs_heading_err.csv (scan-to-map ICP pose per txn, from the route start R2).
usage: python x2_meas_in_rt_code.py <swbc_ekf_rss_verify.py> <meas out dir> <rf_txn dir> <route_start_times.csv> <out dir>
"""
import sys
from pathlib import Path
import numpy as np, pandas as pd

SIM, MO, TXN, STARTS, OUT = (Path(a) for a in sys.argv[1:6]); OUT.mkdir(parents=True, exist_ok=True)
t = SIM.read_text()
cut = lambda a, b: t[t.index(a): t.index(b)]
src_fn = cut("def zidx(dx):", "rows = []\nfor i, r in ST.iterrows():") + cut("def hs(x, psi):", "per_all, ex_all = [], []")
old = "        for u in ups:\n            Hr = np.zeros((S, 4))\n"
assert src_fn.count(old) == 1
src_fn = src_fn.replace(old, old + "            if not np.isfinite((R.r_fp if u == 'r' else R.s_fp).values[k]): continue\n")
(OUT / "run_route_source_used.py").write_text(src_fn)

XA, YA, REAR0, LAT0 = 5.3586, 0.0156, 2.0476936631970295, 0.00571432716697462
ST = pd.read_csv(MO / "station_model.csv").sort_values("dx").reset_index(drop=True)
H = 1.568; ST["rbias_h"] = ST.r_med - np.sqrt(ST.dx ** 2 + ST.dy ** 2 + H ** 2)
Z = pd.read_csv(MO / "zone_table.csv"); Z = Z[Z.model == "M4"]
G = dict(np=np, pd=pd, AX=XA - REAR0, AY=YA - LAT0, HZ=1.8, SIG_SP=0.0, SIG_RP=0.0, GATE=10.83, SEEDS=list(range(10, 30)),
         DXK=ST.dx.values, C0K=ST.c0.values, AK=ST.a.values, BK=ST.b.values, RBK=ST.rbias_h.values)
G["dC0"], G["dA"], G["dB"] = (np.gradient(v, G["DXK"]) for v in (G["C0K"], G["AK"], G["BK"]))
RSS, RRR = Z.R_ss.values, Z.R_rr.values; G["RSS_POOL"] = float(RSS.mean())
exec(src_fn, G); run_route = G["run_route"]
print("anchor (drive frame)", round(G["AX"], 4), round(G["AY"], 4), "| R_ss", RSS, "R_rr", RRR, "| range bias h=1.568:", ST.rbias_h.min().round(3), "..", ST.rbias_h.max().round(3))

E = pd.read_csv(MO / "exp_series_rs_median_abs_heading_err.csv"); E = E[E.init_err_deg == 0]
S0 = pd.read_csv(STARTS).set_index("run")
rows = []
for run in ["B", "C2"]:
    e = E[E.run == run].reset_index(drop=True); tm = e.t_s.values + S0.r2_mono[run]
    X = pd.read_csv(TXN / f"rf_txn_{run}.csv"); X["t"] = X.t_begin_mono_ns * 1e-9; X = X[X.ok == True].sort_values("t").reset_index(drop=True)
    j = np.searchsorted(X.t.values, tm); j = np.clip(j, 1, len(X) - 1); j = np.where(np.abs(X.t.values[j - 1] - tm) < np.abs(X.t.values[j] - tm), j - 1, j)
    gap = np.abs(X.t.values[j] - tm); m = X.iloc[j].reset_index(drop=True)
    print(run, "steps", len(e), "| txn match: max |dt|", gap.max().round(4), "s, unique", len(np.unique(j)), "| s finite", int(np.isfinite(m.s).sum()), "| legs", m.pair_leg.value_counts().to_dict())
    rng_all = m.range_direct_m.where((m.range_direct_m > 0.5) & (m.range_direct_m < 15))
    for leg_name, r_use in [("both legs", rng_all), ("leg A only", rng_all.where(m.pair_leg == "A"))]:
        R = pd.DataFrame(dict(sequence_index=np.arange(len(e)), x_m=e.x_m.values, y_m=e.y_m.values, yaw_deg=e.psi_true_deg.values, time_s=e.t_s.values,
                              z_m=1.8 - H, s_fp=m.s.where(gap < 0.05).values, r_fp=r_use.where(gap < 0.05).values))
        for cn, arw in {"B0": 0.015, "L2_GYRO_ARW": 0.060}.items():
            for arm in ["H0", "H1", "H2s", "H2"]:
                if leg_name != "both legs" and arm in ("H0", "H2s"): continue
                per, ex = run_route(R, arm, arw, RSS, RRR)
                rows.append(dict(run=run, range_legs=leg_name, cond=cn, arm=arm, duration_s=e.t_s.iloc[-1], n=len(R), head_rmse_deg=per.head_rmse.median(), xy_rmse_cm=100 * per.xy_rmse.median(),
                                 nees3=per.nees3.median(), mirror_seeds=int(per.mirror.sum()), nis_s_near=ex["nis_s_near"], nis_s_mid=ex["nis_s_mid"], nis_s_far=ex["nis_s_far"],
                                 nis_r_near=ex["nis_r_near"], nis_r_mid=ex["nis_r_mid"], nis_r_far=ex["nis_r_far"]))
                print(run, leg_name, cn, arm, "%.2f deg %.1f cm mirror %d" % (rows[-1]["head_rmse_deg"], rows[-1]["xy_rmse_cm"], rows[-1]["mirror_seeds"]), flush=True)
pd.DataFrame(rows).round(4).to_csv(OUT / "x2_meas_in_rt_code_summary.csv", index=False)
