"""Export the Table I box-start EKF runs (M4, DYF off, S26, PRIMARY, seeds 10-29, H0/H1/H2) to CSV.
usage: python -I export_ts.py <dir with rvbox_b_loop3_rf.pkl, rvbox_C2.pkl> <out dir>
Coordinates: anchor frame, dx = x_drive - AXd, dy = y_drive - AYd (same as fig04a). Errors are estimate - truth."""
import sys, pickle, numpy as np, pandas as pd
from pathlib import Path
IN, OUT = Path(sys.argv[1]), Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
SEEDS = np.arange(10, 30); NAME = {"b_loop3_rf": "Loop", "C2": "Zigzag"}
TABLE1 = {("Loop", "H0"): 12.67, ("Loop", "H1"): 112.3, ("Loop", "H2"): 5.26, ("Zigzag", "H0"): 6.51, ("Zigzag", "H1"): 5.59, ("Zigzag", "H2"): 2.06}
wrapd = lambda a: (a + 180.0) % 360.0 - 180.0
rows, pick = [], {}
for run, name in NAME.items():
    d = pickle.load(open(IN / f"rvbox_{run}.pkl", "rb")); AX, AY = d["AXd"], d["AYd"]; A = d["arms"]
    h2 = A["H2"]["head"]; med = float(np.median(h2)); i = int(np.argmin(np.abs(h2 - med))); seed = int(SEEDS[i]); pick[name] = (seed, med, float(h2[i]))
    for arm in ("H0", "H1", "H2"):
        v = A[arm]
        for j, s in enumerate(SEEDS):
            rows.append(dict(route=name, run=run, arm=arm, seed=int(s), head_rmse_deg=round(float(v["head"][j]), 3), xy_rmse_cm=round(float(v["xy"][j]), 2), ts_seed=int(s == seed)))
    v0 = A["H0"]; t0 = v0["t"][0]
    for a in ("H1", "H2"): assert np.array_equal(A[a]["t"], v0["t"])
    T = pd.DataFrame(dict(t_s=np.round(v0["t"] - t0, 4), dx_gt_m=v0["x"] - AX, dy_gt_m=v0["y"] - AY, yaw_gt_deg=wrapd(np.rad2deg(v0["yaw"]))))
    for arm in ("H0", "H1", "H2"):
        v = A[arm]; ex, ey, eh = v["ex"][:, i], v["ey"][:, i], np.rad2deg(v["eh"][:, i])
        T[f"{arm}_dx_est_m"] = T.dx_gt_m + ex; T[f"{arm}_dy_est_m"] = T.dy_gt_m + ey; T[f"{arm}_yaw_est_deg"] = wrapd(T.yaw_gt_deg + eh)
        T[f"{arm}_herr_deg"] = eh; T[f"{arm}_exy_m"] = np.hypot(ex, ey)
    T.round(5).to_csv(OUT / f"ekf_timeseries_{name}.csv", index=False)
    # all seeds, long format, errors only (truth is in the median-seed file at the same t_s)
    L = []
    for arm in ("H0", "H1", "H2"):
        v = A[arm]
        for j, s in enumerate(SEEDS):
            L.append(pd.DataFrame(dict(arm=arm, seed=int(s), t_s=np.round(v["t"] - t0, 4), ex_m=v["ex"][:, j], ey_m=v["ey"][:, j], herr_deg=np.rad2deg(v["eh"][:, j]))))
    pd.concat(L).round(5).to_csv(OUT / f"ekf_timeseries_{name}_allseeds.csv.gz", index=False, compression="gzip")
R = pd.DataFrame(rows); R.to_csv(OUT / "rmse_per_seed.csv", index=False)
M = R.groupby(["route", "arm"]).agg(head_rmse_med_deg=("head_rmse_deg", "median"), xy_rmse_med_cm=("xy_rmse_cm", "median")).reset_index()
M["table1_head_deg"] = [TABLE1[(r, a)] for r, a in zip(M.route, M.arm)]
M["ts_seed"] = [pick[r][0] for r in M.route]
M["ts_seed_head_rmse_deg"] = [float(R[(R.route == r) & (R.arm == a) & (R.seed == pick[r][0])].head_rmse_deg.iloc[0]) for r, a in zip(M.route, M.arm)]
M["ts_seed_xy_rmse_cm"] = [float(R[(R.route == r) & (R.arm == a) & (R.seed == pick[r][0])].xy_rmse_cm.iloc[0]) for r, a in zip(M.route, M.arm)]
M.round(3).to_csv(OUT / "rmse_check.csv", index=False); print(M.round(2).to_string(index=False)); print(pick)
