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
rows = []
for cn, kw in CONDS.items():
    for rt in Z.ROUTES:
        for an, (ur, us, zp, zT) in ARMS.items():
            if zT and not kw.get("rw"): continue
            p = Z.run_route(M, OBS[rt], ur, us, zupt=zp, zupt_T=zT, pseed=0, **kw); p["cond"], p["route"], p["arm"] = cn, rt, an; rows.append(p)
PS = pd.concat(rows); PS.to_csv(OUT / "ZUPT_COMPARE_PERSEED.csv", index=False)
T = PS.groupby(["cond", "route", "arm"]).agg(head_deg=("head_rmse", "median"), head_late_deg=("head_rmse_late", "median"),
    xy_cm=("xy_rmse", lambda v: 100 * np.median(v)), xy_late_cm=("xy_rmse_late", lambda v: 100 * np.median(v)), mirror_seeds=("mirror", "sum")).reset_index()
T.round(3).to_csv(OUT / "ZUPT_COMPARE_SUMMARY.csv", index=False)
h = 1.8 - float(OBS["B"].z_m.median()); ST = M.ST; rows = []
for rho in [0.0, 0.3, 0.5, 0.8, 1.2, 2.0, 3.0, 5.0]:
    th = np.arctan2(rho, h); z = int(Z.zidx(np.array([rho]))[0]); eta = float(np.mean([np.interp(rho, ST.dx, ST.eta), np.interp(-rho, ST.dx, ST.eta)]))
    r = dict(rho_m=rho, theta_deg=np.rad2deg(th), dualLP_packet=np.rad2deg(Z.SIG_SP / (2 * eta)), dualLP_zoneRss=np.rad2deg(np.sqrt(M.RSS[z]) / (2 * eta)))
    for L in [0.16, 0.30]: r["twoTag_L%.2f" % L] = np.rad2deg(np.sqrt(2) * Z.SIG_RP / (L * np.sin(th))) if rho > 0 else np.inf
    for sa in [2.4, 5.0]: r["tagPDoA_AoA%.1f" % sa] = sa / np.sin(th) if rho > 0 else np.inf
    rows.append(r)
pd.DataFrame(rows).round(1).to_csv(OUT / "HEADING_BOUND_PER_PACKET.csv", index=False)
print("written to", OUT)
