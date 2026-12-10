"""Run: python run_zupt_compare.py <F6_RF_PACKAGE_20261210 folder> [out_dir]"""
import sys, numpy as np, pandas as pd
from pathlib import Path
import zupt_compare_lib as Z
PK = sys.argv[1]; OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("."); OUT.mkdir(parents=True, exist_ok=True)
OBS = Z.load(PK); M = Z.Model(OBS)
CONDS = {"I3": dict(psi0=3), "I5": dict(psi0=5), "I10": dict(psi0=10),
         "RW1": dict(psi0=3, rw=1.4e-5), "RW2": dict(psi0=3, rw=1e-4), "RW3": dict(psi0=3, rw=1e-3),
         "SLIP": dict(psi0=3, slip=True), "SF1": dict(psi0=3, sf=0.01), "ALL": dict(psi0=10, rw=1e-4, slip=True, sf=0.01)}
ARMS = {"H0": (0, 0, False, 0), "H0+Z": (0, 0, True, 0), "H1+Z": (1, 0, True, 0), "H2": (1, 1, False, 0), "H2+Z": (1, 1, True, 0),
        "H0+Zp": (0, 0, True, 120), "H1+Zp": (1, 0, True, 120)}
AGG = dict(head_deg=("head_rmse", "median"), head_late_deg=("head_rmse_late", "median"), xy_cm=("xy_rmse", lambda v: 100 * np.median(v)),
           xy_late_cm=("xy_rmse_late", lambda v: 100 * np.median(v)), mirror_seeds=("mirror", "sum"))
rows = []
for cn, kw in CONDS.items():
    for rt in Z.ROUTES:
        for an, (ur, us, zp, zT) in ARMS.items():
            if zT and not kw.get("rw"): continue
            p = Z.run_route(M, OBS[rt], ur, us, zupt=zp, zupt_T=zT, pseed=0, **kw); p["cond"], p["route"], p["arm"] = cn, rt, an; rows.append(p)
PS = pd.concat(rows); PS.to_csv(OUT / "ZUPT_COMPARE_PERSEED.csv", index=False)
PS.groupby(["cond", "route", "arm"]).agg(**AGG).reset_index().round(3).to_csv(OUT / "ZUPT_COMPARE_SUMMARY.csv", index=False)

# Sensitivity: +Z arms with a process-noise floor on b_g, so the filter may re-estimate the bias after the ideal ZUPT.
rows = []
for cn in ["I3", "SF1", "ALL"]:
    for qf in [1e-4, 1e-3]:
        for rt in Z.ROUTES:
            for an, (ur, us) in {"H0+Z": (0, 0), "H1+Z": (1, 0), "H2+Z": (1, 1)}.items():
                p = Z.run_route(M, OBS[rt], ur, us, zupt=True, pseed=0, qbb_floor=qf, **CONDS[cn])
                p["cond"], p["route"], p["arm"], p["qbb_floor"] = cn, rt, an, "%g" % qf; rows.append(p)
QS = pd.concat(rows).groupby(["cond", "qbb_floor", "arm", "route"]).agg(**AGG).reset_index()
QS.groupby(["cond", "qbb_floor", "arm"]).agg(head_deg=("head_deg", "mean"), head_late_deg=("head_late_deg", "mean"), head_deg_worst_route=("head_deg", "max"),
    xy_cm=("xy_cm", "mean"), mirror_seeds=("mirror_seeds", "sum")).reset_index().round(3).to_csv(OUT / "ZUPT_QBB_SENSITIVITY.csv", index=False)

# Per-packet heading bound (deg), each method at its best orientation unless noted. pos10cm: 0.10 m position error mapped to heading.
h = 1.8 - float(OBS["B"].z_m.median()); ST = M.ST; SIGP = 0.10; rows = []
psa = np.unwrap(np.arctan2(ST.b.values, ST.a.values)) / 2; dpsa = np.abs(np.gradient(psa, ST.dx.values))   # |d(alignment heading)/dx|, rad/m
for rho in [0.0, 0.3, 0.5, 0.8, 1.2, 2.0, 3.0, 5.0]:
    th = np.arctan2(rho, h); z = int(Z.zidx(np.array([rho]))[0]); sth = np.sin(th) if rho > 0 else np.nan
    eta = float(np.mean([np.interp(rho, ST.dx, ST.eta), np.interp(-rho, ST.dx, ST.eta)]))
    lp = np.sqrt(M.RSS[z]) / (2 * eta); lpp = SIGP * float(np.mean([np.interp(rho, ST.dx, dpsa), np.interp(-rho, ST.dx, dpsa)]))
    cpl = SIGP / rho if rho > 0 else np.inf
    r = dict(rho_m=rho, theta_deg=np.rad2deg(th), dualLP=np.rad2deg(lp), dualLP_delta22p5=np.rad2deg(lp * np.sqrt(2)), dualLP_pos10cm=np.rad2deg(np.hypot(lp, lpp)))
    for L in [0.16, 0.30]: r["twoTag_L%.2f" % L] = np.rad2deg(np.sqrt(2) * Z.SIG_RP / (L * sth)) if rho > 0 else np.inf
    for sa in [2.4, 5.0]:
        r["tagPDoA_AoA%.1f" % sa] = sa / sth if rho > 0 else np.inf
        r["tagPDoA_AoA%.1f_pos10cm" % sa] = np.rad2deg(np.hypot(np.deg2rad(sa) / sth, cpl)) if rho > 0 else np.inf
    rows.append(r)
pd.DataFrame(rows).round(1).to_csv(OUT / "HEADING_BOUND_PER_PACKET.csv", index=False)
print("written to", OUT)
